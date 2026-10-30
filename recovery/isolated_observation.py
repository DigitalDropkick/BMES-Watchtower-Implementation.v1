"""Finite, isolated Argus observation intake and read-time confidence display.

No normal Watchtower database, checklist, notification, job, model or camera API
is imported. HMAC authentication terminates here; caller-supplied receipt flags
never cross this boundary. Requires a separately approved policy and credential.
"""
import argparse
import contextlib
import datetime as dt
import hashlib
import hmac
import html
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import stat
import sys
import time

from . import boot_inventory


APP_ID = 0x424D4553
MAX_REPORT_BYTES = 65536
DATABASE_NAME = 'argus-observation.sqlite3'
DOMAIN = b'BMES-ARGUS-OBSERVATION-V1\n'
BINDINGS = ('system', 'collector_sha256', 'host_sha256', 'storage_sha256',
            'inventory_sha256', 'observation_deployment_id', 'operational_state',
            'operational_state_changed_at')
REPORT_FIELDS = set(BINDINGS) | {
    'schema_version', 'evidence_kind', 'boot_identity_verified', 'device_mapping_verified',
    'inventory_complete', 'boot_id', 'boot_started_at', 'measurement_started_at',
    'observed_at', 'sequence', 'devices', 'storage'}
VIEW_FIELDS = {'view_id', 'identity_observed', 'recording_policy', 'growth_measured',
               'growth_bytes', 'decode_verified', 'decoded_frames', 'media_observed_at', 'recording_now'}
DEFAULT_POLICY = {**boot_inventory.DEFAULT_POLICY, 'disable_file': None,
                  'authentication_key_sha256': None,
                  'observation_issued_at': None, 'observation_expires_at': None}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def _pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError('duplicate_json_field')
        result[key] = value
    return result


def decode(raw):
    if not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_REPORT_BYTES:
        raise ValueError('invalid_report_size')
    try:
        return json.loads(raw, object_pairs_hook=_pairs,
                          parse_constant=lambda _: (_ for _ in ()).throw(ValueError('nonfinite_json')))
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError) as error:
        raise ValueError('malformed_json') from error


def sign(raw, key):
    """Collector-side signing primitive; key bytes never appear in a result."""
    if not isinstance(key, bytes) or len(key) < 32:
        raise ValueError('invalid_authentication_key')
    return hmac.new(key, DOMAIN + raw, hashlib.sha256).hexdigest()


def _timestamp(value):
    parsed = dt.datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        raise ValueError('collector_timestamp_missing_timezone')
    return parsed.timestamp()


