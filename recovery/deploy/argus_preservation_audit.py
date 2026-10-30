"""Bounded, read-only end-of-task metadata audit; no recording or network probes.

Run by stdin under root on the explicitly selected host after finite units finish.
Output contains fixed labels, IDs, modes, counts and hashes, never config values.
No historic equality is asserted where a same-day baseline was not retained.
"""
import argparse
import copy
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import pwd
import re
import signal
import socket
import sqlite3
import stat
import subprocess

VIEWS = tuple(range(11, 17))
EXPECTED = {
    'recorder_pid': 12409,
    'gateway_pid': 1644,
    'recorder_config_sha256': 'c339c0aaebe59e50a1729913a8625291ae8aa268e61edff10d045ed39793f22b',
    'recorder_static_sha256': '9ef42635821162b120739fd58d052184815db5fb46c8d6d0138844bcf5750eb8',
    'gateway_config_sha256': '71ccb9a189cae49c1df5f49b7d691c7e31172579124aa152d136604f18a8c562',
    'normal_policy_sha256': '8d89efdef5829dac00c37d5cc7aeafe52508cbafad64314b4ef1c4e92e27b196',
    'argus_state': {'state': 'DEPLOYED', 'changed_at': '2026-09-22T19:54:17.271969+00:00'},
}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path, limit=8 * 1024 * 1024):
    path = Path(path)
    if not stat.S_ISREG(path.stat().st_mode) or path.is_symlink():
        raise ValueError('unsafe_metadata_file')
    with path.open('rb') as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError('metadata_size_limit')
    return raw


def run(argv):
    result = subprocess.run(argv, capture_output=True, text=True, timeout=3,
                            env={'PATH': '/usr/bin:/bin', 'LANG': 'C', 'LC_ALL': 'C'})
    if result.returncode or len(result.stdout) > 1024 * 1024:
        raise ValueError('metadata_command_failed')
    return result.stdout


def unit(name, user=False):
    argv = ['/usr/bin/systemctl']
    if user:
        argv = ['/usr/sbin/runuser', '-u', 'bmesecurity', '--', '/usr/bin/env',
                'XDG_RUNTIME_DIR=/run/user/1000', 'DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus',
                '/usr/bin/systemctl', '--user']
    return dict(line.split('=', 1) for line in run(argv + ['show', name, '-p', 'MainPID',
                '-p', 'ActiveState', '-p', 'SubState', '-p', 'FragmentPath']).splitlines())


def units():
    # Names only; neither descriptions nor service command/environment values.
    pattern = re.compile(r'^(?:bmes-argus|bmes-diagnostic|bmes-rp-|ddk-watchtower|bmes-controls|sentry-)')
    result = {}
    for operation, key in [('list-units', 'loaded'), ('list-unit-files', 'installed')]:
        lines = run(['/usr/bin/systemctl', operation, '--all', '--plain', '--no-legend', '--no-pager']).splitlines()
        result[key] = [line.split()[:4] for line in lines if line.split() and pattern.match(line.split()[0])]
    return result


def markers(directory):
    result = {}
    directory = Path(directory)
    if not directory.exists():
        return {'present': False}
    children = sorted(directory.iterdir())
    if len(children) > 40:
        raise ValueError('candidate_count_limit')
    for child in children:
        if child.is_dir() and not child.is_symlink() and re.fullmatch(r'[0-9a-f]{40}', child.name):
            result[child.name] = {name: (child / name).is_file() for name in
                ('DISABLED', 'PAUSE_REPAIRS', 'diagnostic-state/DISABLED',
                 'diagnostic-state/PAUSE_REPAIRS', 'pilot-state/DISABLED', 'pilot-state/PAUSE_REPAIRS')}
    return {'present': True, 'candidates': result}


def recording_projection(objects):
    cameras = objects.get('cameras', [])
    selected = [c for c in cameras if c.get('id') in VIEWS]
    if sorted(c['id'] for c in selected) != list(VIEWS):
        raise ValueError('selected_inventory_changed')
    projected = {str(c['id']): {'recordmode': c['detector']['recordmode'],
        'active': c['settings']['active'], 'prebuffer_seconds': c['recorder']['buffer'],
        'segment_seconds': c['recorder']['maxrecordtime'], 'encoder': c['gpuNew']['encoderMethod']}
        for c in selected}
    normalized = copy.deepcopy(objects)
    for camera in normalized['cameras']:
        if camera['id'] in VIEWS:
            camera['detector']['recordmode'] = 0
    return projected, digest(canonical(normalized))


