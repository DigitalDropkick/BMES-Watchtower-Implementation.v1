"""Prepared Argus normal-intake hooks; installation/activation remain separate.

The existing receiver verifies raw-body HMAC first, then calls ingest_authenticated
inside the SAME transaction as blue_field_reports/current. No transport, key,
scheduler, notifier, camera action, model or human-readiness writer lives here.
"""
import copy
import datetime as dt
import json
import hashlib
from pathlib import Path
import sqlite3
import time

from recovery import boot_inventory as core
from recovery import boot_inventory_capture as capture
from recovery.isolated_observation import _schema, canonical, decode

SYSTEM = 'argus-ser5'
SECTION = 'argus_normal_recording'
CONTRACT = 'argus-normal-evidence-v1'
PREFLIGHT_CONTRACT = 'argus-normal-preflight-v1'
PREFLIGHT_FIELDS = {'system_id', 'contract', 'request_id'}
CLOSE_CONTRACT = 'argus-normal-close-v1'
CLOSE_FIELDS = PREFLIGHT_FIELDS | {'observation_deployment_id'}
DEFAULT_POLICY = {**capture.DEFAULT_POLICY, 'contract': CONTRACT,
                  'disable_file': '/opt/ddk-watchtower/argus-normal-observation/OBSERVATION_DISABLED',
                  'runtime_source': None, 'candidate_commit': None,
                  'observation_issued_at': None, 'observation_expires_at': None}
WRAPPER_FIELDS = {'system_id', 'contract', 'kind', 'observed_at', 'recorder_instance_sha256', 'evidence'}
ACCEPTED_REASONS = {'no_authenticated_boot_capture', 'device_or_view_set_changed',
                    'incomplete_inventory_evidence', 'five_minute_checkin_gate',
                    'incomplete_recording_evidence', 'fresh_exact_boot_inventory'}


def stamp(value):
    return dt.datetime.fromtimestamp(value, dt.timezone.utc).isoformat(timespec='microseconds')


def received_at():
    return stamp(time.time())


def parsed(value):
    if not isinstance(value, str):
        raise ValueError('normal_timestamp_invalid')
    parsed = dt.datetime.fromisoformat(value.replace('Z', '+00:00'))
    if parsed.tzinfo is None or parsed.utcoffset().total_seconds() != 0:
        raise ValueError('normal_timestamp_invalid')
    return parsed.timestamp()


def configured(system, policy):
    return (system == SYSTEM and isinstance(policy, dict) and isinstance(policy.get(SECTION), dict)
            and policy[SECTION].get('contract') == CONTRACT)


def enabled(system, policy, now=None):
    if not configured(system, policy):
        return False
    p = policy[SECTION]
    marker = p.get('disable_file')
    issued, expires = p.get('observation_issued_at'), p.get('observation_expires_at')
    if issued is not None or expires is not None:
        now = time.time() if now is None else now
        if not (core._number(issued) and core._number(expires) and 0 < expires-issued <= 1800
                and issued <= now < expires):
            return False
    return (p.get('mode') == 'observe' and p.get('policy_status') == 'APPROVED'
            and p.get('approval') is True and isinstance(marker, str) and Path(marker).is_absolute()
            and not Path(marker).exists() and not Path(marker).is_symlink())


def is_contract(payload):
    return isinstance(payload, dict) and payload.get('contract') == CONTRACT


def initialize(conn):
    """Explicit additive migration only; never called by import or guard polling."""
    for statement in (
        '''CREATE TABLE IF NOT EXISTS argus_normal_state (
            system_id TEXT PRIMARY KEY, deployment_id TEXT NOT NULL, policy_sha256 TEXT NOT NULL,
            boot_id TEXT NOT NULL, recorder_instance_sha256 TEXT NOT NULL, roster_boot_id TEXT,
            state_json TEXT NOT NULL, updated_at TEXT NOT NULL)''',
        '''CREATE TABLE IF NOT EXISTS argus_normal_reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT, system_id TEXT NOT NULL, deployment_id TEXT NOT NULL,
            boot_id TEXT NOT NULL, sequence INTEGER NOT NULL, observed_at TEXT NOT NULL,
            received_at TEXT NOT NULL, received_epoch REAL NOT NULL, observed_epoch REAL NOT NULL,
            kind TEXT NOT NULL, digest TEXT NOT NULL,
            payload_json TEXT NOT NULL, classification_json TEXT,
            UNIQUE(system_id,deployment_id,boot_id,sequence), UNIQUE(system_id,digest))''',
        '''CREATE TABLE IF NOT EXISTS argus_normal_audit (
            id INTEGER PRIMARY KEY AUTOINCREMENT, occurred_at TEXT NOT NULL,
            accepted INTEGER NOT NULL, reason TEXT NOT NULL, digest TEXT)''',
        '''CREATE TABLE IF NOT EXISTS argus_normal_closures (
            deployment_id TEXT PRIMARY KEY, closed_at TEXT NOT NULL, closed_epoch REAL NOT NULL, request_id TEXT NOT NULL)''',
        '''CREATE TABLE IF NOT EXISTS argus_normal_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT, retained_at TEXT NOT NULL,
            deployment_id TEXT NOT NULL, boot_id TEXT NOT NULL, state_json TEXT NOT NULL)'''):
        conn.execute(statement)


