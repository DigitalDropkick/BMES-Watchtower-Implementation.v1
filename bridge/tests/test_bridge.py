import hashlib
import contextlib
import datetime as dt
import io
import hmac
import importlib.util
import json
import sqlite3
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from controls_bridge import Bridge, Denied, RPC_PATH, serve

NATIVE = Path(__file__).parent / 'fixtures/blue_readiness.py'
SECRET = b'synthetic-bridge-test-key-never-used-in-production-12345'
ROSTER = {'101': 'admin', '102': 'viewer', '103': 'station', '104': 'admin'}


def actor(ident='101', systems=None):
    return {'id': ident, 'role': ROSTER.get(ident, 'viewer'), 'tenant': 'bmes', 'systems': systems or ['argus', 'sentry', 'ranger']}


class BridgeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.db = self.root / 'watchtower.db'
        spec = importlib.util.spec_from_file_location('fixture_readiness', NATIVE)
        self.native = importlib.util.module_from_spec(spec); spec.loader.exec_module(self.native)
        self.native.DB_PATH = str(self.db)
        db = self.native.connect()
        with contextlib.redirect_stdout(io.StringIO()): self.native.initialize_systems(db)
        db.executescript('''
        CREATE TABLE blue_telegram_users (user_id TEXT PRIMARY KEY,role TEXT,enabled INTEGER);
        CREATE TABLE probe_runs (id INTEGER PRIMARY KEY,observed_at TEXT,target_type TEXT,target_name TEXT,success INTEGER,latency_ms REAL,detail TEXT);
        CREATE TABLE blue_field_current (system_id TEXT PRIMARY KEY,observed_at TEXT,received_at TEXT,payload_json TEXT);
        CREATE TABLE blue_alert_recipients (user_id TEXT,enabled INTEGER,started_at TEXT,blocked INTEGER);
        CREATE TABLE blue_alert_deliveries (status TEXT,sent_at TEXT);
        CREATE TABLE bmes_controls_actions (request_id TEXT PRIMARY KEY,actor_id TEXT,command TEXT,request_hash TEXT,result_json TEXT,created_at TEXT);
        ''')
        db.executemany('INSERT INTO blue_telegram_users VALUES (?,?,1)', ROSTER.items())
        db.commit(); db.close()
        self.bridge = Bridge(self.db, self.root/'requests.db', SECRET, NATIVE, self.root/'policy.json', mutations=True)

    def tearDown(self): self.temp.cleanup()

    def call(self, command, ident='101', **options):
        return self.bridge.handle({'actor': actor(ident), 'command': command, **options})

    def operation(self, command, **options):
        system = options.pop('system', 'sentry')
        ident = options.pop('ident', '101')
        before = self.call('system_status', system=system)['data']['system']
        return self.call(command, ident, system=system, requestId=str(uuid.uuid4()), confirmed=True,
                         expected={'state': before['state'], 'cycleId': before['cycleId'], 'revision': before['revision']}, **options)

    def evidence_fixture(self):
        now = dt.datetime.now(dt.timezone.utc).isoformat()
        policy = {'report_fresh_seconds':180,'systems':{'sentry-ser5':{'cameras':[{'slot':i,'agent_id':i} for i in range(1,5)]}}}
        payload = {'system_id':'sentry-ser5','observed_at':now,'agent':{'process_alive':True,'http_ok':True},
                   'storage':{'free_percent':60,'mount_verified':True,'baseline_confirmed':True},
                   'cameras':[{'id':i,'active':True,'recording_enabled':True,'recording_fresh':True,'growing':True,'playback_verified':True,'playback_checked_at':now} for i in range(1,5)]}
        (self.root/'policy.json').write_text(json.dumps(policy))
        with sqlite3.connect(self.db) as db:
            db.execute('INSERT INTO blue_field_current VALUES (?,?,?,?)',('sentry-ser5',now,now,json.dumps(payload)))
            db.execute("INSERT INTO probe_runs VALUES (1,?,'tailscale_tsmp','sentry-ser5',1,5,'synthetic test')",(now,))
            db.execute("UPDATE blue_readiness_checks SET status='PASS',source='manual'")

    def test_native_two_distinct_approvers_gate_and_completed_cycle_denial(self):
        self.operation('begin_setup'); self.evidence_fixture()
        self.operation('confirm_ready'); self.operation('confirm_ready')
        self.assertEqual(self.call('system_status', system='sentry')['data']['system']['confirmations'],1)
        with self.assertRaises(RuntimeError): self.operation('deploy')
        self.operation('confirm_ready', ident='104')
        self.assertEqual(self.operation('deploy')['data']['system']['state'],'DEPLOYED')
        with self.assertRaises(Denied): self.operation('deploy')

    def test_old_automatic_live_view_inference_cannot_pass_approval(self):
        self.operation('begin_setup'); self.evidence_fixture()
        with sqlite3.connect(self.db) as db: db.execute("UPDATE blue_readiness_checks SET source='field_reporter' WHERE check_key LIKE 'camera_%'")
        with self.assertRaises(Denied) as caught: self.operation('confirm_ready')
        self.assertEqual(caught.exception.code,'independent_live_view_check_required')

    def test_real_legacy_begin_setup_is_atomic_and_scoped(self):
        result = self.operation('begin_setup')
        self.assertEqual(result['data']['system']['state'], 'SETUP')
        self.assertEqual(len(result['data']['system']['checks']), 10)
        self.assertEqual(self.call('system_status', system='argus')['data']['system']['state'], 'UNKNOWN')

    def test_viewers_and_station_have_no_mutation_or_delivery_access(self):
        for ident in ('102', '103'):
            commands = self.call('describe', ident)['commands']
            self.assertTrue(all(c['kind'] == 'read' and c['id'] != 'delivery' for c in commands))
            for command in ('delivery', 'begin_setup', 'teardown', 'confirm_ready', 'deploy'):
                with self.assertRaises(Denied) as caught: self.call(command, ident, system='sentry')
                self.assertEqual(caught.exception.status, 403)

    def test_scope_tenant_and_revocation_are_rechecked(self):
        for a in [actor('999'), {**actor(), 'tenant': 'another-customer'}, {**actor('102'), 'role': 'admin'}]:
            with self.assertRaises(Denied): self.bridge.handle({'actor': a, 'command': 'describe'})
        with self.assertRaises(Denied): self.bridge.handle({'actor': actor(systems=['sentry']), 'command': 'system_status', 'system': 'argus'})
        with sqlite3.connect(self.db) as db: db.execute("UPDATE blue_telegram_users SET enabled=0 WHERE user_id='101'")
        with self.assertRaises(Denied): self.call('describe')

    def test_idempotent_operation_and_conflicting_retry(self):
        before = self.call('system_status', system='sentry')['data']['system']
        body = {'actor': actor(), 'command': 'begin_setup', 'system': 'sentry', 'requestId': str(uuid.uuid4()), 'confirmed': True, 'expected': {'state': before['state'], 'cycleId': before['cycleId'], 'revision': before['revision']}}
        first = self.bridge.handle(body); second = self.bridge.handle(body)
        self.assertEqual(first, second)
        with self.assertRaises(Denied): self.bridge.handle({**body, 'command': 'transit'})
        with sqlite3.connect(self.db) as db: self.assertEqual(db.execute('SELECT COUNT(*) FROM blue_setup_cycles').fetchone()[0], 1)

    def test_stale_confirmation_and_missing_human_confirmation_are_denied(self):
        self.operation('begin_setup')
        for options in ({'confirmed': False}, {'confirmed': True, 'expected': {'state': 'UNKNOWN', 'cycleId': None}}):
            with self.assertRaises(Denied): self.call('transit', system='sentry', requestId=str(uuid.uuid4()), **options)
        self.assertEqual(self.call('system_status', system='sentry')['data']['system']['state'], 'SETUP')

    def test_no_recording_proof_no_approval_even_when_legacy_checks_pass(self):
        self.operation('begin_setup')
        with sqlite3.connect(self.db) as db: db.execute("UPDATE blue_readiness_checks SET status='PASS'")
        for command in ('confirm_ready', 'deploy'):
            with self.assertRaises(Denied) as caught: self.operation(command)
            self.assertEqual(caught.exception.code, 'fresh_recording_evidence_required')
        self.assertFalse(self.call('review_setup', system='sentry')['data']['review']['recordingVerified'])

    def test_manual_recording_override_is_denied(self):
        self.operation('begin_setup')
        with self.assertRaises(Denied): self.operation('set_check', check='recording_1_growing', status='PASS')
        self.operation('set_check', check='hardware_complete', status='PASS')
        checks = self.call('checklist', system='sentry')['data']['system']['checks']
        self.assertEqual(next(c['status'] for c in checks if c['check_key']=='hardware_complete'), 'PASS')

    def test_failed_audit_write_rolls_back_legacy_helper_commits(self):
        with sqlite3.connect(self.db) as db:
            db.execute("CREATE TRIGGER reject_audit BEFORE INSERT ON bmes_controls_actions BEGIN SELECT RAISE(ABORT,'test failure'); END")
        with self.assertRaises(sqlite3.IntegrityError): self.operation('begin_setup')
        with sqlite3.connect(self.db) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM blue_setup_cycles').fetchone()[0], 0)
            self.assertEqual(db.execute("SELECT state FROM operational_state WHERE scope='blue_moon:sentry-ser5'").fetchone()[0], 'UNKNOWN')

    def test_signature_expiry_replay_and_real_http_boundary(self):
        server = serve(self.bridge, port=0)
        thread = threading.Thread(target=server.serve_forever, daemon=True); thread.start()
        base = 'http://127.0.0.1:' + str(server.server_port)
        raw = json.dumps({'actor': actor(), 'command': 'describe'}).encode()
        def request(headers):
            return urllib.request.urlopen(urllib.request.Request(base + RPC_PATH, data=raw, headers={'Content-Type': 'application/json', **headers}), timeout=3)
        timestamp, nonce = str(int(time.time())), str(uuid.uuid4())
        message = b'POST\n'+RPC_PATH.encode()+b'\n'+timestamp.encode()+b'\n'+nonce.encode()+b'\n'+raw
        headers = {'X-BMES-Time':timestamp,'X-BMES-Nonce':nonce,'X-BMES-Signature':hmac.new(SECRET,message,hashlib.sha256).hexdigest()}
        try:
            with self.assertRaises(urllib.error.HTTPError) as denied: request({})
            self.assertEqual(denied.exception.code,401)
            with request(headers) as response: self.assertEqual(json.load(response)['protocol'],1)
            with self.assertRaises(urllib.error.HTTPError) as replay: request(headers)
            self.assertEqual(replay.exception.code,409)
            with self.assertRaises(urllib.error.HTTPError): request({**headers,'X-BMES-Time':str(int(time.time())-100)})
        finally: server.shutdown(); server.server_close(); thread.join()


if __name__ == '__main__': unittest.main()