def adapt_collector(report, policy, sequence):
    """Convert the reviewed finite collector's output, never create boot proof.

    The caller must obtain this through the verified host/account/SSH path and
    pin that collector policy/source in this isolated policy. Local HMAC intake
    proves the adapter-to-store boundary, not a production authenticated route.
    """
    boot_inventory._policy(policy)
    if (not isinstance(report, dict) or type(report.get('schema_version')) is not int or report['schema_version'] != 1
            or report.get('system') != 'argus-ser5' or report.get('scope') != 'isolated_local_observation'
            or report.get('evidence_kind') != 'real-recording-measurement'
            or report.get('policy_sha256') != policy.get('collector_policy_sha256')
            or not boot_inventory._hash(policy.get('collector_policy_sha256'))
            or report.get('operational_binding_sha256') != policy.get('operational_binding_sha256')
            or not boot_inventory._hash(policy.get('operational_binding_sha256'))
            or report.get('instance') != policy.get('collector_instance')
            or report.get('configuration_unchanged') is not True or report.get('window_still_active') is not True):
        raise ValueError('collector_contract_or_binding_drift')
    instance, inventory = report['instance'], report['inventory']
    if any(inventory.get(k) != policy[k] for k in ('inventory_sha256', 'storage_sha256')):
        raise ValueError('collector_inventory_or_storage_drift')
    if (inventory.get('storage', {}).get('mount_verified') is not True
            or not boot_inventory._number(inventory['storage'].get('free_percent'))
            or not 0 <= inventory['storage']['free_percent'] <= 100):
        raise ValueError('collector_storage_unverified')
    groups, digests = inventory['device_groups'], inventory['view_digests']
    if (not isinstance(groups, dict) or not isinstance(digests, dict)
            or any(not boot_inventory._hash(k) or not isinstance(v, list) for k, v in groups.items())):
        raise ValueError('collector_mapping_invalid')
    if boot_inventory.digest({'groups': groups, 'views': digests}) != inventory['inventory_sha256']:
        raise ValueError('collector_inventory_digest_mismatch')
    ids = [slot for slots in groups.values() for slot in slots]
    if (any(type(slot) is not int or slot < 1 for slot in ids) or len(ids) != len(set(ids))
            or sorted(ids) != sorted(inventory['selected_views']) or len(report['views']) != len(ids)):
        raise ValueError('collector_mapping_invalid')
    rows = {}
    for row in report['views']:
        if type(row.get('id')) is not int or row['id'] in rows:
            raise ValueError('collector_mapping_invalid')
        rows[row['id']] = row
    if set(rows) != set(ids):
        raise ValueError('collector_mapping_invalid')
    started, observed = _timestamp(report['measurement_started_at']), _timestamp(report['observed_at'])
    devices, complete = [], True
    for device, slots in sorted(groups.items()):
        views = []
        for slot in slots:
            row = rows[slot]
            view_hash = digests.get(str(slot), digests.get(slot))
            if not boot_inventory._hash(view_hash):
                raise ValueError('collector_view_binding_missing')
            amount, sample = row['growth_bytes'], row.get('sample')
            measured = row.get('growth_measured') is True
            if measured:
                start, end = _timestamp(row['growth_started_at']), _timestamp(row['growth_observed_at'])
                if not started <= start < end <= observed or not 30 <= end - start <= 90:
                    raise ValueError('collector_growth_interval_invalid')
            media, frames, decoded = None, None, None
            if sample is not None:
                offset = sample.get('sample_offset_seconds')
                frames = sample.get('decoded_frames')
                if (not boot_inventory._number(offset) or offset < 0 or type(frames) is not int or frames < 1
                        or sample.get('zero_buffer') is not True
                        or sample.get('container') not in {'raw_mkv', 'encoded_mp4'}):
                    raise ValueError('collector_playback_contract_invalid')
                if sample['container'] == 'encoded_mp4' and sample.get('closed_fd_verified') is not True:
                    raise ValueError('collector_encoded_sample_not_finalized')
                media = _timestamp(sample['recording_started_at']) + offset
                checked = _timestamp(sample['checked_at'])
                if not started <= checked <= observed or media > checked:
                    raise ValueError('collector_playback_time_invalid')
                decoded = True
            if 'source_observed' in row and type(row['source_observed']) is not bool:
                raise ValueError('collector_source_presence_not_boolean')
            # A separately verified source witness may establish device/view
            # presence while recorder output is buffered or stopped. It cannot
            # stand in for file growth, playback, or continuous recording policy.
            identity_present = (measured and type(amount) is int and amount > 0) or row.get('source_observed') is True
            complete = complete and identity_present
            modes, schedules = inventory.get('recording_modes', {}), inventory.get('schedule_enabled', {})
            modes = modes if isinstance(modes, dict) else {}
            schedules = schedules if isinstance(schedules, dict) else {}
            mode, scheduled = modes.get(str(slot), modes.get(slot)), schedules.get(str(slot), schedules.get(slot))
            entries = inventory.get('global_schedule_entry_count')
            known_policy = (type(mode) is int and type(scheduled) is bool
                            and type(entries) is int and entries >= 0)
            # Actual build7190 filters the shared schedule entries per device;
            # an empty list has no actions even when its boolean flag is true.
            # This classifies configured policy, never recording health.
            continuous = known_policy and mode == 6 and entries == 0
            view = {'view_id': view_hash, 'identity_observed': identity_present,
                          'recording_now': row.get('recording_now') if type(row.get('recording_now')) is bool else None,
                          'recording_policy': 'continuous' if continuous else 'other' if known_policy else 'unknown',
                          'growth_measured': measured, 'growth_bytes': amount,
                          'decode_verified': decoded, 'decoded_frames': frames, 'media_observed_at': media,
                          'warning_counts': row.get('warnings', {}),
                          'diagnostic_categories': row.get('diagnostic_categories', {})}
            if 'source_observed' in row:
                view['source_observed'] = row['source_observed']
            views.append(view)
        devices.append({'device_id': device, 'views': views})
    result = {key: policy[key] for key in BINDINGS}
    result.update(schema_version=1, evidence_kind='real-recording-measurement',
                  boot_identity_verified=True, device_mapping_verified=True, inventory_complete=bool(complete),
                  boot_id=instance['boot_id'], boot_started_at=instance['boot_started_at'],
                  measurement_started_at=started, observed_at=observed, sequence=sequence, devices=devices,
                  storage={k: inventory['storage'][k] for k in ('mount_verified', 'free_percent', 'available_bytes', 'total_bytes')})
    _schema(result)
    return result


