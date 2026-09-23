#!/usr/bin/env python3
"""Scoped app adapter for the existing Watchtower readiness tooling.

No Telegram updates are fabricated and no messages are sent. Login is verified
by the Worker; each signed request is checked again against Watchtower's roster.
"""
import contextlib
import datetime as dt
import hashlib
import hmac
import importlib.util
import io
import json
import os
import re
import sqlite3
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from vendor import blue_field_evidence as evidence

SYSTEMS = {'argus': 'argus-ser5', 'sentry': 'sentry-ser5', 'ranger': 'ranger-ser5'}
RPC_PATH = '/controls/v1/rpc'
READS = {'overview', 'system_status', 'checklist', 'history', 'review_setup', 'delivery'}
WRITES = {'begin_setup', 'set_check', 'confirm_ready', 'deploy', 'teardown', 'transit', 'unknown'}
MANUAL_CHECKS = {'hardware_complete', 'camera_1_live', 'camera_2_live', 'camera_3_live', 'camera_4_live', 'telegram_ready'}
LABELS = {
    'overview': ('System overview', 'Read recorded system states and current evidence.', 'read'),
    'system_status': ('System report', 'Read the latest Watchtower report for this case.', 'read'),
    'checklist': ('Readiness checklist', 'View the existing setup checklist and its evidence.', 'read'),
    'history': ('Recent activity', 'Read recent state changes for your authorized systems.', 'read'),
    'review_setup': ('Review setup evidence', 'Check the case state, report age, recording proofs and readiness gate.', 'read'),
    'delivery': ('Alert delivery report', 'Review aggregate staff activation and Telegram acceptance; this is not a read receipt.', 'read'),
    'begin_setup': ('Begin setup', 'Start the existing Watchtower setup workflow for this case.', 'change'),
    'set_check': ('Record a manual check', 'Record your actual hardware, live-view or Telegram check. Recording proof stays automatic.', 'change'),
    'confirm_ready': ('Confirm readiness', 'Record only your own readiness confirmation after technical evidence passes.', 'approval'),
    'deploy': ('Approve deployment', 'Use Watchtower’s existing technical and two-person approval gate.', 'approval'),
    'teardown': ('Begin teardown', 'Mark the case as being taken out of service; monitoring expectations change.', 'coverage'),
    'transit': ('Mark in transit', 'Mark the case as in transit; monitoring expectations change.', 'coverage'),
    'unknown': ('Mark state unknown', 'Record that this case’s operational state is uncertain.', 'change')
}


def stamp():
    return dt.datetime.now(dt.timezone.utc).isoformat().replace('+00:00', 'Z')


class Denied(Exception):
    def __init__(self, status, code):
        self.status, self.code = status, code


class AtomicConnection:
    """Keep legacy helper commits inside one adapter-owned transaction."""
    def __init__(self, connection): self.connection = connection
    def commit(self): pass
    def __getattr__(self, name): return getattr(self.connection, name)


