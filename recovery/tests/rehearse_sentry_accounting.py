"""Five finite, synthetic-only Sentry accounting cases for approved Section A.

Run as root through existing administrative SSH after the exact disabled package
is verified. Never import an observation, camera, model or notification entrypoint.
Receipt directories are outside every pilot/allowance/runtime state directory.
"""
import errno
import hashlib
import json
import os
from pathlib import Path
import pwd
import subprocess
import sys
import time

CANDIDATE = '4559a13fb59a05196a85a51da77db4a2acb99cc1'
ROOT = Path('/home/bmess-ii/repair-candidates') / CANDIDATE
CASES = {'normal': 30, 'failed_child': 31, 'missing_ack': 32,
         'hung_child': 33, 'retained_cleanup': 34}
EXTRA = ['Nice', 'PrivateTmp', 'UMask', 'ReadWritePaths', 'MainPID',
         'ControlGroup', 'ExecMainCode', 'ExecMainExitTimestampMonotonic']


def expected_result(case, result):
    """An expected negative outcome is distinct from successful collection."""
    end = result.get('terminal_resources', {})
    common = (result.get('stopped') is True and result.get('caps_verified') is True
              and result.get('sandbox_probe_pass') is True
              and result.get('unrelated_critical_units_unchanged') is True)
    if not common:
        return False
    if case == 'hung_child':
        return (result.get('accounting_complete') is False
                and end.get('Result') == 'timeout'
                and result.get('returncode') not in (None, 0)
                and result.get('errors') == ['collection_ValueError']
                and 89 <= result.get('elapsed_seconds', 0) <= 105
                and result.get('command_completed') is None)
    status = {'normal': '0', 'failed_child': '7', 'missing_ack': '124',
              'retained_cleanup': '0'}[case]
    ok = (result.get('accounting_complete') is True and not result.get('errors')
          and end.get('ExecMainStatus') == status
          and end.get('Result') == ('success' if status == '0' else 'exit-code')
          and result.get('returncode') == (0 if status == '0' else 1))
    if case == 'missing_ack':
        return ok and result.get('ack_present') is False and 5 <= result['elapsed_seconds'] < 15
    if case == 'retained_cleanup':
        return ok and result.get('retained_before_cleanup') is True and result.get('cleanup_exact') is True
    return ok and result.get('durable_handoff_observed') is True


def critical_units():
    # Read only. Ignore naturally scheduled oneshots; preserve recorder/Gateway.
    units = ['agentdvr.service', 'tailscaled.service', 'ssh.service']
    out = {}
    for unit in units:
        p = subprocess.run(['systemctl', 'show', unit, '-p', 'ActiveState', '-p',
                            'MainPID', '-p', 'InvocationID'], capture_output=True,
                           text=True, timeout=3, check=True)
        out[unit] = dict(line.split('=', 1) for line in p.stdout.splitlines() if '=' in line)
    # PID/executable metadata only: no command lines, environment or credentials.
    processes = []
    for path in Path('/proc').iterdir():
        if not path.name.isdigit():
            continue
        try:
            name = (path / 'comm').read_text().strip()
            if name in {'Agent', 'openclaw-gatewa', 'openclaw-gateway'}:
                stat = (path / 'stat').read_text().rsplit(')', 1)[1].split()
                processes.append([int(path.name), name, stat[19]])
        except (OSError, IndexError):
            pass
    out['recorder_gateway_processes'] = sorted(processes)
    return out


