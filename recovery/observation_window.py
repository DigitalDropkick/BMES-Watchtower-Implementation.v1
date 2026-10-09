"""Finite observation lifecycle. No repair, model, notification or policy API.

WINDOW.json is an exclusive durable claim; never reset a closed/used window.
Runtime entrypoints fence on wall time, boot identity, monotonic deadline, closure,
and authoritative SETUP state. A separate root service performs scoped cleanup.
"""
import argparse
import contextlib
import datetime as dt
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import signal
import sqlite3
import subprocess
import time
import resource
import pwd


DATABASE = '/opt/ddk-watchtower/data/watchtower.db'
ROOTS = {'sentry': Path('/home/bmess-ii/bmes-repair-pilot'),
         'watchtower': Path('/opt/ddk-watchtower/bmes-repair-pilot')}


def stamp():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec='microseconds')


def boot_id():
    return Path('/proc/sys/kernel/random/boot_id').read_text().strip()


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_new(path, value, mode=0o644):
    raw = (json.dumps(value, sort_keys=True, indent=2)+'\n').encode()
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode)
    with os.fdopen(fd, 'wb') as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    fd = os.open(Path(path).parent, os.O_RDONLY | os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)


def replace_json(path, value):
    path = Path(path); st = path.stat(); tmp = path.with_name(path.name+'.pending')
    if path.is_symlink(): raise ValueError('symlink refused')
    write_new(tmp, value, st.st_mode & 0o777)
    os.chown(tmp, st.st_uid, st.st_gid)
    os.replace(tmp, path)


@contextlib.contextmanager
def locked(directory):
    with (Path(directory)/'lifecycle.lock').open('a') as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


def claim(directory, window, now=None, monotonic=None, boot=None):
    """Installer creates a fresh directory; O_EXCL never replenishes allowance."""
    directory = Path(directory)
    now = time.time() if now is None else now
    mono = time.monotonic() if monotonic is None else monotonic
    w = dict(window)
    start, end = w['start_epoch'], w['deadline_epoch']
    if (not all(type(v) in (int, float) and math.isfinite(v) for v in (start, end))
            or not start <= now < end or not 0 < end-start <= 1800
            or end > w['task_deadline_epoch'] or w['role'] not in ROOTS
            or not w['cycle_id'] or not w['window_id']):
        raise ValueError('invalid absolute observation window')
    w.update(boot_id=boot or boot_id(), monotonic_deadline=mono+(end-now))
    write_new(directory/'WINDOW.json', w)
    return w


def request_close(directory, reason):
    # The only runtime-writable control is a fail-closed request, never an enable.
    try: write_new(Path(directory)/'runtime/CLOSE_REQUEST.json', {'at':stamp(), 'reason':reason}, 0o640)
    except FileExistsError: pass


def setup_matches(conn, window):
    state = conn.execute("SELECT state,changed_at FROM operational_state WHERE scope='blue_moon:sentry-ser5'").fetchone()
    cycle = conn.execute("SELECT cycle_id,completed_at FROM blue_setup_cycles WHERE system_name='sentry-ser5' ORDER BY id DESC LIMIT 1").fetchone()
    return (state is not None and tuple(state) == ('SETUP', window['state_changed_at'])
            and cycle is not None and tuple(cycle) == (window['cycle_id'], None))


