"""One owner-authorized Sentry SETUP exception, separate from deployment approval.

Preparation writes OWNER-AUTHORIZATION.json with no active time or allowance.
Only an explicit later live approval may reserve OWNER-ACTIVATION.json. All files
are host-local, root-controlled configuration; no human/operational SQL is written.
Existing diagnostic exceptions and consumed observation windows are not reused.
"""
import contextlib
import hashlib
import json
import math
from pathlib import Path
import re
import sqlite3
import time
import uuid

from .observation_window import write_new

SCOPE = {
    'system': 'sentry-ser5', 'cameras': [1, 2, 3, 4],
    'fault': 'manual_recording_stopped', 'action': 'start_camera1_recording',
    'max_actions': 1, 'max_diagnostics': 1, 'resolution_seconds': 1800,
    'manual_takeover_seconds': 300, 'maximum_window_seconds': 2700,
    'waives': ['two_human_confirmations', 'DEPLOYED_prerequisite'],
}


def authorization(policy):
    directory = Path(policy['maintenance_window']).parent
    raw = (directory / 'OWNER-AUTHORIZATION.json').read_bytes()
    value = json.loads(raw)
    fields = {'kind', 'authorization_id', 'pilot_id', 'candidate_commit', 'owner_id',
              'recorded_at', 'reason', 'authorization', 'cycle_id', 'setup_changed_at',
              'scope', 'activation_requires_separate_live_approval'}
    if (set(value) != fields or value['kind'] != 'sentry-single-owner-maintenance-v1'
            or json.dumps(value['scope'], sort_keys=True) != json.dumps(SCOPE, sort_keys=True)
            or value['activation_requires_separate_live_approval'] is not True
            or policy.get('owner_maintenance') is not True or policy.get('system_id') != 'sentry-ser5'
            or policy.get('camera_ids') != [1, 2, 3, 4]
            or policy.get('deployment_id') != value['pilot_id'] or policy.get('cycle_id') != value['cycle_id']
            or policy.get('candidate_commit') != value['candidate_commit']
            or directory.name != 'maintenance' or directory.parent.name != value['candidate_commit']
            or not re.fullmatch('[0-9a-f]{40}', value['candidate_commit'])
            or not re.fullmatch('[1-9][0-9]{0,15}', value['owner_id'])
            or not value['reason'] or not value['authorization'] or not value['setup_changed_at']):
        raise ValueError('owner authorization scope or identity mismatch')
    for key in ('authorization_id', 'pilot_id', 'cycle_id'):
        if not isinstance(value[key], str) or str(uuid.UUID(value[key])) != value[key]:
            raise ValueError('new canonical owner pilot identifiers required')
    if hashlib.sha256(raw).hexdigest() != policy.get('owner_authorization_sha256'):
        raise ValueError('owner authorization changed')
    return value


def authority(conn, value):
    """Read the actual administrator and exact still-open SETUP cycle."""
    owner = conn.execute('SELECT role,enabled FROM blue_telegram_users WHERE user_id=?',
                         (value['owner_id'],)).fetchone()
    state = conn.execute("SELECT state,changed_at FROM operational_state WHERE scope='blue_moon:sentry-ser5'").fetchone()
    cycle = conn.execute("SELECT cycle_id,completed_at FROM blue_setup_cycles WHERE system_name='sentry-ser5' ORDER BY id DESC LIMIT 1").fetchone()
    if (not owner or tuple(owner) != ('admin', 1)
            or not state or tuple(state) != ('SETUP', value['setup_changed_at'])
            or not cycle or tuple(cycle) != (value['cycle_id'], None)):
        raise ValueError('owner authority or SETUP binding changed')


def check(policy, window, *, conn=None):
    value = authorization(policy)
    directory = Path(policy['maintenance_window']).parent
    active = json.loads((directory / 'OWNER-ACTIVATION.json').read_bytes())
    if (window.get('owner_maintenance') is not True or window.get('role') not in {'watchtower', 'sentry'}
            or window.get('system_id') != 'sentry-ser5'
            or window.get('candidate_commit') != value['candidate_commit']
            or window.get('camera_ids') != [1, 2, 3, 4]
            or window.get('window_id') != value['pilot_id']
            or window.get('cycle_id') != value['cycle_id']
            or window.get('setup_changed_at') != value['setup_changed_at']
            or window.get('owner_authorization_sha256') != policy['owner_authorization_sha256']
            or active != {
                'pilot_id': value['pilot_id'], 'authorization_sha256': policy['owner_authorization_sha256'],
                'owner_id': value['owner_id'], 'live_scope_approved': True, 'restoration_ready': True,
                'started_at': window['start_epoch'], 'expires_at': window['deadline_epoch'],
                'live_approval_sha256': window.get('live_approval_sha256'),
            }
            or not re.fullmatch('[0-9a-f]{64}', active.get('live_approval_sha256', ''))
            or active.get('live_scope_approved') is not True or active.get('restoration_ready') is not True
            or (directory / 'REVOKED').exists() or (directory / 'DEPLOYED.json').exists()):
        raise ValueError('owner exception inactive, changed or revoked')
    if window['role'] == 'watchtower':
        if conn is None:
            with contextlib.closing(sqlite3.connect(Path(window['database']).as_uri()+'?mode=ro', uri=True, timeout=2)) as db:
                db.execute('PRAGMA query_only=ON')
                authority(db, value)
        else:
            authority(conn, value)
    return value