def _schema(report):
    if not isinstance(report, dict) or set(report) != REPORT_FIELDS:
        raise ValueError('unexpected_report_fields')
    if type(report['inventory_complete']) is not bool:
        raise ValueError('invalid_inventory_completeness')
    if not isinstance(report['devices'], list) or len(report['devices']) > 5:
        raise ValueError('invalid_devices')
    for device in report['devices']:
        if not isinstance(device, dict) or set(device) != {'device_id', 'views'}:
            raise ValueError('unexpected_device_fields')
        if not isinstance(device['views'], list) or len(device['views']) > 2:
            raise ValueError('invalid_views')
        for view in device['views']:
            if not isinstance(view, dict) or not VIEW_FIELDS <= set(view) <= VIEW_FIELDS | {'warning_counts', 'diagnostic_categories', 'source_observed'}:
                raise ValueError('unexpected_view_fields')
            if 'source_observed' in view and type(view['source_observed']) is not bool:
                raise ValueError('invalid_source_presence')
            for name in ('growth_measured', 'decode_verified', 'recording_now'):
                if view[name] is not None and type(view[name]) is not bool:
                    raise ValueError('invalid_measurement_flag')
            if type(view['identity_observed']) is not bool:
                raise ValueError('invalid_identity_presence')
            for name in ('growth_bytes', 'decoded_frames'):
                if view[name] is not None and (type(view[name]) is not int or not 0 <= view[name] <= 2**53):
                    raise ValueError('invalid_measurement_value')
            media = view['media_observed_at']
            if media is not None and (type(media) not in (int, float) or not math.isfinite(media) or media <= 0):
                raise ValueError('invalid_media_time')


def _private_file(path, owner=None):
    owner = os.geteuid() if owner is None else owner
    info = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_uid != owner
            or info.st_mode & 0o077 or info.st_nlink != 1):
        raise ValueError('unprotected_file')


def _protected_parent(path):
    parent = path.parent
    if path.name != DATABASE_NAME or not path.is_absolute() or parent.resolve() != parent:
        raise ValueError('isolated_database_path_required')
    info = parent.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077:
        raise ValueError('private_runtime_directory_required')