def _row(conn):
    value = conn.execute('SELECT deployment_id,policy_sha256,boot_id,recorder_instance_sha256,roster_boot_id,state_json '
                         'FROM argus_normal_state WHERE system_id=?', (SYSTEM,)).fetchone()
    if not value:
        return None
    return dict(zip(('deployment_id', 'policy_sha256', 'boot_id', 'recorder_instance_sha256',
                     'roster_boot_id', 'state_json'), value))



def closed(conn, policy):
    exists = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='argus_normal_closures'").fetchone()
    if not exists:
        raise ValueError('normal_lifecycle_migration_missing')
    return conn.execute('SELECT closed_at,closed_epoch FROM argus_normal_closures WHERE deployment_id=?',
                        (policy.get('observation_deployment_id'),)).fetchone()


def operational(conn):
    row = conn.execute('SELECT state,changed_at FROM operational_state WHERE scope=?', ('blue_moon:' + SYSTEM,)).fetchone()
    return tuple(row) if row else (None, None)


def _require(condition, reason):
    if not condition:
        raise ValueError(reason)


def _wrapper(payload, p, now):
    _require(isinstance(payload, dict) and set(payload) == WRAPPER_FIELDS
             and payload['system_id'] == SYSTEM and payload['contract'] == CONTRACT
             and payload['kind'] in {'boot_roster', 'recording'}
             and core._hash(payload['recorder_instance_sha256']), 'normal_wrapper_invalid')
    evidence = payload['evidence']
    _require(isinstance(evidence, dict) and core._number(evidence.get('observed_at'))
             and payload['observed_at'] == stamp(evidence['observed_at']), 'normal_observation_time_mismatch')
    _require(len(canonical(payload)) <= 65536, 'normal_report_too_large')
    _require(all(evidence.get(key) == p[key] for key in capture.BINDINGS), 'normal_evidence_binding_drift')
    _require(core._uuid(evidence.get('boot_id')) and type(evidence.get('sequence')) is int
             and evidence['sequence'] > 0, 'normal_boot_or_sequence_invalid')
    return evidence


def advance_trusted(p, state, roster_boot, payload, now):
    """Pure shared state transition AFTER the caller authenticates acceptance.

    Receiver invokes this after HMAC. A sender may use it only after the exact
    report's authenticated receiver acknowledgment, then compare state digests.
    This function does not authenticate input or establish delivery by itself.
    """
    evidence = _wrapper(payload, p, now)
    receipt = {'authenticated': True, 'source': 'trusted_collector', 'collector_sha256': p['collector_sha256'],
               'report_sha256': core.digest(evidence), 'received_at': now}
    classification = None
    roster_boot = roster_boot if state and state.get('boot_id') == evidence['boot_id'] else None
    if payload['kind'] == 'boot_roster':
        _require(evidence.get('recorder_instance_sha256') == payload['recorder_instance_sha256'],
                 'normal_recorder_instance_drift')
        projected = capture.project(p, {'report': evidence, 'receipt': receipt}, now)
        result = core.advance(p, state, projected['observation_envelope'], now)
        classification = projected['classification']
        roster_boot = evidence['boot_id'] if result.get('state', {}).get('boot_inventory') is not None else None
    else:
        _schema(evidence)
        _require(30 <= evidence['observed_at'] - evidence['measurement_started_at'] <= 90,
                 'normal_recording_interval_invalid')
        core._observation({'report': evidence, 'receipt': receipt}, p, now)
        derived = copy.deepcopy(evidence)
        if roster_boot != evidence['boot_id']:
            # Keep the raw recording report unchanged in the audit. Recording
            # alone cannot select the approved passive boot cohort. This
            # derived gate still starts/preserves the first-checkin clock.
            derived['inventory_complete'] = False
        derived_receipt = {**receipt, 'report_sha256': core.digest(derived)}
        result = core.advance(p, state, {'report': derived, 'receipt': derived_receipt}, now)
    _require(result['reason'] in ACCEPTED_REASONS and isinstance(result.get('state'), dict),
             'normal_report_replayed_or_rejected')
    return result, classification, roster_boot


