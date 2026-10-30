"""Separately approved, single-use synthetic provider smoke; no operational input.

Preparation ships disabled. This does not run an old connection/pilot helper.
It constructs a new host-bound synthetic job using the closed wire schema.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import sys
import time
import uuid
from .diagnostic_binding import AGENT, SESSION
from .diagnostic_contract import canonical, validate_job
from .diagnostic_hosts import host_profile
from .diagnostic_worker import execute, RELEASE_DISABLED


def job_for(config, now):
    """New synthetic identity only; never reopen an old connection-test helper."""
    host = host_profile(config['system'])
    ident = str(uuid.uuid4())
    job = dict(id=ident, incident=str(uuid.uuid4()), token=str(uuid.uuid4()), run_id=ident,
               kind='connection_test', action='connection_test', system=host['system'],
               deployment=config['deployment'], policy=config['controller_policy'],
               session_key=config['session_key'], started=now, expires=now+60, deadline=now+60,
               component='connection_test', fault='synthetic_evidence',
               snapshot={'ref': 'connection_test',
                         'digest': hashlib.sha256(b'BMES CONNECTION TEST synthetic only v1').hexdigest(),
                         'observed_at': now, 'health': 'unknown', 'camera_count': 0})
    validate_job(job, config, now)
    return job


def run(config, state, *, worker=execute, clock=time.time):
    state = Path(state)
    if config.get('mode') != 'pilot' or RELEASE_DISABLED.exists() or (state/'DISABLED').exists():
        return {'status': 'disabled', 'invocations_requested': 0}
    now = clock()
    expiry = config.get('smoke_approval_expires')
    if (config.get('smoke_only') is not True or config.get('smoke_approved') is not True
            or config.get('connection_test_only') is not True or config.get('connection_test_approved') is not True
            or config.get('one_shot') is not True or config.get('allowed_actions') != []
            or config.get('notification_routes') != [] or config.get('repairs_paused') is not True
            or config.get('agent_id') != AGENT or config.get('session_key') != SESSION
            or config.get('controlled_pilot') or config.get('owner_maintenance')
            or type(expiry) not in (int,float) or not math.isfinite(expiry) or not now < expiry <= now+900
            or str(uuid.UUID(config['deployment'])) != config['deployment']):
        return {'status': 'blocked', 'invocations_requested': 0}
    job = job_for(config, now)
    job['expires'] = job['deadline'] = min(now+60, expiry)
    state.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        fd = os.open(state/'SMOKE-RESERVATION.json', os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
    except FileExistsError:
        return {'status': 'already-reserved', 'invocations_requested': 0}
    with os.fdopen(fd, 'w') as f:
        f.write(canonical({'label': 'SYNTHETIC PROVIDER SMOKE', 'job': job, 'outcome': 'unknown'}))
        f.flush(); os.fsync(f.fileno())
    directory = os.open(state, os.O_RDONLY | os.O_DIRECTORY)
    try: os.fsync(directory)
    finally: os.close(directory)
    records = []
    outcome = 'unknown'
    try:
        outcome = worker(job, config, state, records.append, clock=clock)
    finally:
        fd = os.open(state/'DISABLED', os.O_CREAT | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
        os.fsync(fd); os.close(fd)
        # Structured BMES records only, never raw provider response text or keys.
        result = {'label': 'SYNTHETIC PROVIDER SMOKE', 'status': outcome,
                  'job_id': job['id'], 'deadline': job['deadline'], 'records': records,
                  'recording_or_repair_proven': False}
        with (state/'SMOKE-RESULT.json').open('x') as f:
            f.write(canonical(result)+'\n'); f.flush(); os.fsync(f.fileno())
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--config', required=True); p.add_argument('--state', required=True)
    args = p.parse_args()
    try:
        root = Path(__file__).resolve().parents[1]
        if Path(args.state).resolve() != root/'diagnostic-state':
            raise ValueError('dedicated diagnostic-only root required')
        result = run(json.loads(Path(args.config).read_bytes()), args.state)
        print(canonical(result))
        return 0 if result['status'] in ('disabled', 'success') else 1
    except (KeyError, ValueError, TypeError, OSError):
        print('{"status":"unknown"}'); return 1


if __name__ == '__main__':
    sys.exit(main())