class ObservationStore:
    """One immutable policy and isolated database, atomically persisted per report."""
    def __init__(self, database, policy, key=None, *, create=False):
        self.path = Path(database)
        _protected_parent(self.path)
        boot_inventory._policy(policy)
        allowed = set(DEFAULT_POLICY) | {'collector_policy_sha256', 'operational_binding_sha256',
                                         'collector_instance', 'view_slots', 'provenance'}
        if not set(policy) <= allowed:
            raise ValueError('unexpected_policy_fields')
        slots = policy.get('view_slots', {})
        if (not isinstance(slots, dict) or any(not boot_inventory._hash(k) or type(v) is not int or not 1 <= v <= 256
                                               for k, v in slots.items()) or len(set(slots.values())) != len(slots)):
            raise ValueError('invalid_view_labels')
        if policy.get('provenance', 'synthetic_demo') not in {'synthetic_demo', 'verified_ssh_capture'}:
            raise ValueError('invalid_capture_provenance')
        self.policy = json.loads(canonical(policy))
        self.key = key
        self.marker = self.path.parent / 'OBSERVATION_DISABLED'
        if policy.get('disable_file') != str(self.marker):
            raise ValueError('isolated_disable_marker_required')
        if not re.fullmatch('[0-9a-f]{64}', str(policy.get('authentication_key_sha256', ''))):
            raise ValueError('missing_authentication_binding')
        issued, expires = policy.get('observation_issued_at'), policy.get('observation_expires_at')
        if (any(type(t) not in (int, float) or not math.isfinite(t) for t in (issued, expires))
                or not 0 < expires - issued <= 1800):
            raise ValueError('explicit_finite_observation_lease_required')
        if key is not None and (not isinstance(key, bytes) or len(key) < 32
                                or hashlib.sha256(key).hexdigest() != policy['authentication_key_sha256']):
            raise ValueError('authentication_binding_mismatch')
        if create:
            fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
            os.fsync(fd); os.close(fd)
            with self._connection(initial=True) as db:
                db.executescript(f'''
                    PRAGMA application_id={APP_ID};
                    PRAGMA user_version=1;
                    CREATE TABLE metadata(policy_sha256 TEXT NOT NULL, policy_json TEXT NOT NULL);
                    CREATE TABLE state(id INTEGER PRIMARY KEY CHECK(id=1), value TEXT NOT NULL);
                    CREATE TABLE reports(id INTEGER PRIMARY KEY AUTOINCREMENT, digest TEXT NOT NULL UNIQUE,
                      received_at REAL NOT NULL, observed_at REAL NOT NULL, boot_id TEXT NOT NULL,
                      sequence INTEGER NOT NULL, result TEXT NOT NULL, report TEXT NOT NULL,
                      UNIQUE(boot_id,sequence));
                    CREATE TABLE audit(id INTEGER PRIMARY KEY AUTOINCREMENT, at REAL NOT NULL,
                      event TEXT NOT NULL, reason TEXT NOT NULL, digest TEXT);
                    CREATE TABLE prior_boots(id INTEGER PRIMARY KEY AUTOINCREMENT,
                      retained_at REAL NOT NULL, state TEXT NOT NULL);
                ''')
                db.execute('INSERT INTO metadata VALUES (?,?)',
                           (boot_inventory.digest(policy), canonical(policy).decode()))
                db.commit()
            folder = os.open(self.path.parent, os.O_DIRECTORY)
            os.fsync(folder); os.close(folder)
        with self._connection() as db:
            self._verify(db)

    @contextlib.contextmanager
    def _connection(self, *, initial=False):
        _protected_parent(self.path); _private_file(self.path)
        db = sqlite3.connect(self.path.as_uri() + '?mode=rw', uri=True, timeout=3)
        try:
            db.execute('PRAGMA trusted_schema=OFF')
            db.execute('PRAGMA synchronous=FULL')
            if not initial:
                self._verify(db)
            yield db
        finally:
            db.close()

    def _verify(self, db):
        if (db.execute('PRAGMA application_id').fetchone()[0] != APP_ID
                or db.execute('PRAGMA user_version').fetchone()[0] != 1):
            raise ValueError('not_an_isolated_observation_database')
        rows = db.execute('SELECT policy_sha256,policy_json FROM metadata').fetchall()
        if rows != [(boot_inventory.digest(self.policy), canonical(self.policy).decode())]:
            raise ValueError('durable_policy_drift')

    @staticmethod
    def _state(db):
        row = db.execute('SELECT value FROM state WHERE id=1').fetchone()
        return json.loads(row[0]) if row else None

    def ingest(self, raw, signature, *, now=None):
        now = time.time() if now is None else now
        if type(now) not in (int, float) or not math.isfinite(now):
            raise ValueError('invalid_receiver_time')
        if self.key is None:
            raise ValueError('authentication_key_required')
        with self._connection() as db:
            db.execute('BEGIN IMMEDIATE')
            state, report_hash, authenticated = self._state(db), None, False
            try:
                if self.marker.exists() or self.marker.is_symlink():
                    raise ValueError('observation_disabled')
                if not self.policy['observation_issued_at'] <= now < self.policy['observation_expires_at']:
                    raise ValueError('observation_lease_inactive')
                if not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_REPORT_BYTES:
                    raise ValueError('invalid_report_size')
                if not isinstance(signature, str) or not re.fullmatch('[0-9a-f]{64}', signature):
                    raise ValueError('invalid_authentication')
                if not hmac.compare_digest(sign(raw, self.key), signature):
                    raise ValueError('invalid_authentication')
                authenticated = True
                report = decode(raw); _schema(report)
                boot_inventory._state(state, self.policy)
                report_hash = boot_inventory.digest(report)
                envelope = {'report': report, 'receipt': {
                    'authenticated': True, 'source': 'trusted_collector',
                    'collector_sha256': self.policy['collector_sha256'],
                    'report_sha256': report_hash, 'received_at': now}}
                boot_inventory._observation(envelope, self.policy, now)
                if db.execute('SELECT 1 FROM reports WHERE digest=? OR (boot_id=? AND sequence=?)',
                              (report_hash, report['boot_id'], report['sequence'])).fetchone():
                    raise ValueError('replayed_or_out_of_order_report')
                result = boot_inventory.advance(self.policy, state, envelope, now)
                if result['reason'] in {'old_boot_replayed', 'boot_timestamp_drift',
                                         'replayed_or_out_of_order_report', 'state_or_policy_drift'}:
                    raise ValueError(result['reason'])
                if not isinstance(result['state'], dict):
                    raise ValueError('invalid_durable_state')
                db.execute('INSERT INTO state VALUES (1,?) ON CONFLICT(id) DO UPDATE SET value=excluded.value',
                           (canonical(result['state']).decode(),))
                previous = result.pop('previous_boot_state', None)
                if previous is not None:
                    db.execute('INSERT INTO prior_boots(retained_at,state) VALUES (?,?)',
                               (now, canonical(previous).decode()))
                public = {k: v for k, v in result.items() if k != 'state'}
                cursor = db.execute('INSERT INTO reports(digest,received_at,observed_at,boot_id,sequence,result,report) '
                                    'VALUES (?,?,?,?,?,?,?)', (report_hash, now, report['observed_at'],
                                    report['boot_id'], report['sequence'], canonical(public).decode(), canonical(report).decode()))
                db.execute('INSERT INTO audit(at,event,reason,digest) VALUES (?,?,?,?)',
                           (now, 'accepted', public['reason'], report_hash))
                db.commit()
                return {'accepted': True, 'report_id': cursor.lastrowid, 'report_sha256': report_hash,
                        'received_at': now, 'observed_at': report['observed_at'], **public}
            except (ValueError, KeyError, TypeError, OverflowError) as error:
                # Rejected authenticated data withdraws confidence without resetting
                # inventory/gates. Unauthenticated traffic cannot poison good state.
                reason = str(error) if isinstance(error, ValueError) else 'malformed_observation'
                if authenticated and isinstance(state, dict):
                    state.update(last_status='unknown', last_reason=reason)
                    boot_inventory.invalidate_samples(state)
                    db.execute('UPDATE state SET value=? WHERE id=1', (canonical(state).decode(),))
                db.execute('INSERT INTO audit(at,event,reason,digest) VALUES (?,?,?,?)',
                           (now, 'rejected', reason, report_hash))
                db.commit()
                return {'accepted': False, 'status': 'unknown', 'reason': reason}

    def status(self, *, now=None):
        now = time.time() if now is None else now
        if type(now) not in (int, float) or not math.isfinite(now):
            raise ValueError('invalid_evaluation_time')
        with self._connection() as db:
            db.execute('BEGIN')
            state = self._state(db)
            result = boot_inventory.evaluate(self.policy, state, now)
            result.pop('state', None)
            lease_active = self.policy['observation_issued_at'] <= now < self.policy['observation_expires_at']
            if not lease_active:
                result.update(status='unknown', reason='observation_lease_inactive')
                for sample in result['current_view_measurements'].values():
                    sample['status'] = 'unknown'
            last = db.execute('SELECT id,digest,received_at,observed_at FROM reports ORDER BY id DESC LIMIT 1').fetchone()
            return {'isolated': True, 'evaluated_at': now,
                    'observation_enabled': lease_active and not (self.marker.exists() or self.marker.is_symlink()),
                    'observation_expires_at': self.policy['observation_expires_at'],
                    'report_fresh_seconds': self.policy['report_fresh_seconds'],
                    'media_fresh_seconds': self.policy['media_fresh_seconds'],
                    'observation_deployment_id': self.policy['observation_deployment_id'],
                    'operational_state': self.policy['operational_state'],
                    'operational_state_changed_at': self.policy['operational_state_changed_at'],
                    'view_slots': self.policy.get('view_slots', {}),
                    'provenance': self.policy.get('provenance', 'synthetic_demo'),
                    'report_count': db.execute('SELECT COUNT(*) FROM reports').fetchone()[0],
                    'last_report': dict(zip(('id', 'digest', 'received_at', 'observed_at'), last)) if last else None,
                    **result}