def state_ack(state, roster_boot):
    """Compact nonsecret acknowledgment of committed state, not an allowance."""
    if state is None:
        return None
    return {'schema_version': 1, 'state_sha256': core.digest(state),
            'policy_sha256': state['policy_sha256'], 'boot_id': state['boot_id'],
            'boot_started_at': state['boot_started_at'], 'first_checkin_at': state['first_checkin_at'],
            'qualification_due_at': state['qualification_due_at'], 'last_sequence': state['last_sequence'],
            'last_observed_at': state['last_observed_at'], 'last_received_at': state['last_received_at'],
            'boot_inventory_sha256': state.get('boot_inventory_sha256'),
            'baseline_sha256': core.digest(state['baseline']) if state.get('baseline') is not None else None,
            'roster_boot_id': roster_boot}


def preflight_reply(payload, policy, connection):
    """Authenticated, read-only actual receiver readiness; no report/audit write."""
    _require(isinstance(payload, dict) and set(payload) == PREFLIGHT_FIELDS
             and payload['system_id'] == SYSTEM and payload['contract'] == PREFLIGHT_CONTRACT
             and core._uuid(payload['request_id']), 'invalid_preflight_request')
    now = time.time()
    answer = {'ok': True, 'contract': PREFLIGHT_CONTRACT, 'request_id': payload['request_id'],
              'request_sha256': core.digest(payload), 'ready': False,
              'received_at': stamp(now), 'received_at_unix': now,
              'reason': 'normal_observation_disabled'}
    if not enabled(SYSTEM, policy):
        return answer
    p = policy[SECTION]
    conn = connection()
    try:
        conn.execute('PRAGMA query_only=ON')
        conn.execute('BEGIN')
        capture._policy(p)
        _require(not closed(conn, p), 'normal_observation_closed')
        _require(operational(conn) == (p['operational_state'], p['operational_state_changed_at']),
                 'preflight_operational_drift')
        names = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        _require({'argus_normal_state','argus_normal_reports','argus_normal_audit','argus_normal_history',
                  'blue_field_reports','blue_field_current','argus_normal_closures'} <= names, 'preflight_migration_missing')
        row = _row(conn)
        if row:
            _require(row['deployment_id'] == p['observation_deployment_id'] and row['policy_sha256'] == core.digest(p),
                     'preflight_durable_policy_drift')
            state = json.loads(row['state_json']); core._state(state, p)
        else:
            state = None
        evaluated = guard(conn, SYSTEM, policy, now)
        evidence_result = evaluated[3]['evidence']
        answer.update(ready=True, reason='actual_normal_receiver_ready',
                      bindings={k: p[k] for k in capture.BINDINGS}, policy_sha256=core.digest(p),
                      receiver_source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                      state_ack=state_ack(state, row['roster_boot_id'] if row else None),
                      evaluation={'evaluated_at': now, 'field_state': evaluated[0],
                                  'status': evidence_result['status'], 'reason': evidence_result['reason'],
                                  'baseline_established': evidence_result['baseline_established'],
                                  'view_states': {k: v['status'] for k,v in evidence_result['current_view_measurements'].items()}})
    except (ValueError, TypeError, KeyError, OverflowError, sqlite3.Error, OSError):
        answer.update(ready=False, reason='actual_receiver_preflight_failed')
    finally:
        conn.rollback()
        conn.close()
    return answer


