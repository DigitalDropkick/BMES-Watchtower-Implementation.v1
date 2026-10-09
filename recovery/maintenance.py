"""New finite readiness/pilot lease. Never reuses a SETUP observation manifest.

Only bind_deployed writes a new local binding, after reading legitimate completed
readiness. This module never changes production state, confirmations or roles.
Root owns lease/binding/config; service accounts may only create stop markers.
"""
import contextlib
import json
from pathlib import Path
import sqlite3
import time

from .observation_window import boot_id, write_new


def claim(directory, window, *, now=None, monotonic=None, boot=None):
    now = time.time() if now is None else now
    mono = time.monotonic() if monotonic is None else monotonic
    directory=Path(directory)
    if (directory/'WINDOW.json').exists() or 'observation-windows' in directory.parts:
        raise ValueError('old observation roots cannot become repair windows')
    w = dict(window)
    if (w.get('kind') != 'repair-readiness-v1' or w.get('role') not in {'sentry', 'watchtower'}
            or not w['start_epoch'] <= now < w['deadline_epoch']
            or not 0 < w['deadline_epoch']-w['start_epoch'] <= 2700
            or not w['cycle_id'] or not w['window_id']):
        raise ValueError('invalid new maintenance lease')
    w.update(boot_id=boot or boot_id(), monotonic_deadline=mono+w['deadline_epoch']-now)
    if w.get('owner_maintenance'):
        from .owner_maintenance import check as owner_check
        owner_check(dict(owner_maintenance=True, system_id=w.get('system_id'),
                         camera_ids=w.get('camera_ids'),
                         deployment_id=w['window_id'], cycle_id=w['cycle_id'],
                         candidate_commit=w.get('candidate_commit'),
                         maintenance_window=str(directory/'MAINTENANCE.json'),
                         owner_authorization_sha256=w.get('owner_authorization_sha256')), w)
    write_new(Path(directory)/'MAINTENANCE.json', w)
    return w


def state(conn):
    s = conn.execute("SELECT state,changed_at FROM operational_state WHERE scope='blue_moon:sentry-ser5'").fetchone()
    c = conn.execute("SELECT cycle_id,completed_at FROM blue_setup_cycles WHERE system_name='sentry-ser5' ORDER BY id DESC LIMIT 1").fetchone()
    return tuple(s) if s else None, tuple(c) if c else None


def check(policy, **kwargs):
    try:
        return _check(policy, **kwargs)
    except (OSError, ValueError, KeyError, TypeError, sqlite3.Error) as exc:
        raise ValueError('maintenance or authoritative state unavailable') from exc


def _check(policy, *, now=None, monotonic=None, boot=None, reserve=0, conn=None, deployed=False):
    path = Path(policy['maintenance_window']); directory = path.parent
    w = json.loads(path.read_bytes())
    at = time.time() if now is None else now
    mono = time.monotonic() if monotonic is None else monotonic
    if (w['kind'] != 'repair-readiness-v1' or not 0 < w['deadline_epoch']-w['start_epoch'] <= 2700
            or not w['start_epoch'] <= at < w['deadline_epoch']-reserve
            or mono >= w['monotonic_deadline']-reserve or (boot or boot_id()) != w['boot_id']
            or policy['deployment_id'] != w['window_id'] or policy['cycle_id'] != w['cycle_id']
            or Path(policy['disable_file']) != directory/'OBSERVATION_DISABLED'
            or any((directory/p).exists() for p in ('OBSERVATION_DISABLED','CLOSED.json','runtime/STOP','REVOKED'))):
        raise ValueError('maintenance fenced')
    if policy.get('owner_maintenance') or w.get('owner_maintenance'):
        # This is maintenance eligibility in the unchanged SETUP state, never
        # ordinary deployment approval. The separate explicit activation is required.
        from .owner_maintenance import check as owner_check
        owner_check(policy, w, conn=conn)
        return w
    if w['role'] == 'watchtower':
        if conn is None:
            with contextlib.closing(sqlite3.connect(Path(w['database']).as_uri()+'?mode=ro', uri=True, timeout=2)) as db:
                db.execute('PRAGMA query_only=ON')
                return check(policy, now=at, monotonic=mono, boot=boot, reserve=reserve, conn=db, deployed=deployed)
        s, c = state(conn)
        binding = directory/'DEPLOYED.json'
        if binding.exists():
            b = json.loads(binding.read_bytes())
            if (b['window_id'] != w['window_id'] or b['cycle_id'] != w['cycle_id']
                    or s != ('DEPLOYED', b['state_changed_at']) or c != (w['cycle_id'], b['completed_at'])):
                raise ValueError('deployment drift')
        elif deployed or s != ('SETUP', w['setup_changed_at']) or c != (w['cycle_id'], None):
            raise ValueError('explicit legitimate deployment binding required')
    return w