def render_html(status):
    """Standalone redacted local viewer; freshness visibly expires while open."""
    escaped = lambda value: html.escape(str(value), quote=True)
    rows = []
    expires = status['observation_expires_at']
    if status['last_report']:
        expires = min(expires, status['last_report']['observed_at'] + status['report_fresh_seconds'])
    for view, sample in sorted(status['current_view_measurements'].items()):
        if sample.get('media_observed_at') is not None:
            expires = min(expires, sample['media_observed_at'] + status['media_fresh_seconds'])
        rows.append('<tr>' + ''.join('<td>' + escaped(value) + '</td>' for value in (
            status.get('view_slots', {}).get(view, view[:16]), sample['status'], sample.get('growth_bytes'), sample.get('decoded_frames'),
            sample.get('media_observed_at'), sample['continuous_policy_verified'], sample['warning_counts'])) + '</tr>')
    data = json.dumps(status, indent=2, sort_keys=True)
    provenance = ('SYNTHETIC DEMO — generated inputs and simulated evaluation times.'
                  if status.get('provenance') == 'synthetic_demo' else
                  'Read-only host measurements captured through verified SSH. Local intake only.')
    return f'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Argus isolated observation</title><style>
body{{font:16px system-ui;max-width:1100px;margin:2rem auto;padding:0 1rem;color:#16232d;background:#f4f7f9}}
section{{background:white;padding:1.2rem;border:1px solid #ced8df;margin:1rem 0;border-radius:8px}}
table{{width:100%;border-collapse:collapse;font-size:14px}}td,th{{padding:.6rem;text-align:left;border-bottom:1px solid #ccd}}
pre{{overflow:auto;font-size:12px}}.unknown{{color:#8c3b00}}h1{{font-size:1.6rem}}</style>
<h1>Argus isolated observation</h1>
<p><strong>{escaped(provenance)}</strong></p>
<p>Read-only measurements. Separate from production Watchtower health, deployment approval, notifications and repair.</p>
<section><strong id="freshness">Snapshot freshness is being checked.</strong><p>Evaluated at Unix {escaped(status['evaluated_at'])}.
This snapshot cannot receive new reports; regenerate it after another collection.</p></section>
<section><h2>Boot inventory</h2><p>{escaped(status['inventory_status'])} — {escaped(status['reason'])}.</p>
<p>Overall sampled qualification: <strong id="qualification">{escaped(status['status'])}</strong>.</p>
<p>Missing authentic boot-window evidence remains unknown. Current playable samples cannot manufacture a boot baseline.</p></section>
<section><h2>Current view measurements</h2><p>These are separate from boot qualification and do not prove a fault-free timeline or repair.</p>
<p>Storage measurements: {escaped(status.get('storage_measurement'))}</p>
<table><thead><tr><th>Opaque view ID</th><th>Sample result</th><th>Growth bytes</th><th>Decoded frames</th><th>Media Unix time</th><th>Continuous policy</th><th>Warnings</th></tr></thead>
<tbody>{''.join(rows) or '<tr><td colspan="7">No accepted measurements.</td></tr>'}</tbody></table></section>
<details><summary>Nonsecret evidence and binding</summary><pre>{escaped(data)}</pre></details>
<script>const expiry={json.dumps(expires)};function update(){{const stale=Date.now()/1000>expiry;
document.getElementById('freshness').textContent=stale?'EXPIRED — current confidence is UNKNOWN':'Within snapshot evidence age limits';
if(stale){{document.getElementById('qualification').textContent='unknown';document.getElementById('freshness').className='unknown';
document.querySelectorAll('tbody tr td:nth-child(2)').forEach(cell=>cell.textContent='unknown (expired)');}}}}
update();setInterval(update,1000);</script></html>'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=('init', 'ingest', 'status'))
    parser.add_argument('--database', required=True)
    parser.add_argument('--policy', required=True)
    parser.add_argument('--key-file')
    parser.add_argument('--signature', help='HMAC of stdin report; not a credential')
    parser.add_argument('--html', action='store_true', help='Render a standalone local status page')
    args = parser.parse_args()
    policy_path = Path(args.policy)
    info = policy_path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_uid not in (0, os.geteuid()) or info.st_mode & 0o022:
        raise ValueError('unprotected_policy')
    policy = decode(policy_path.read_bytes())
    key = None
    if args.key_file:
        key_path = Path(args.key_file); _private_file(key_path)
        key = key_path.read_bytes()
    store = ObservationStore(args.database, policy, key, create=args.operation == 'init')
    if args.operation == 'ingest':
        result = store.ingest(sys.stdin.buffer.read(MAX_REPORT_BYTES + 1), args.signature)
    else:
        result = store.status()
    if args.html and args.operation != 'status':
        raise ValueError('html_requires_status')
    print(render_html(result) if args.html else json.dumps(result, sort_keys=True, allow_nan=False))
    return 0 if result.get('accepted', True) else 2


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (ValueError, OSError, sqlite3.Error):
        print(json.dumps({'status': 'unknown', 'error': 'isolated_observation_failed_closed'}))
        sys.exit(2)