def argus():
    if socket.gethostname() != 'bmesecurity-SER' or pwd.getpwnam('bmesecurity').pw_uid != 1000:
        raise ValueError('wrong_argus_host_or_account')
    objpath, cfgpath = Path('/opt/AgentDVR/Media/XML/objects.json'), Path('/opt/AgentDVR/Media/XML/config.json')
    raw_obj, raw_cfg = read(objpath), read(cfgpath)
    views, static_hash = recording_projection(json.loads(raw_obj))
    recorder, gateway = unit('AgentDVR.service'), unit('openclaw-gateway.service', user=True)
    config_hash = digest(read('/home/bmesecurity/.openclaw/openclaw.json'))
    coherent = digest(read(objpath)) == digest(raw_obj) and digest(read(cfgpath)) == digest(raw_cfg)
    return {'recording_views': views, 'recorder': recorder, 'gateway': gateway,
        'recorder_objects_sha256': digest(raw_obj), 'recorder_config_sha256': digest(raw_cfg),
        'recorder_static_sha256': static_hash, 'gateway_config_sha256': config_hash,
        'checks': {'metadata_coherent': coherent,
            'all_six_constant': all(v['recordmode'] == 6 for v in views.values()),
            'recorder_pid_preserved': recorder.get('MainPID') == str(EXPECTED['recorder_pid']),
            'gateway_pid_preserved': gateway.get('MainPID') == str(EXPECTED['gateway_pid']),
            'recorder_config_preserved': digest(raw_cfg) == EXPECTED['recorder_config_sha256'],
            'all_other_saved_object_fields_preserved': static_hash == EXPECTED['recorder_static_sha256'],
            'gateway_post_registration_config_preserved': config_hash == EXPECTED['gateway_config_sha256']},
        'candidate_markers': markers('/home/bmesecurity/diagnostic-candidates'), 'units': units(),
        'proof_limit': 'Saved modes and process/config preservation only; no recording playback or continuity check.'}


def rows_hash(db, table, column, value):
    # All identifiers are internal constants, never caller-supplied SQL.
    rows = db.execute(f'SELECT * FROM {table} WHERE {column}=? LIMIT 10001', (value,)).fetchall()
    if len(rows) > 10000:
        raise ValueError('audit_row_limit')
    encoded = sorted(canonical(list(row)) for row in rows)
    return {'rows': len(rows), 'sha256': digest(b'\n'.join(encoded))}


def database_projection(db):
    db.execute('PRAGMA query_only=ON')
    db.execute('BEGIN')
    systems = {}
    for system in ('argus-ser5', 'sentry-ser5', 'ranger-ser5'):
        operational = db.execute('SELECT state,changed_at FROM operational_state WHERE scope=?',
                                 ('blue_moon:' + system,)).fetchall()
        count = db.execute('SELECT count(*) FROM blue_field_reports WHERE system_id=?', (system,)).fetchone()[0]
        systems[system] = {'operational': [{'state': row[0], 'changed_at': row[1]} for row in operational],
            'normal_report_count': count,
            'human_and_cycle_hashes': {table: rows_hash(db, table, 'system_name', system) for table in
                ('blue_setup_cycles', 'blue_readiness_checks', 'blue_confirmations')}}
    db.rollback()
    return systems


def watchtower():
    if socket.gethostname() != 'vps-vii-watchtower':
        raise ValueError('wrong_watchtower_host')
    with sqlite3.connect('file:/opt/ddk-watchtower/data/watchtower.db?mode=ro', uri=True, timeout=3) as db:
        systems = database_projection(db)
    policy_path = '/etc/ddk-watchtower/blue-field-policy.json'
    raw = read(policy_path)
    normal = json.loads(raw).get('normal_recording', {})
    return {'systems': systems, 'normal_policy_sha256': digest(raw),
        'normal_recording_mode': normal.get('mode'), 'units': units(),
        'old_sentry_candidate_markers': markers('/opt/ddk-watchtower/repair-candidates'),
        'checks': {'normal_policy_preserved': digest(raw) == EXPECTED['normal_policy_sha256'],
            'normal_observation_disabled': normal.get('mode') == 'disabled',
            'argus_normal_reports_still_zero': systems['argus-ser5']['normal_report_count'] == 0,
            'argus_operational_state_preserved': systems['argus-ser5']['operational'] == [EXPECTED['argus_state']]},
        'proof_limit': 'No complete same-day old Sentry ledger baseline exists. Current hashes/markers do not prove historical byte equality. Scheduled monitor activity may legitimately change guard timestamps.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--role', choices=('argus', 'watchtower'), required=True)
    args = parser.parse_args()
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError()))
    signal.alarm(20)
    try:
        if os.geteuid() != 0:
            raise ValueError('root_metadata_read_required')
        result = {'role': args.role, 'observed_at': dt.datetime.now(dt.timezone.utc).isoformat(),
                  'read_only': True, 'result': (argus if args.role == 'argus' else watchtower)()}
    except Exception as exc:
        result = {'role': args.role, 'read_only': True, 'error_type': type(exc).__name__,
                  'outcome': 'audit_incomplete'}
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    if result.get('outcome') == 'audit_incomplete':
        return 1
    return 0 if all(value is True for value in result['result']['checks'].values()) else 2


if __name__ == '__main__':
    raise SystemExit(main())