def check(policy, *, now=None, reserve=0, conn=None, monotonic=None, boot=None):
    path = policy.get('observation_window')
    if not path: return None
    directory = Path(path).parent
    try:
        w = json.loads(Path(path).read_bytes())
        at = time.time() if now is None else now
        mono = time.monotonic() if monotonic is None else monotonic
        if (not w['start_epoch'] <= at < w['deadline_epoch']-reserve
                or mono >= w['monotonic_deadline']-reserve
                or (boot or boot_id()) != w['boot_id']
                or policy['cycle_id'] != w['cycle_id']
                or policy['deployment_id'] != w['window_id']
                or Path(policy['disable_file']) != directory/'DISABLED'
                or any((directory/p).exists() for p in ('DISABLED','CLOSED.json','runtime/CLOSE_REQUEST.json'))):
            raise ValueError('observation window fenced')
        if w['role'] == 'watchtower':
            if conn is None:
                with contextlib.closing(sqlite3.connect('file:'+w['database']+'?mode=ro',uri=True,timeout=2)) as db:
                    db.execute('PRAGMA query_only=ON')
                    if not setup_matches(db, w): raise ValueError('setup or cycle changed')
            elif not setup_matches(conn, w): raise ValueError('setup or cycle changed')
        return w
    except (OSError, ValueError, KeyError, TypeError, sqlite3.Error):
        request_close(directory, 'window_or_authoritative_state_unavailable')
        raise ValueError('observation window closed or unavailable') from None


def ssh_argv(policy):
    directory = Path(policy['observation_window']).parent
    if directory.parent != ROOTS['sentry']/'observation-windows':
        raise ValueError('unexpected observation root')
    return ['ssh','-F','/dev/null','-T','-o','BatchMode=yes','-o','ConnectTimeout=5',
            '-o','StrictHostKeyChecking=yes','-o','IdentitiesOnly=yes','-o','IdentityAgent=none',
            '-o','UserKnownHostsFile='+str(directory/'ssh/known_hosts'),
            '-o','GlobalKnownHostsFile=/dev/null', '-i',str(directory/'ssh/report_ed25519'),
            'astro@100.96.25.43','bmes-sentry-recording-report-v1']


def preflight_remote(policy):
    w = check(policy, reserve=105)
    r = subprocess.run(ssh_argv(policy), input=json.dumps({'operation':'preflight','window_id':w['window_id']}),
                       capture_output=True, text=True, timeout=10)
    if r.returncode or len(r.stdout)>4096:
        request_close(Path(policy['observation_window']).parent, 'remote_preflight_failed')
        raise ValueError('remote preflight failed')
    v = json.loads(r.stdout)
    if v != {'ready':True,'window_id':w['window_id']}:
        request_close(Path(policy['observation_window']).parent, 'remote_preflight_rejected')
        raise ValueError('remote preflight rejected')
    check(policy, reserve=95)


def receipt(payload, policy):
    w = check(policy)
    with contextlib.closing(sqlite3.connect('file:'+w['database']+'?mode=ro',uri=True,timeout=2)) as db:
        row = db.execute("SELECT id,observed_at,received_at,payload_json FROM blue_field_reports WHERE system_id='sentry-ser5' AND observed_at=? ORDER BY id DESC LIMIT 1",(payload['observed_at'],)).fetchone()
    if row is None or json.loads(row[3]) != payload: raise ValueError('receipt mismatch')
    from .recording_evidence import canonical
    return dict(report_id=row[0], observed_at=row[1], received_at=row[2],
                digest=hashlib.sha256(canonical(payload).encode()).hexdigest())


def bounded_run(argv, *, limit=92, health=lambda: True, identity=None):
    """One process group, TERM/KILL on limit or load; collect bounded stdout."""
    def demote():
        os.setgroups([]);os.setgid(identity.pw_gid);os.setuid(identity.pw_uid)
    start=time.monotonic()
    p=subprocess.Popen(argv,stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True,
                       preexec_fn=demote if identity else None)
    reason=None
    try:
        while True:
            try:
                stdout,stderr=p.communicate(timeout=.5)
                break
            except subprocess.TimeoutExpired:
                if p.poll() is not None:
                    # Parent ended but a decoder still holds a pipe open.
                    try:os.killpg(p.pid,signal.SIGKILL)
                    except ProcessLookupError:pass
                    stdout,stderr=p.communicate(timeout=2)
                    break
                if time.monotonic()-start>=limit:reason='collector_timeout'
                elif not health():reason='load_or_window_stop'
                if reason:break
    finally:
        if p.poll() is None or reason:
            try:os.killpg(p.pid,signal.SIGTERM)
            except ProcessLookupError:pass
            try:stdout,stderr=p.communicate(timeout=2)
            except subprocess.TimeoutExpired:
                try:os.killpg(p.pid,signal.SIGKILL)
                except ProcessLookupError:pass
                stdout,stderr=p.communicate(timeout=2)
        # GNU timeout or an interrupted parent can exit while descendants remain.
        # This group belongs only to the bounded collector, never to Agent DVR.
        try:os.killpg(p.pid,signal.SIGKILL)
        except ProcessLookupError:pass
    return p.returncode,stdout,stderr,reason,time.monotonic()-start