def run(case):
    if os.geteuid() != 0 or case not in CASES:
        raise ValueError('approved root synthetic fixture and fixed case required')
    import socket
    if socket.gethostname() != 'bmess2':
        raise ValueError('Sentry only')
    manifest = json.loads((ROOT / 'RELEASE.json').read_bytes())
    assert manifest['commit'] == CANDIDATE
    assert all(hashlib.sha256((ROOT / n).read_bytes()).hexdigest() == h
               for n, h in manifest['files'].items())
    assert (ROOT / 'DISABLED').is_file() and (ROOT / 'maintenance/OBSERVATION_DISABLED').is_file()
    assert not any((ROOT / 'maintenance' / n).exists() for n in
                   ['MAINTENANCE.json', 'OWNER-ACTIVATION.json', 'LIVE-APPROVAL.json', 'ACCESS.json', 'ssh', 'credentials'])
    sys.path.insert(0, str(ROOT))
    from recovery.deploy.activation import resource_capture as rc
    from recovery.observation_window import write_new
    assert Path(rc.__file__).resolve() == ROOT / 'recovery/deploy/activation/resource_capture.py'
    user = pwd.getpwnam('bmess-ii');assert user.pw_uid == 1000
    parent = ROOT / 'accounting-fixtures'
    parent.mkdir(mode=0o750, exist_ok=True);os.chown(parent, 0, user.pw_gid)
    directory = parent / case
    directory.mkdir(mode=0o750);os.chown(directory, 0, user.pw_gid)
    probe = directory / 'sandbox-probe'
    probe.mkdir(mode=0o700);os.chown(probe, user.pw_uid, user.pw_gid)
    unit = 'bmes-rp-' + CANDIDATE[:12] + '-sample-' + str(CASES[case])
    # No invocation may reuse a receipt directory or an existing loaded unit.
    prior = subprocess.run(['systemctl', 'show', unit, '-p', 'LoadState', '--value'],
                           capture_output=True, text=True, timeout=3)
    assert prior.stdout.strip() == 'not-found', 'fixture unit already exists'
    done = directory / 'command-complete.json';ack = directory / 'resources-saved.json'
    account = directory / 'resources.json';output = directory / 'child.json'
    child = '''import os,pathlib,json,errno,time,signal,sys
probe=pathlib.Path(PROBE)/'must-not-be-writable'
err=None
try:
 fd=os.open(probe,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);os.close(fd)
except OSError as exc:err=exc.errno
status=dict(line.split(':',1) for line in pathlib.Path('/proc/self/status').read_text().splitlines() if ':' in line)
v=dict(uid=os.getuid(),euid=os.geteuid(),nice=os.getpriority(os.PRIO_PROCESS,0),no_new_privileges=status['NoNewPrivs'].strip(),write_errno=err)
print(json.dumps(v),flush=True)
assert v==dict(uid=1000,euid=1000,nice=10,no_new_privileges='1',write_errno=errno.EROFS)
b=bytearray(4*1024*1024);sum(range(100000));time.sleep(.1)
if CASE=='failed_child':sys.exit(7)
if CASE=='hung_child':
 signal.signal(signal.SIGTERM,signal.SIG_IGN);time.sleep(120)
'''
    child = 'PROBE=' + repr(str(probe)) + '\nCASE=' + repr(case) + '\n' + child
    command = ['/usr/bin/python3', '-B', '-c', child]
    wrapper = ('from recovery.deploy.activation.resource_capture import held_command;'
               'from pathlib import Path;raise SystemExit(held_command(' + repr(command) +
               ',Path(' + repr(str(ack)) + ')))')
    argv = ['systemd-run', '--unit=' + unit, '--property=Type=oneshot',
            '--property=RemainAfterExit=yes', '--property=User=bmess-ii',
            '--property=WorkingDirectory=' + str(ROOT), '--property=TimeoutStartSec=90',
            '--property=TimeoutStopSec=2', '--property=KillMode=control-group',
            '--property=CPUQuota=40%', '--property=MemoryMax=512M',
            '--property=CPUAccounting=yes', '--property=MemoryAccounting=yes',
            '--property=Nice=10', '--property=NoNewPrivileges=yes',
            '--property=ProtectSystem=strict', '--property=ProtectHome=read-only',
            '--property=PrivateTmp=yes', '--property=UMask=0077',
            '--property=StandardOutput=append:' + str(output),
            '--property=StandardError=append:' + str(done),
            '/usr/bin/python3', '-B', '-c', wrapper]
    before = critical_units();write_new(directory / 'BEFORE.json', before)
    write_new(directory / 'fixture.json', {'case': case, 'unit': unit, 'candidate': CANDIDATE,
              'synthetic': True, 'command_sha256': hashlib.sha256(child.encode()).hexdigest(),
              'wrapper_sha256': hashlib.sha256(wrapper.encode()).hexdigest(), 'argv': argv})
    def completed():
        return json.loads(done.read_bytes()) if done.exists() and done.stat().st_size else None
    def manager(args, **kwargs):
        if args[:2] == ['systemctl', 'show']:
            args = [*args, *[a for p in EXTRA for a in ('-p', p)]]
        return subprocess.run(args, **kwargs)
    def query():
        p = manager(['systemctl', 'show', unit, *[a for p in rc.PROPERTIES for a in ('-p', p)]],
                    capture_output=True, text=True, timeout=3, check=True)
        return dict(line.split('=', 1) for line in p.stdout.splitlines() if '=' in line)
    def persist(value):
        if case == 'missing_ack':write_new(account, value)
        else:rc.persist_accounting(account, ack, value)
    result = {'case': case, 'unit': unit, 'outcome': 'UNEXPECTED_FAILURE'};process = None
    try:
        if case != 'retained_cleanup':
            result.update(rc.capture(unit, argv, persist, completed, runner=manager))
        else:
            began = time.monotonic();process = subprocess.Popen(argv, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            while completed() is None:
                if time.monotonic() - began > 95 or process.poll() is not None:
                    raise ValueError('retained_fixture_missing_completion')
                time.sleep(.05)
            result.update(command_completed=completed(), resources=query(), captured_at=time.time())
            result['accounting_complete'] = rc.accounting_complete(result['resources'])
            result['caps_verified'] = rc.caps_verified(result['resources'])
            result['errors'] = [];persist(result)
            result['returncode'] = process.wait(timeout=6)
            result['terminal_resources'] = query()
            result['retained_before_cleanup'] = result['terminal_resources']['ActiveState'] == 'active'
            cleaned = rc.cleanup_samples(CANDIDATE)
            result['cleanup_units'] = cleaned;result['cleanup_exact'] = cleaned == [unit + '.service']
            result['elapsed_seconds'] = time.monotonic() - began
    except Exception as exc:
        result['fixture_exception'] = type(exc).__name__ + ': ' + str(exc)
    finally:
        # Exact fixture only, even if capture/persistence failed. No broad stop.
        p = subprocess.run(['systemctl', 'stop', unit], capture_output=True, text=True, timeout=8)
        result['finally_stop_returncode'] = p.returncode
        if process and process.poll() is None:
            process.terminate();process.wait(timeout=2)
        active = subprocess.run(['systemctl', 'is-active', '--quiet', unit], capture_output=True, timeout=3)
        state = subprocess.run(['systemctl', 'show', unit, '-p', 'MainPID', '--value'], capture_output=True, text=True, timeout=3)
        result['stopped'] = active.returncode != 0 and state.stdout.strip() == '0'
    result['ack_present'] = ack.is_file()
    if account.exists():result['accounting_sha256'] = hashlib.sha256(account.read_bytes()).hexdigest()
    result['durable_handoff_observed'] = bool(account.exists() and ack.exists()
        and json.loads(ack.read_bytes()) == {'resources_saved': True}
        and account.stat().st_mtime_ns <= ack.stat().st_mtime_ns)
    if output.exists():
        try:result['sandbox_probe'] = json.loads(output.read_bytes())
        except ValueError:result['sandbox_probe'] = None
    result['sandbox_probe_pass'] = result.get('sandbox_probe') == dict(
        uid=1000,euid=1000,nice=10,no_new_privileges='1',write_errno=errno.EROFS)
    for key, value in {'Nice': '10', 'PrivateTmp': 'yes', 'UMask': '0077', 'ReadWritePaths': ''}.items():
        if result.get('resources', {}).get(key) != value:result['caps_verified'] = False
    result['critical_units_after'] = critical_units()
    result['unrelated_critical_units_unchanged'] = result['critical_units_after'] == before
    result['expected_negative'] = case in {'failed_child', 'missing_ack', 'hung_child'}
    result['expectation_matched'] = expected_result(case, result)
    result['outcome'] = 'EXPECTED_NEGATIVE' if result['expectation_matched'] and result['expected_negative'] else 'PASS' if result['expectation_matched'] else 'UNEXPECTED_FAILURE'
    write_new(directory / 'RESULT.json', result)
    return result


if __name__ == '__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--case',choices=CASES,required=True)
    p.add_argument('--execute-approved-synthetic',action='store_true',required=True)
    a=p.parse_args();print(json.dumps(run(a.case),indent=2))
