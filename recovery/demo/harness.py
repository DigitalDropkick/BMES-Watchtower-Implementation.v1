"""Run the source-derived production receiver over loopback and the real guard.

Only I/O boundaries (local database, synthetic auth, policy and optional logical
clock) change. The receiver method is patched with the reviewed production patch.
No production controller configuration or external action adapter is loaded.
"""
import ast
import datetime as dt
import hashlib
import hmac
import http.client
from http.server import ThreadingHTTPServer
import importlib.util
import json
from pathlib import Path
import sqlite3
import subprocess
import threading
import time
from types import SimpleNamespace
from unittest.mock import patch

from bridge.vendor import blue_field_evidence as bridge
from recovery.normal_evidence import assess, ts
from recovery.recording_evidence import canonical, stamp
from recovery.staged import sentry_normal_guard as normal

ROOT = Path(__file__).resolve().parents[2]
SYSTEM = 'sentry-ser5'
DEMO_KEY = b'BMES-SYNTHETIC-DEMO-ONLY-NOT-A-PRODUCTION-CREDENTIAL'


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


class Clock:
    def __init__(self, realtime=False):
        self.realtime = realtime
        self.value = time.time()

    def __call__(self):
        # Logical time has the same microsecond resolution as the wire contract.
        # A frozen sub-microsecond value can otherwise precede its own serialized
        # receipt by <1us. Real wall time is never rounded or advanced here.
        return time.time() if self.realtime else dt.datetime.fromtimestamp(self.value, dt.timezone.utc).timestamp()

    def advance(self, seconds):
        if self.realtime:
            time.sleep(seconds)
        else:
            self.value += seconds


def policy():
    return dict(mode='observe', policy_status='APPROVED', measurement_version=3,
                system_id=SYSTEM, deployment_id='synthetic-demo-deployment',
                inventory_version='synthetic-four-camera-inventory', cycle_id='synthetic-demo-cycle',
                camera_ids=[1, 2, 3, 4], disk_identity_digest='d' * 64,
                report_fresh_seconds=180, media_age_seconds=1200)


def report(at, expected=None):
    """Invented measurements, never a claim about actual Sentry media."""
    p = expected or policy()
    template = json.loads((Path(__file__).parent / 'synthetic-report.json').read_text())
    template.update(system_id=SYSTEM, deployment_id=p['deployment_id'],
                    inventory_version=p['inventory_version'], cycle_id=p['cycle_id'])
    template['storage']['disk_identity_digest'] = p['disk_identity_digest']
    base = ts(template['observed_at'])
    def shift(v):
        if isinstance(v, dict):
            for k, item in v.items():
                if k.endswith('_at') and isinstance(item, str):
                    v[k] = stamp(ts(item) + at - base)
                else:
                    shift(item)
        elif isinstance(v, list):
            for item in v:
                shift(item)
    shift(template)
    return template


def receiver_module(root, clock):
    fixture = ROOT / 'recovery/tests/fixtures/legacy_receiver.py'
    spec = importlib.util.spec_from_file_location('bmes_demo_receiver', fixture)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    target = root / 'source-derived-receiver-method.py'
    target.write_text('class Patched:\n' + (ROOT / 'recovery/tests/fixtures/normal_receiver_method.txt').read_text())
    done = subprocess.run(['patch', '--batch', '--fuzz=0', str(target),
                           str(ROOT / 'recovery/staged/sentry-normal-receiver.patch')],
                          capture_output=True, text=True, timeout=5)
    if done.returncode:
        raise ValueError('reviewed receiver patch no longer applies')
    tree = ast.parse(target.read_text())
    method = tree.body[0].body[0]
    method_hash = hashlib.sha256(ast.dump(method, include_attributes=False).encode()).hexdigest()
    exec(compile(tree, str(target), 'exec'), module.__dict__)
    module.Handler.do_POST = module.Patched.do_POST
    module.Handler.log_message = lambda *args: None
    module.DB_PATH = root / 'watchtower-demo.sqlite3'
    module.SECRETS = root / 'synthetic-auth'
    module.SECRETS.mkdir(mode=0o700)
    (module.SECRETS / SYSTEM).write_bytes(DEMO_KEY)
    (module.SECRETS / SYSTEM).chmod(0o600)
    module.ALLOWED_SYSTEMS = {SYSTEM}
    class DemoDatetime(dt.datetime):
        @classmethod
        def now(cls, tz=None):
            return dt.datetime.fromtimestamp(clock(), tz)
    module.datetime = SimpleNamespace(datetime=DemoDatetime, timezone=dt.timezone)
    module.initialize()
    return module, method_hash