def collect(directory):
    """Finite foreground root wrapper; actual collector drops to bmess-ii.

    GNU timeout remains an independent 90+2s bound, in our dedicated process group.
    The wrapper also observes load/PID and closes the window on every failed run.
    """
    directory=Path(directory);policy=json.loads((directory/'policy.json').read_bytes())
    with (directory/'runtime/collection.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        w=check(policy,reserve=110)
        last=directory/'runtime/LAST-COMPLETION.json'
        if last.exists():
            prior=json.loads(last.read_bytes())
            if time.monotonic()-prior['monotonic']<30:raise ValueError('collection gap below 30s')
        limits=w['load_limits'];pid=w['recorder_pid']
        def ticks():
            fields=Path('/proc/'+str(pid)+'/stat').read_text().rsplit(')',1)[1].split()
            return int(fields[11])+int(fields[12])
        initial=ticks();started=time.monotonic();last_cpu=[initial,started]
        samples=[]
        def health():
            try:
                check(policy)
                current=ticks();at=time.monotonic();period=at-last_cpu[1]
                load=os.getloadavg()[0]
                if load>limits['load1_max']:return False
                if period>=2:
                    cpu=100*(current-last_cpu[0])/os.sysconf('SC_CLK_TCK')/period
                    samples.append({'elapsed':at-started,'load1':load,'recorder_cpu_percent_one_core':cpu})
                    last_cpu[:]=[current,at]
                    if cpu>limits['recorder_cpu_percent_max']:return False
                return True
            except Exception:return False
        if not health():raise ValueError('pre-collection load or recorder drift')
        argv=['/usr/bin/timeout','--foreground','--kill-after=2s','90s','/usr/bin/python3','-B','-m',
              'recovery.normal_transport','observe','--policy',str(directory/'policy.json')]
        before=resource.getrusage(resource.RUSAGE_CHILDREN)
        try:
            code,stdout,stderr,reason,elapsed=bounded_run(argv,health=health,identity=pwd.getpwnam('bmess-ii'))
            result=json.loads(stdout) if len(stdout)<=131072 else {'error':'oversize_output'}
            if code or reason or result.get('delivered') is not True:
                request_close(directory,reason or 'collection_or_delivery_failed')
            usage=resource.getrusage(resource.RUSAGE_CHILDREN)
            return dict(result=result,exit_code=code,stop_reason=reason,elapsed_seconds=elapsed,
                        stderr_present=bool(stderr),resource=dict(child_user_cpu_seconds=usage.ru_utime-before.ru_utime,
                        child_system_cpu_seconds=usage.ru_stime-before.ru_stime,max_child_rss_kib=usage.ru_maxrss,
                        recorder_pid=pid,load_samples=samples),at=stamp())
        except BaseException:
            request_close(directory,'collection_interrupted_or_failed');raise
        finally:
            value={'at':stamp(),'monotonic':time.monotonic()}
            if last.exists():replace_json(last,value)
            else:write_new(last,value)


def close(directory, reason):
    """Root cleanup: fence first, remove only exact tracked credentials/lines.

    Preserve the first closure event; record every cleanup attempt. An interrupted
    cleanup is safely retried by the one-time shutdown service on failure/reboot.
    Never change the user-added Tailscale grant or previous observation state.
    """
    directory = Path(directory)
    with locked(directory):
        (directory/'DISABLED').touch(exist_ok=True)
        if not (directory/'CLOSED.json').exists():
            write_new(directory/'CLOSED.json', {'at':stamp(),'reason':reason})
        manifest = json.loads((directory/'CLEANUP.json').read_bytes())
        errors=[]; removed=[]
        for name in manifest.get('policies',[]):
            try:
                p=Path(name);v=json.loads(p.read_bytes())
                normal=v.get('normal_recording',v)
                if normal.get('observation_window')==str(directory/'WINDOW.json'):
                    normal['mode']='disabled';replace_json(p,v)
            except Exception: errors.append('policy:'+name)
        for name,expected in manifest.get('files',{}).items():
            try:
                p=Path(name)
                if p.exists():
                    if p.is_symlink() or (expected is None and not p.is_relative_to(directory)) or (expected is not None and digest(p)!=expected): raise ValueError('credential drift')
                    p.unlink();removed.append(name)
            except Exception: errors.append('file:'+name)
        for name,line in manifest.get('lines',{}).items():
            try:
                p=Path(name);raw=p.read_bytes();needle=line.encode()
                if raw.count(needle)>1 or p.is_symlink():raise ValueError('grant ambiguity')
                if needle in raw:
                    # In-place narrow edit preserves all unrelated lines and ownership.
                    with p.open('r+b') as f:
                        fcntl.flock(f,fcntl.LOCK_EX)
                        current=f.read()
                        if current.count(needle)!=1:raise ValueError('concurrent grant change')
                        f.seek(0);f.write(current.replace(needle,b'',1));f.truncate();f.flush();os.fsync(f.fileno())
                    removed.append(name+' [window line]')
            except Exception: errors.append('line:'+name)
        result={'at':stamp(),'reason':reason,'removed':removed,'errors':errors,
                'disabled':(directory/'DISABLED').exists(),'credentials_absent':
                all(not Path(p).exists() for p in manifest.get('files',{}))}
        with (directory/'CLEANUP-ATTEMPTS.jsonl').open('a') as f:
            f.write(json.dumps(result,sort_keys=True)+'\n');f.flush();os.fsync(f.fileno())
        if errors or not result['credentials_absent']:raise ValueError('cleanup incomplete')
        return result


def watchdog(directory):
    directory=Path(directory);w=json.loads((directory/'WINDOW.json').read_bytes())
    if not (directory/'ARMED.json').exists():
        write_new(directory/'ARMED.json',{'at':stamp(),'pid':os.getpid(),'boot_id':boot_id()})
    while True:
        reason=None
        if boot_id()!=w['boot_id']:reason='host_reboot'
        elif time.time()>=w['deadline_epoch']-15 or time.monotonic()>=w['monotonic_deadline']-15:reason='deadline_cleanup_reserve'
        elif (directory/'runtime/CLOSE_REQUEST.json').exists():reason='close_requested'
        elif (directory/'CLOSED.json').exists():reason='closure_cleanup_retry'
        if not reason and w['role']=='watchtower':
            try:
                with contextlib.closing(sqlite3.connect('file:'+w['database']+'?mode=ro',uri=True,timeout=2)) as db:
                    if not setup_matches(db,w):reason='setup_or_cycle_changed'
            except sqlite3.Error:reason='authoritative_state_unavailable'
        if reason:
            close(directory,reason);return
        time.sleep(.5)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('operation',choices=['watchdog','close','collect']);p.add_argument('--directory',type=Path,required=True)
    a=p.parse_args()
    if os.geteuid()!=0 or a.directory.parent not in [p/'observation-windows' for p in ROOTS.values()]:
        raise ValueError('wrong cleanup authority/root')
    if a.operation=='watchdog':watchdog(a.directory)
    elif a.operation=='collect':
        def interrupted(*_):raise SystemExit('observation orchestration interrupted')
        for s in (signal.SIGTERM,signal.SIGHUP,signal.SIGINT):signal.signal(s,interrupted)
        print(json.dumps(collect(a.directory)))
    else:print(json.dumps(close(a.directory,'operator_close')))


if __name__=='__main__':main()