def ingest_authenticated(conn, payload, policy, received, *, raw_body=None, received_epoch=None):
    """Trusted HMAC boundary. Caller must BEGIN IMMEDIATE and commit our result.

    A rejection commits its fixed reason/confidence withdrawal, but MUST NOT add
    a normal report/current row. An acceptance and those rows commit atomically.
    Auth failure before this function cannot poison previously valid evidence.
    """
    _require(conn.in_transaction, 'receiver_transaction_required')
    now = parsed(received) if received_epoch is None else received_epoch
    _require(core._number(now) and stamp(now) == received, 'normal_receipt_representation_mismatch')
    row, state, raw_digest = _row(conn), None, None
    corrupt_state = False
    if row:
        try:
            state = json.loads(row['state_json'])
        except (ValueError, TypeError):
            corrupt_state = True
    try:
        _require(not corrupt_state, 'normal_durable_state_invalid')
        if raw_body is not None:
            _require(decode(raw_body) == payload, 'normal_raw_body_mismatch')
        _require(enabled(SYSTEM, policy, now), 'normal_observation_disabled')
        p = policy[SECTION]
        _require(not closed(conn, p), 'normal_observation_closed')
        capture._policy(p)
        _require(operational(conn) == (p['operational_state'], p['operational_state_changed_at']),
                 'normal_operational_binding_drift')
        evidence = _wrapper(payload, p, now)
        raw_digest = core.digest(payload)
        if row:
            _require(row['deployment_id'] == p['observation_deployment_id'] and row['policy_sha256'] == core.digest(p),
                     'normal_durable_policy_drift')
            if row['boot_id'] == evidence['boot_id']:
                _require(row['recorder_instance_sha256'] == payload['recorder_instance_sha256'],
                         'normal_recorder_instance_drift')
        replay = conn.execute('SELECT 1 FROM argus_normal_reports WHERE system_id=? AND '
                              '(digest=? OR (deployment_id=? AND boot_id=? AND sequence=?))',
                              (SYSTEM, raw_digest, p['observation_deployment_id'], evidence['boot_id'], evidence['sequence'])).fetchone()
        _require(not replay, 'normal_report_replayed')
        result, classification, roster_boot = advance_trusted(p, state, row['roster_boot_id'] if row else None, payload, now)
        if result.get('previous_boot_state'):
            previous = result['previous_boot_state']
            conn.execute('INSERT INTO argus_normal_history(retained_at,deployment_id,boot_id,state_json) VALUES (?,?,?,?)',
                         (received, p['observation_deployment_id'], previous['boot_id'], canonical(previous).decode()))
        if classification is not None:
            classification['expected_device_views'] = copy.deepcopy(result['state'].get('baseline'))
        conn.execute('INSERT INTO argus_normal_reports(system_id,deployment_id,boot_id,sequence,observed_at,received_at,received_epoch,observed_epoch,kind,digest,payload_json,classification_json) '
                     'VALUES (?,?,?,?,?,?,?,?,?,?,?,?)', (SYSTEM, p['observation_deployment_id'], evidence['boot_id'], evidence['sequence'],
                     payload['observed_at'], received, now, evidence['observed_at'], payload['kind'], raw_digest, canonical(payload).decode(),
                     canonical(classification).decode() if classification is not None else None))
        conn.execute('INSERT INTO argus_normal_state VALUES (?,?,?,?,?,?,?,?) ON CONFLICT(system_id) DO UPDATE SET '
                     'deployment_id=excluded.deployment_id,policy_sha256=excluded.policy_sha256,boot_id=excluded.boot_id,'
                     'recorder_instance_sha256=excluded.recorder_instance_sha256,roster_boot_id=excluded.roster_boot_id,'
                     'state_json=excluded.state_json,updated_at=excluded.updated_at',
                     (SYSTEM, p['observation_deployment_id'], core.digest(p), evidence['boot_id'],
                      payload['recorder_instance_sha256'], roster_boot, canonical(result['state']).decode(), received))
        conn.execute('INSERT INTO argus_normal_audit(occurred_at,accepted,reason,digest) VALUES (?,?,?,?)',
                     (received, 1, result['reason'], raw_digest))
        healthy = result['status'] == 'qualified_sampled'
        return {'accepted': True, 'report_status': 'healthy' if healthy else 'degraded',
                'issues': [] if healthy else ['Argus evidence is incomplete; see deterministic field guard'],
                'reason': result['reason'], 'report_sha256': raw_digest, 'received_at': received, 'received_at_unix': now,
                'state_ack': state_ack(result['state'], roster_boot)}
    except (ValueError, TypeError, KeyError, OverflowError):
        # Never retain arbitrary exception strings or rejected raw input.
        if isinstance(state, dict):
            invalidated = copy.deepcopy(state)
            invalidated.update(last_status='unknown', last_reason='normal_authenticated_report_rejected')
            core.invalidate_samples(invalidated)
            conn.execute('UPDATE argus_normal_state SET state_json=?,updated_at=? WHERE system_id=?',
                         (canonical(invalidated).decode(), received, SYSTEM))
        conn.execute('INSERT INTO argus_normal_audit(occurred_at,accepted,reason,digest) VALUES (?,?,?,?)',
                     (received, 0, 'normal_authenticated_report_rejected', raw_digest))
        return {'accepted': False, 'reason': 'normal_authenticated_report_rejected', 'status': 'unknown'}