class Bridge:
    def __init__(self, database, state_database, secret, native_path, policy_path, mutations=False):
        if len(secret) < 32: raise ValueError('A dedicated bridge key of at least 32 bytes is required')
        self.database, self.state_database, self.secret = str(database), str(state_database), secret
        self.native_path, self.policy_path, self.mutations = Path(native_path), Path(policy_path), mutations
        self.lock = threading.Lock()
        with contextlib.closing(sqlite3.connect(self.state_database)) as db, db:
            db.execute('CREATE TABLE IF NOT EXISTS nonces (nonce TEXT PRIMARY KEY, expires INTEGER NOT NULL)')

    def connect(self, write=False):
        db = sqlite3.connect('file:' + self.database + ('?mode=rw' if write else '?mode=ro'), uri=True, timeout=5)
        db.row_factory = sqlite3.Row
        if not write: db.execute('PRAGMA query_only=ON')
        return db

    def authenticate(self, headers, raw):
        timestamp, nonce = headers.get('X-BMES-Time', ''), headers.get('X-BMES-Nonce', '')
        signature = headers.get('X-BMES-Signature', '')
        if not re.fullmatch(r'[0-9]{10}', timestamp) or abs(time.time() - int(timestamp)) > 30:
            raise Denied(401, 'bridge_authentication_failed')
        if not re.fullmatch(r'[a-f0-9-]{36}', nonce) or not re.fullmatch(r'[a-f0-9]{64}', signature):
            raise Denied(401, 'bridge_authentication_failed')
        signed = b'POST\n' + RPC_PATH.encode() + b'\n' + timestamp.encode() + b'\n' + nonce.encode() + b'\n' + raw
        expected = hmac.new(self.secret, signed, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(signature, expected): raise Denied(401, 'bridge_authentication_failed')
        with contextlib.closing(sqlite3.connect(self.state_database, timeout=5)) as db, db:
            db.execute('DELETE FROM nonces WHERE expires < ?', (int(time.time()),))
            try: db.execute('INSERT INTO nonces VALUES (?,?)', (nonce, int(time.time()) + 90))
            except sqlite3.IntegrityError: raise Denied(409, 'bridge_request_replayed') from None

    def actor(self, db, body):
        actor = body.get('actor')
        if not isinstance(actor, dict) or actor.get('tenant') != 'bmes': raise Denied(403, 'tenant_denied')
        ident, systems = actor.get('id'), actor.get('systems')
        if not isinstance(ident, str) or not re.fullmatch(r'[1-9][0-9]{0,15}', ident): raise Denied(403, 'not_authorized')
        if not isinstance(systems, list) or not systems or any(x not in SYSTEMS for x in systems): raise Denied(403, 'system_denied')
        row = db.execute('SELECT role, enabled FROM blue_telegram_users WHERE user_id=?', (ident,)).fetchone()
        if not row or row['enabled'] != 1 or row['role'] not in ('admin', 'viewer', 'station'): raise Denied(403, 'not_authorized')
        # A stale app roster cannot elevate or silently change a central role.
        if actor.get('role') != row['role']: raise Denied(403, 'role_changed_sign_in_again')
        return {'id': ident, 'role': row['role'], 'systems': list(dict.fromkeys(systems))}

    def system(self, body, actor):
        key = body.get('system')
        if key not in actor['systems']: raise Denied(403, 'system_denied')
        return SYSTEMS[key]

    def snapshot(self, db, system):
        op = db.execute('SELECT state,changed_at FROM operational_state WHERE scope=?', ('blue_moon:' + system,)).fetchone()
        cycle = db.execute('SELECT cycle_id,started_at FROM blue_setup_cycles WHERE system_name=? AND completed_at IS NULL ORDER BY id DESC LIMIT 1', (system,)).fetchone()
        checks, confirmations = [], 0
        if cycle:
            checks = [dict(x) for x in db.execute('SELECT check_key,status,source,updated_at FROM blue_readiness_checks WHERE cycle_id=? AND system_name=? ORDER BY check_key', (cycle['cycle_id'], system))]
            confirmations = db.execute('SELECT COUNT(DISTINCT confirmer_id) FROM blue_confirmations WHERE cycle_id=? AND system_name=?', (cycle['cycle_id'], system)).fetchone()[0]
        probe = db.execute("SELECT observed_at,target_type,success FROM probe_runs WHERE target_name=? AND target_type='tailscale_tsmp' ORDER BY id DESC LIMIT 1", (system,)).fetchone()
        report = db.execute('SELECT observed_at,received_at,payload_json FROM blue_field_current WHERE system_id=?', (system,)).fetchone()
        field = {'verified': False, 'observedAt': None, 'issues': ['No field report received.']}
        if report:
            try:
                payload = json.loads(report['payload_json'])
                policy = json.loads(self.policy_path.read_bytes())
                if payload.get('system_id') != system: raise ValueError('identity mismatch')
                state, issues = evidence.evaluate(payload, policy)
                field = {'verified': state == 'healthy', 'observedAt': report['observed_at'], 'issues': issues}
            except (OSError, ValueError, TypeError, AttributeError):
                field = {'verified': False, 'observedAt': report['observed_at'], 'issues': ['Field report or approved camera/storage policy unavailable.']}
        history_id = db.execute('SELECT MAX(id) FROM operational_state_history WHERE scope=?', ('blue_moon:'+system,)).fetchone()[0]
        revision = hashlib.sha256(json.dumps([history_id, dict(op) if op else None, dict(cycle) if cycle else None, checks, confirmations], sort_keys=True).encode()).hexdigest()
        return {'id': system.removesuffix('-ser5'), 'state': op['state'] if op else 'UNKNOWN', 'stateChangedAt': op['changed_at'] if op else None, 'revision': revision,
                'cycleId': cycle['cycle_id'] if cycle else None, 'checks': checks, 'confirmations': confirmations,
                'lastProbe': dict(probe) if probe else None, 'recording': field, 'overnight': 'not_verified'}

    def catalog(self, actor):
        result = []
        for key, (label, description, kind) in LABELS.items():
            if (key == 'delivery' or key in WRITES) and actor['role'] != 'admin': continue
            enabled = key in READS or self.mutations
            result.append({'id': key, 'label': label, 'description': description, 'kind': kind,
                           'systemRequired': key not in ('overview', 'history', 'delivery'), 'enabled': enabled,
                           'reason': None if enabled else 'Operational commands have not been enabled on the bridge.'})
        return result

    def native(self):
        spec = importlib.util.spec_from_file_location('watchtower_native_readiness', self.native_path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def mutate(self, db, actor, body, before):
        command = body['command']
        if actor['role'] != 'admin': raise Denied(403, 'administrator_required')
        if not self.mutations: raise Denied(503, 'operational_commands_unavailable')
        if body.get('confirmed') is not True: raise Denied(409, 'explicit_confirmation_required')
        expected = body.get('expected')
        if not isinstance(expected, dict) or expected.get('state') != before['state'] or expected.get('cycleId') != before['cycleId'] or expected.get('revision') != before['revision']:
            raise Denied(409, 'system_changed_refresh_before_acting')
        system = self.system(body, actor)
        if command == 'begin_setup' and before['state'] == 'DEPLOYED': raise Denied(409, 'active_coverage_begin_setup_denied')
        if command in ('confirm_ready', 'deploy'):
            if before['state'] != 'SETUP' or not before['cycleId']: raise Denied(409, 'active_setup_cycle_required')
            if not before['recording']['verified']: raise Denied(409, 'fresh_recording_evidence_required')
            probe = before['lastProbe']
            try: network_age = evidence.age(probe['observed_at'])
            except (TypeError, ValueError, KeyError): raise Denied(409, 'fresh_network_evidence_required') from None
            if probe['success'] != 1 or network_age > 480: raise Denied(409, 'fresh_network_evidence_required')
            # The installed legacy field guard can infer live view from recent
            # recordings. That inference must never authorize a web approval.
            if any(c['check_key'].startswith('camera_') and c['source'] == 'field_reporter' for c in before['checks']):
                raise Denied(409, 'independent_live_view_check_required')
        native = self.native()
        conn = AtomicConnection(db)
        who = 'telegram:' + actor['id']
        note = 'Requested by verified user through BMES controls'
        # Legacy functions run unchanged; only transaction ownership is adapted.
        with contextlib.redirect_stdout(io.StringIO()):
            if command == 'begin_setup': native.begin_setup(conn, system, who, note)
            elif command == 'set_check':
                check, status = body.get('check'), body.get('status')
                if check not in MANUAL_CHECKS or status not in ('PASS', 'FAIL', 'PENDING'): raise Denied(400, 'invalid_manual_check')
                native.set_check(conn, system, check, status, who, note)
            elif command == 'confirm_ready': native.confirm(conn, system, actor['id'], 'Verified administrator')
            elif command == 'deploy': native.deploy(conn, system, who, note)
            else: native.set_non_deployed_state(conn, system, command.upper(), who, note)

    def handle(self, body):
        if not isinstance(body, dict): raise Denied(400, 'invalid_request')
        command = body.get('command')
        if command == 'health':
            # Used only by signed installation checks; no staff/system data.
            with contextlib.closing(self.connect()) as db:
                for table in ('blue_telegram_users', 'blue_setup_cycles', 'blue_readiness_checks', 'blue_field_current', 'operational_state'):
                    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone(): raise Denied(503, 'watchtower_schema_unavailable')
            return {'service': 'bmes-watchtower-bridge', 'protocol': 1, 'observedAt': stamp(), 'databaseReadable': True}
        if not isinstance(command, str) or command not in READS | WRITES | {'describe'}: raise Denied(400, 'unknown_command')
        write = command in WRITES
        # Only mutations acquire a write connection. No schema/roster seeding is
        # called by inspection commands, unlike the native CLI initialization.
        with self.lock, contextlib.closing(self.connect(write)) as db, db:
            if write: db.execute('BEGIN IMMEDIATE')
            actor = self.actor(db, body)
            if write and actor['role'] != 'admin': raise Denied(403, 'administrator_required')
            if write and not self.mutations: raise Denied(503, 'operational_commands_unavailable')
            if command == 'describe': return {'service': 'bmes-watchtower-bridge', 'protocol': 1, 'observedAt': stamp(), 'role': actor['role'], 'commands': self.catalog(actor)}
            started = stamp()
            steps = [{'label': 'Verify account and system permissions', 'completedAt': started}]
            if command == 'delivery':
                if actor['role'] != 'admin': raise Denied(403, 'administrator_required')
                counts = db.execute('SELECT COUNT(*), SUM(CASE WHEN r.started_at IS NOT NULL AND r.blocked=0 AND r.enabled=1 THEN 1 ELSE 0 END) FROM blue_alert_recipients r JOIN blue_telegram_users u USING(user_id) WHERE u.enabled=1').fetchone()
                last = db.execute("SELECT MAX(sent_at) FROM blue_alert_deliveries WHERE status='sent'").fetchone()[0]
                data = {'enrolledRecipients': counts[0], 'activatedRecipients': counts[1] or 0, 'lastAcceptedAt': last, 'receipt': 'Telegram acceptance does not prove device receipt or human acknowledgment.'}
            elif command == 'history':
                scopes = ['blue_moon:' + SYSTEMS[x] for x in actor['systems']]
                sql = 'SELECT scope,old_state,new_state,changed_at FROM operational_state_history WHERE scope IN (' + ','.join('?' for _ in scopes) + ') ORDER BY id DESC LIMIT 20'
                data = {'events': [dict(x) for x in db.execute(sql, scopes)]}
            elif command == 'overview': data = {'systems': [self.snapshot(db, SYSTEMS[x]) for x in actor['systems']]}
            else:
                system = self.system(body, actor)
                before = self.snapshot(db, system)
                steps.append({'label': 'Read current case and setup cycle', 'completedAt': stamp()})
                if write:
                    request_id = body.get('requestId')
                    if not isinstance(request_id, str) or not re.fullmatch(r'[a-f0-9-]{36}', request_id): raise Denied(400, 'request_id_required')
                    digest = hashlib.sha256(json.dumps(body, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
                    old = db.execute('SELECT actor_id,request_hash,result_json FROM bmes_controls_actions WHERE request_id=?', (request_id,)).fetchone()
                    if old:
                        if old['actor_id'] != actor['id'] or old['request_hash'] != digest: raise Denied(409, 'request_id_conflict')
                        return json.loads(old['result_json'])
                    self.mutate(db, actor, body, before)
                    steps.append({'label': 'Execute existing Watchtower command and approval checks', 'completedAt': stamp()})
                    data = {'system': self.snapshot(db, system)}
                else:
                    data = {'system': before}
                    if command == 'review_setup':
                        steps.append({'label': 'Re-evaluate report age, camera writes, playback and intended storage', 'completedAt': stamp()})
                        data['review'] = {'recordingVerified': before['recording']['verified'], 'approvalRecorded': False,
                                          'message': 'This review does not record a human confirmation or approve deployment.'}
            steps.append({'label': 'Return the observed result', 'completedAt': stamp()})
            result = {'command': command, 'observedAt': stamp(), 'source': 'Watchtower', 'steps': steps, 'data': data}
            if write:
                db.execute('INSERT INTO bmes_controls_actions VALUES (?,?,?,?,?,?)', (body['requestId'], actor['id'], command, digest, json.dumps(result), stamp()))
            return result


def serve(bridge, host='127.0.0.1', port=8795):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args): pass  # Do not log identities, credentials or payloads.
        def reply(self, status, value):
            raw = json.dumps(value).encode()
            self.send_response(status)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Content-Length', str(len(raw)))
            self.end_headers(); self.wfile.write(raw)
        def do_POST(self):
            try:
                if self.path != RPC_PATH: raise Denied(404, 'not_found')
                length = self.headers.get('Content-Length', '')
                if not length.isdigit() or not 0 < int(length) <= 12000: raise Denied(413, 'invalid_request_size')
                if self.headers.get('Content-Type') != 'application/json': raise Denied(415, 'json_required')
                self.connection.settimeout(10)
                raw = self.rfile.read(int(length))
                if len(raw) != int(length): raise Denied(400, 'invalid_request')
                bridge.authenticate(self.headers, raw)
                try: body = json.loads(raw)
                except (ValueError, UnicodeDecodeError): raise Denied(400, 'invalid_request') from None
                result = bridge.handle(body)
                self.reply(200, result)
            except Denied as exc: self.reply(exc.status, {'error': exc.code})
            except RuntimeError: self.reply(409, {'error': 'existing_watchtower_gate_blocked_command'})
            except Exception: self.reply(503, {'error': 'watchtower_command_unavailable'})
        def do_GET(self): self.reply(405, {'error': 'method_not_allowed'})
    server = ThreadingHTTPServer((host, port), Handler)
    server.daemon_threads = True
    return server


if __name__ == '__main__':
    credential = Path(os.environ.get('CREDENTIALS_DIRECTORY', '/etc/bmes-controls-bridge')) / 'bridge_secret'
    bridge = Bridge('/opt/ddk-watchtower/data/watchtower.db', '/var/lib/bmes-controls-bridge/requests.db', credential.read_bytes().strip(),
                    '/opt/ddk-watchtower/app/blue_readiness.py', '/etc/ddk-watchtower/blue-field-policy.json',
                    mutations=os.environ.get('BMES_ENABLE_OPERATIONS') == '1')
    serve(bridge).serve_forever()