class Harness:
    """One per process: restored module I/O bindings, private fresh root, loopback only."""
    def __init__(self, root, clock=None):
        self.root = Path(root)
        if not self.root.is_dir() or any(self.root.iterdir()):
            raise ValueError('demo requires a new empty directory')
        self.clock = clock or Clock()
        self.policy = policy()
        self.module, self.receiver_hash = receiver_module(self.root, self.clock)
        self.db_path = self.module.DB_PATH
        self.policy_path = self.root / 'policy.json'
        self.policy_path.write_text(json.dumps({'normal_recording': self.policy}))
        self.patches = [patch.object(bridge, 'POLICY_PATH', self.policy_path),
                        patch.object(normal, 'time', SimpleNamespace(time=self.clock))]
        self.server = None
        self.thread = None
        with self.connect() as db:
            db.executescript('''
                CREATE TABLE blue_setup_cycles(id INTEGER PRIMARY KEY,system_name,cycle_id,completed_at);
                CREATE TABLE blue_readiness_checks(cycle_id,system_name,check_key,status,source,updated_by,updated_at);
                CREATE TABLE operational_state(scope,state,changed_at);
                CREATE TABLE demo_guard_current(system_id PRIMARY KEY,field_state,recording_states_json,evaluated_at);
                CREATE TABLE blue_confirmations(system_name,cycle_id,approver);
            ''')
            db.execute('INSERT INTO blue_setup_cycles VALUES (1,?,?,NULL)', (SYSTEM, self.policy['cycle_id']))
            db.execute('INSERT INTO operational_state VALUES (?,?,?)', ('blue_moon:'+SYSTEM, 'SETUP', 'synthetic-binding'))
            keys = ['hardware_complete', 'telegram_ready'] + [f'camera_{i}_live' for i in range(1,5)]
            for key in keys + [f'recording_{i}_growing' for i in range(1,5)]:
                db.execute('INSERT INTO blue_readiness_checks VALUES (?,?,?,?,?,?,?)',
                           (self.policy['cycle_id'], SYSTEM, key, 'PENDING' if key.startswith('recording_') else 'PASS',
                            'synthetic-human', 'synthetic-operator', 'synthetic-prior'))
        self.human_before = self.human_rows()

    def connect(self):
        return sqlite3.connect(self.db_path, timeout=2)

    def __enter__(self):
        for p in self.patches:
            p.start()
        class BoundedServer(ThreadingHTTPServer):
            daemon_threads = True
            def get_request(self):
                sock, addr = super().get_request()
                sock.settimeout(2)
                return sock, addr
        try:
            self.server = BoundedServer(('127.0.0.1', 0), self.module.Handler)
            self.thread = threading.Thread(target=self.server.serve_forever, kwargs={'poll_interval':.05}, daemon=True)
            self.thread.start()
        except BaseException:
            for p in reversed(self.patches):
                p.stop()
            raise
        return self

    def __exit__(self, *args):
        if self.server:
            self.server.shutdown()
            self.server.server_close()
        if self.thread:
            self.thread.join(3)
        for p in reversed(self.patches):
            p.stop()
        # Synthetic HMAC material is deliberately not part of the retained export.
        (self.module.SECRETS / SYSTEM).unlink(missing_ok=True)

    def post(self, payload, *, forged=False):
        raw = json.dumps(payload, allow_nan=False).encode()
        signature = 'invalid-demo-signature' if forged else hmac.new(DEMO_KEY, raw, hashlib.sha256).hexdigest()
        conn = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=3)
        try:
            conn.request('POST', '/field/report', body=raw,
                         headers={'X-DDK-System':SYSTEM, 'X-DDK-Signature':signature,
                                  'Content-Type':'application/json'})
            response = conn.getresponse()
            return response.status, json.loads(response.read(65536))
        finally:
            conn.close()

    def human_rows(self):
        with self.connect() as db:
            return db.execute("SELECT * FROM blue_readiness_checks WHERE check_key NOT LIKE 'recording_%' ORDER BY check_key").fetchall()

    def snapshot(self, name, response=None):
        with self.connect() as db:
            operational = db.execute('SELECT state FROM operational_state').fetchone()[0]
            field, _, _, context, _ = normal.guard(db, SYSTEM, {'normal_recording':self.policy}, operational, self.clock())
            states = context['recording_states']
            # The installed guard entrypoint delegates this calculation to normal.guard;
            # store its return in a demo-only table rather than run the production sweep.
            db.execute('INSERT OR REPLACE INTO demo_guard_current VALUES (?,?,?,?)',
                       (SYSTEM, field, json.dumps(states), stamp(self.clock())))
            checks = dict(db.execute("SELECT check_key,status FROM blue_readiness_checks WHERE check_key LIKE 'recording_%' ORDER BY check_key"))
            rows = db.execute('SELECT id,observed_at,received_at,payload_json,report_status FROM blue_field_reports ORDER BY id').fetchall()
            current = json.loads(rows[-1][3]) if rows else None
            evaluator, issues = bridge.evaluate(current, {'normal_recording':self.policy}, dt.datetime.fromtimestamp(self.clock(), dt.timezone.utc))
            confirmations = db.execute('SELECT count(*) FROM blue_confirmations').fetchone()[0]
        if self.human_rows() != self.human_before or confirmations:
            raise AssertionError('demo altered synthetic human approvals')
        return dict(stage=name, evaluated_at=stamp(self.clock()), field_state=field, evaluator=evaluator,
                    issues=issues, cameras=states, checklist=checks, human_checks_unchanged=True, confirmations=confirmations,
                    accepted_reports=len(rows), response=response,
                    latest=None if not rows else dict(id=rows[-1][0], observed_at=rows[-1][1], received_at=rows[-1][2],
                        digest=digest(current), report_status_at_arrival=rows[-1][4],
                        age_seconds=round(self.clock()-ts(rows[-1][1]),6)))