def close_authenticated(payload, policy, connection):
    """Close only this explicitly finite authority; never enable/reset anything."""
    _require(isinstance(payload, dict) and set(payload) == CLOSE_FIELDS
             and payload['system_id'] == SYSTEM and payload['contract'] == CLOSE_CONTRACT
             and core._uuid(payload['request_id']) and core._uuid(payload['observation_deployment_id']), 'invalid_close_request')
    _require(configured(SYSTEM, policy), 'close_policy_unavailable')
    p = policy[SECTION]
    _require(p.get('policy_status') == 'APPROVED' and p.get('approval') is True
             and payload['observation_deployment_id'] == p['observation_deployment_id']
             and core._number(p.get('observation_issued_at')) and core._number(p.get('observation_expires_at'))
             and 0 < p['observation_expires_at']-p['observation_issued_at'] <= 1800, 'close_scope_not_finite')
    now = time.time(); received = stamp(now)
    conn = connection()
    try:
        conn.execute('BEGIN IMMEDIATE')
        conn.execute('INSERT OR IGNORE INTO argus_normal_closures VALUES (?,?,?,?)',
                     (p['observation_deployment_id'], received, now, payload['request_id']))
        row = _row(conn)
        if row and row['deployment_id'] == p['observation_deployment_id']:
            try:
                state = json.loads(row['state_json'])
            except (ValueError, TypeError):
                state = None
            if isinstance(state, dict):
                core.invalidate_samples(state)
                state.update(last_status='unknown', last_reason='normal_observation_closed')
                conn.execute('UPDATE argus_normal_state SET state_json=?,updated_at=? WHERE system_id=?',
                             (canonical(state).decode(), received, SYSTEM))
        ended = closed(conn, p)
        conn.commit()
        return {'ok': True, 'closed': True, 'contract': CLOSE_CONTRACT, 'request_id': payload['request_id'],
                'request_sha256': core.digest(payload), 'observation_deployment_id': p['observation_deployment_id'],
                'closed_at': ended[0], 'closed_epoch': ended[1], 'received_at': received, 'received_at_unix': now}
    finally:
        conn.close()


def receive_authenticated(handler, body, policy, connection):
    """Argus-only dispatch after the installed raw-body HMAC check.

    Return False for an untouched legacy Argus payload while inactive. The new
    contract never falls into legacy healthy heuristics. Active malformed input
    reaches the atomic rejection path, including malformed JSON/future time.
    """
    try:
        payload = decode(body)
    except (ValueError, TypeError):
        payload = None
    if isinstance(payload, dict) and payload.get('contract') == CLOSE_CONTRACT:
        try:
            handler.reply(200, close_authenticated(payload, policy, connection))
        except (ValueError, TypeError, KeyError, sqlite3.Error):
            handler.reply(400, {'ok': False, 'error': 'invalid_finite_close_request'})
        return True
    if isinstance(payload, dict) and payload.get('contract') == PREFLIGHT_CONTRACT:
        try:
            handler.reply(200, preflight_reply(payload, policy, connection))
        except (ValueError, TypeError, KeyError):
            handler.reply(400, {'ok': False, 'error': 'invalid_preflight_request'})
        return True
    if not enabled(SYSTEM, policy):
        if is_contract(payload):
            handler.reply(403, {'ok': False, 'error': 'argus_normal_evidence_disabled'})
            return True
        return False
    epoch = time.time()
    received = stamp(epoch)
    conn = connection()
    try:
        conn.execute('BEGIN IMMEDIATE')
        outcome = ingest_authenticated(conn, payload, policy, received, raw_body=body, received_epoch=epoch)
        if outcome['accepted'] is not True:
            conn.commit()
            handler.reply(400, {'ok': False, 'error': outcome['reason']})
            return True
        values = (SYSTEM, received, payload['observed_at'], outcome['report_status'],
                  canonical(outcome['issues']).decode(), canonical(payload).decode())
        conn.execute('INSERT INTO blue_field_reports '
                     '(system_id,received_at,observed_at,report_status,issues_json,payload_json) VALUES (?,?,?,?,?,?)', values)
        conn.execute('INSERT INTO blue_field_current '
                     '(system_id,received_at,observed_at,report_status,issues_json,payload_json) VALUES (?,?,?,?,?,?) '
                     'ON CONFLICT(system_id) DO UPDATE SET received_at=excluded.received_at,observed_at=excluded.observed_at,'
                     'report_status=excluded.report_status,issues_json=excluded.issues_json,payload_json=excluded.payload_json', values)
        conn.commit()
        handler.reply(202, {'ok': True, 'system_id': SYSTEM, 'status': outcome['report_status'],
                            'issues': outcome['issues'], 'report_sha256': outcome['report_sha256'],
                            'received_at': received, 'received_at_unix': epoch, 'state_ack': outcome['state_ack']})
        return True
    finally:
        conn.close()