def activate(policy, approval, conn, *, database, now=None, monotonic=None, boot=None):
    """Future explicit operator step; never called by an installer or model."""
    from .maintenance import claim
    now = time.time() if now is None else now
    value = authorization(policy)
    authority(conn, value)
    fields = {'pilot_id', 'owner_id', 'authorization_sha256', 'live_scope_approved',
              'restoration_ready', 'approved_at', 'window_seconds'}
    if (set(approval) != fields or approval['pilot_id'] != value['pilot_id']
            or approval['owner_id'] != value['owner_id']
            or approval['authorization_sha256'] != policy['owner_authorization_sha256']
            or approval['live_scope_approved'] is not True or approval['restoration_ready'] is not True
            or type(approval['approved_at']) not in (int, float) or not math.isfinite(approval['approved_at'])
            or not 0 <= now-approval['approved_at'] <= 300
            or type(approval['window_seconds']) is not int or not 1 <= approval['window_seconds'] <= 2700):
        raise ValueError('separate fresh live approval and restoration readiness required')
    directory = Path(policy['maintenance_window']).parent
    if any((directory / name).exists() for name in ('MAINTENANCE.json', 'WINDOW.json', 'CLOSED.json', 'REVOKED', 'DEPLOYED.json')):
        raise ValueError('owner pilot cannot reuse prior state')
    digest = hashlib.sha256(json.dumps(approval, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()
    active = dict(pilot_id=value['pilot_id'], authorization_sha256=policy['owner_authorization_sha256'],
                  owner_id=value['owner_id'], live_scope_approved=True, restoration_ready=True,
                  started_at=now, expires_at=now+approval['window_seconds'], live_approval_sha256=digest)
    # Exclusive reservation FIRST: a crash consumes the identity, never renews it.
    write_new(directory / 'OWNER-ACTIVATION.json', active)
    window = dict(kind='repair-readiness-v1', role='watchtower', database=database,
                  window_id=value['pilot_id'], cycle_id=value['cycle_id'], setup_changed_at=value['setup_changed_at'],
                  start_epoch=now, deadline_epoch=active['expires_at'], owner_maintenance=True,
                  system_id='sentry-ser5', camera_ids=[1, 2, 3, 4], candidate_commit=value['candidate_commit'],
                  owner_authorization_sha256=policy['owner_authorization_sha256'], live_approval_sha256=digest)
    return claim(directory, window, now=now, monotonic=monotonic, boot=boot)


def require_config(config, now, *, conn=None):
    """Used immediately before new controller/worker/diagnostic side effects."""
    if config.get('owner_maintenance') is not True:
        raise ValueError('explicit owner-maintenance configuration required')
    from .maintenance import check as lease
    path = config.get('owner_maintenance_policy') or config['evidence_policy']
    policy = json.loads(Path(path).read_bytes())
    if policy.get('owner_maintenance') is not True:
        raise ValueError('owner eligibility policy absent')
    window = lease(policy, now=now, conn=conn, deployed=True)
    if (config.get('system') != 'sentry-ser5' or config.get('deployment') != window['window_id']
            or config.get('controlled_pilot') is not True
            or config.get('maintenance_expires_at') != window['deadline_epoch']):
        raise ValueError('controller scope differs from owner exception')
    return window


def main():
    import argparse
    import os
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['check', 'activate', 'revoke'])
    parser.add_argument('--policy', required=True)
    parser.add_argument('--approval')
    args = parser.parse_args()
    policy = json.loads(Path(args.policy).read_bytes())
    directory = Path(policy['maintenance_window']).parent
    if args.command == 'check':
        from .maintenance import check as lease
        window = lease(policy, deployed=True)
        print(json.dumps({'eligible': True, 'pilot_id': window['window_id'], 'expires_at': window['deadline_epoch']}))
    else:
        if os.geteuid() != 0:
            raise PermissionError('explicit administrative activation/revocation only')
        authorization(policy)
        if args.command == 'revoke':
            write_new(directory / 'REVOKED', {'revoked_at': time.time()})
            print('{"revoked":true}')
        else:
            if not args.approval:
                raise ValueError('separate live authorization file required')
            candidate = Path(__file__).resolve().parents[1]
            if (directory != candidate/'maintenance'
                    or not re.fullmatch('/opt/ddk-watchtower/repair-candidates/[0-9a-f]{40}', str(candidate))):
                raise ValueError('activate only from the installed Watchtower candidate')
            database = '/opt/ddk-watchtower/data/watchtower.db'
            with contextlib.closing(sqlite3.connect(Path(database).as_uri()+'?mode=ro', uri=True, timeout=2)) as db:
                db.execute('PRAGMA query_only=ON')
                window = activate(policy, json.loads(Path(args.approval).read_bytes()), db, database=database)
            print(json.dumps({'pilot_id': window['window_id'], 'expires_at': window['deadline_epoch'], 'controls_still_require_explicit_enablement': True}))


if __name__ == '__main__':
    main()