def bind_deployed(policy, conn, *, now=None):
    """Operator step during future approval; no SQL mutation and no auto approval."""
    at = time.time() if now is None else now
    directory = Path(policy['maintenance_window']).parent
    w = json.loads(Path(policy['maintenance_window']).read_bytes())
    if policy.get('owner_maintenance') or w.get('owner_maintenance'):
        raise ValueError('owner maintenance cannot bind or approve deployment')
    # Local timing fence is checked separately; current production state must have
    # changed naturally, so SETUP check intentionally cannot be used here.
    if (w['role'] != 'watchtower' or policy['deployment_id'] != w['window_id'] or policy['cycle_id'] != w['cycle_id']
            or not w['start_epoch'] <= at < w['deadline_epoch']-2100
            or time.monotonic() >= w['monotonic_deadline']-2100 or boot_id() != w['boot_id']
            or any((directory/p).exists() for p in ('CLOSED.json','runtime/STOP'))):
        raise ValueError('not enough maintenance time for fault, proof and cleanup')
    s, c = state(conn)
    if (not s or s[0] != 'DEPLOYED' or not c or c[0] != w['cycle_id'] or not c[1]):
        raise ValueError('legitimate completed cycle required')
    # Existing normal workflow provides role checks. Verify two distinct eligible
    # humans remain present; do not manufacture or refresh their confirmations.
    count = conn.execute("SELECT count(DISTINCT c.confirmer_id) FROM blue_confirmations c "
                         "JOIN blue_telegram_users u ON u.user_id=c.confirmer_id "
                         "WHERE c.system_name='sentry-ser5' AND c.cycle_id=? "
                         "AND u.enabled=1 AND u.role IN ('admin','confirmer')", (w['cycle_id'],)).fetchone()[0]
    if count < 2:
        raise ValueError('two eligible humans required')
    b = dict(window_id=w['window_id'], cycle_id=c[0], state_changed_at=s[1], completed_at=c[1], bound_at=at)
    write_new(directory/'DEPLOYED.json', b)
    return b


def ssh_argv(policy):
    directory = Path(policy['maintenance_window']).parent
    import re
    if not re.fullmatch(r'/home/bmess-ii/repair-candidates/[0-9a-f]{40}/maintenance', str(directory)):
        raise ValueError('unexpected maintenance root')
    return ['ssh','-F','/dev/null','-T','-o','BatchMode=yes','-o','ConnectTimeout=5',
            '-o','StrictHostKeyChecking=yes','-o','IdentitiesOnly=yes','-o','IdentityAgent=none',
            '-o','UserKnownHostsFile='+str(directory/'ssh/known_hosts'),'-o','GlobalKnownHostsFile=/dev/null',
            '-i',str(directory/'ssh/report_ed25519'),'astro@100.96.25.43','bmes-sentry-recording-report-v1']


def preflight_remote(policy):
    import subprocess
    w = check(policy, reserve=105)
    r = subprocess.run(ssh_argv(policy), input=json.dumps({'operation':'preflight','window_id':w['window_id']}),
                       capture_output=True, text=True, timeout=10)
    if r.returncode or len(r.stdout)>4096 or json.loads(r.stdout) != {'ready':True,'window_id':w['window_id']}:
        raise ValueError('maintenance remote preflight failed')
    check(policy, reserve=95)


def receipt(payload, policy):
    from .recording_evidence import canonical
    import hashlib
    w = check(policy)
    with contextlib.closing(sqlite3.connect(Path(w['database']).as_uri()+'?mode=ro',uri=True,timeout=2)) as db:
        row = db.execute("SELECT id,observed_at,received_at,payload_json FROM blue_field_reports WHERE system_id='sentry-ser5' AND observed_at=? ORDER BY id DESC LIMIT 1", (payload['observed_at'],)).fetchone()
    if not row or json.loads(row[3]) != payload: raise ValueError('receipt mismatch')
    return dict(report_id=row[0], observed_at=row[1], received_at=row[2], digest=hashlib.sha256(canonical(payload).encode()).hexdigest())


def main():
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('command',choices=['claim','check','bind-deployed']);p.add_argument('--policy',required=True)
    p.add_argument('--manifest');a=p.parse_args();policy=json.loads(Path(a.policy).read_bytes())
    if a.command=='claim':
        if not a.manifest:raise ValueError('approved new manifest input required')
        result=claim(Path(policy['maintenance_window']).parent,json.loads(Path(a.manifest).read_bytes()))
    elif a.command=='check':result=check(policy)
    else:
        w=json.loads(Path(policy['maintenance_window']).read_bytes())
        with contextlib.closing(sqlite3.connect(Path(w['database']).as_uri()+'?mode=ro',uri=True,timeout=2)) as db:
            db.execute('PRAGMA query_only=ON');result=bind_deployed(policy,db)
    print(json.dumps(result,sort_keys=True))


if __name__=='__main__':main()