def guard(conn, system, policy, now=None):
    """Read-time expiry; no checklist/confirmation writes or alert suppression.

    Return None only when this new path has never been used and is disabled, so
    installation of a disabled package preserves the existing Argus path. Once
    used, disabling always withdraws its confidence instead of reusing old PASS.
    """
    if system != SYSTEM:
        return None
    present = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='argus_normal_state'").fetchone()
    row = _row(conn) if present else None
    closure_table = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='argus_normal_closures'").fetchone()
    prior_close = conn.execute('SELECT 1 FROM argus_normal_closures LIMIT 1').fetchone() if closure_table else None
    if not enabled(system, policy, now) and row is None and prior_close is None:
        return None
    now = time.time() if now is None else now
    actual_state, actual_changed = operational(conn)
    state = None
    p = policy.get(SECTION, {}) if isinstance(policy, dict) else {}
    if not isinstance(p, dict):
        p = {}
    try:
        state = json.loads(row['state_json']) if row else None
        _require(enabled(system, policy, now), 'normal_observation_disabled')
        _require(not closed(conn, p), 'normal_observation_closed')
        _require(actual_state == p['operational_state'] and actual_changed == p['operational_state_changed_at'],
                 'normal_operational_binding_drift')
        if row:
            _require(row['deployment_id'] == p['observation_deployment_id'] and row['policy_sha256'] == core.digest(p),
                     'normal_durable_policy_drift')
        result = core.evaluate(p, state, now)
    except (ValueError, KeyError, TypeError, OverflowError) as error:
        state = copy.deepcopy(state); core.invalidate_samples(state)
        result = core._result(state, 'unknown', str(error) if isinstance(error, ValueError) else 'normal_policy_invalid')
    observed = state.get('last_observed_at') if isinstance(state, dict) else None
    age = now - observed if core._number(observed) else None
    field = 'unknown'
    if actual_state in {'TRANSIT', 'TEARDOWN'}:
        field = 'expected_inactive'  # Existing operational semantics, never a state mutation.
    elif not row:
        field = 'no_report'
    elif result['reason'] == 'evidence_expired_or_future':
        field = 'report_stale'
    elif result['status'] == 'qualified_sampled':
        field = 'healthy'
    # Unknown evidence stays observability degradation, not an invented outage.
    # A confirmed stopped view requires its own measured zero-growth/current-stop
    # result in an established exact roster under continuous recording policy.
    elif result['baseline_established'] and result['reason'] == 'incomplete_recording_evidence':
        latest = conn.execute('SELECT kind,payload_json FROM argus_normal_reports WHERE system_id=? AND boot_id=? '
                              'AND sequence=? ORDER BY id DESC LIMIT 1',
                              (SYSTEM, state['boot_id'], state['last_sequence'])).fetchone()
        if latest and latest[0] == 'recording':
            evidence = json.loads(latest[1])['evidence']
            if (evidence['storage']['mount_verified'] is True and any(
                    view['growth_measured'] is True and view['growth_bytes'] == 0
                    and view['recording_now'] is False and view['recording_policy'] == 'continuous'
                    for device in evidence['devices'] for view in device['views'])):
                field = 'field_degraded'
    context = {'system_id': SYSTEM, 'operational_state': actual_state, 'field_state': field,
               'report_status': 'healthy' if field == 'healthy' else 'degraded',
               'reporter_age_seconds': age, 'evidence': {k: v for k, v in result.items() if k != 'state'},
               'readiness_rows_changed': False, 'human_approvals_changed': False}
    return field, age, 'Argus recording evidence: ' + result['reason'], context, []
