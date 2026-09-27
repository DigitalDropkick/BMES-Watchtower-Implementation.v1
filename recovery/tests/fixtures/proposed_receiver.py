# Test-only source fixture; no HTTP listener or production initialization.
import datetime
import blue_field_evidence as evidence
import hashlib
import hmac
import json
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
DB_PATH = Path('/nonexistent/bmes-test-only.sqlite3')
SECRETS = Path('/nonexistent/bmes-test-only-secrets')
ALLOWED_SYSTEMS = {'argus-ser5', 'ranger-ser5', 'sentry-ser5'}
MAX_BODY = 128 * 1024
MAX_CLOCK_SKEW = 600

def utcnow():
    return datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat().replace('+00:00', 'Z')

def parse_time(value):
    return datetime.datetime.fromisoformat(value.replace('Z', '+00:00'))

def connect_db():
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.execute('PRAGMA busy_timeout=30000')
    return conn

def initialize():
    conn = connect_db()
    conn.executescript('\n        CREATE TABLE IF NOT EXISTS blue_field_reports (\n            id INTEGER PRIMARY KEY AUTOINCREMENT,\n            system_id TEXT NOT NULL,\n            received_at TEXT NOT NULL,\n            observed_at TEXT NOT NULL,\n            report_status TEXT NOT NULL,\n            issues_json TEXT NOT NULL,\n            payload_json TEXT NOT NULL\n        );\n\n        CREATE INDEX IF NOT EXISTS\n            idx_blue_field_reports_system_time\n        ON blue_field_reports (\n            system_id,\n            received_at\n        );\n\n        CREATE TABLE IF NOT EXISTS blue_field_current (\n            system_id TEXT PRIMARY KEY,\n            received_at TEXT NOT NULL,\n            observed_at TEXT NOT NULL,\n            report_status TEXT NOT NULL,\n            issues_json TEXT NOT NULL,\n            payload_json TEXT NOT NULL\n        );\n        ')
    conn.commit()
    conn.close()

def evaluate(payload):
    return evidence.evaluate(payload)

class Handler(BaseHTTPRequestHandler):
    server_version = 'DDKFieldReceiver/1.0'

    def log_message(self, fmt, *args):
        print('%s - %s' % (self.address_string(), fmt % args), flush=True)

    def reply(self, status, payload):
        body = json.dumps(payload).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        if self.path != '/field/report':
            self.reply(404, {'ok': False, 'error': 'not_found'})
            return
        system = self.headers.get('X-DDK-System', '')
        if system not in ALLOWED_SYSTEMS:
            self.reply(403, {'ok': False, 'error': 'unknown_system'})
            return
        try:
            length = int(self.headers.get('Content-Length', '0'))
        except Exception:
            length = 0
        if length <= 0 or length > MAX_BODY:
            self.reply(413, {'ok': False, 'error': 'invalid_body_size'})
            return
        body = self.rfile.read(length)
        secret_path = SECRETS / system
        try:
            secret = secret_path.read_text(encoding='utf-8').strip().encode('utf-8')
        except Exception:
            self.reply(500, {'ok': False, 'error': 'secret_unavailable'})
            return
        supplied = self.headers.get('X-DDK-Signature', '')
        expected = hmac.new(secret, body, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(supplied, expected):
            self.reply(401, {'ok': False, 'error': 'invalid_signature'})
            return
        try:
            payload = json.loads(body)
        except Exception:
            self.reply(400, {'ok': False, 'error': 'invalid_json'})
            return
        if not isinstance(payload, dict):
            self.reply(400, {'ok': False, 'error': 'invalid_payload_type'})
            return
        if payload.get('system_id') != system:
            self.reply(400, {'ok': False, 'error': 'identity_mismatch'})
            return
        observed_at = payload.get('observed_at')
        try:
            observed = parse_time(observed_at)
            now = datetime.datetime.now(datetime.timezone.utc)
            skew = abs((now - observed).total_seconds())
            if skew > MAX_CLOCK_SKEW or (observed - now).total_seconds() > evidence.MAX_FUTURE_SECONDS:
                raise ValueError('timestamp stale')
        except Exception:
            self.reply(400, {'ok': False, 'error': 'invalid_timestamp'})
            return
        report_status, issues = evaluate(payload)
        received_at = utcnow()
        serialized = json.dumps(payload, separators=(',', ':'), sort_keys=True)
        issues_json = json.dumps(issues)
        conn = connect_db()
        try:
            conn.execute('BEGIN IMMEDIATE')
            previous = conn.execute('SELECT observed_at FROM blue_field_current WHERE system_id=?', (system,)).fetchone()
            if previous:
                try:
                    previous_time = evidence.parsed(previous[0])
                except (ValueError, TypeError, OverflowError):
                    previous_time = None
                if previous_time is not None and (previous_time - now).total_seconds() <= evidence.MAX_FUTURE_SECONDS and (observed <= previous_time):
                    self.reply(409, {'ok': False, 'error': 'report_not_newer'})
                    return
            conn.execute('\n                INSERT INTO blue_field_reports (\n                    system_id,\n                    received_at,\n                    observed_at,\n                    report_status,\n                    issues_json,\n                    payload_json\n                )\n                VALUES (?, ?, ?, ?, ?, ?)\n                ', (system, received_at, observed_at, report_status, issues_json, serialized))
            conn.execute('\n                INSERT INTO blue_field_current (\n                    system_id,\n                    received_at,\n                    observed_at,\n                    report_status,\n                    issues_json,\n                    payload_json\n                )\n                VALUES (?, ?, ?, ?, ?, ?)\n\n                ON CONFLICT(system_id)\n                DO UPDATE SET\n                    received_at=\n                        excluded.received_at,\n                    observed_at=\n                        excluded.observed_at,\n                    report_status=\n                        excluded.report_status,\n                    issues_json=\n                        excluded.issues_json,\n                    payload_json=\n                        excluded.payload_json\n                ', (system, received_at, observed_at, report_status, issues_json, serialized))
            conn.commit()
        finally:
            conn.close()
        self.reply(202, {'ok': True, 'system_id': system, 'status': report_status, 'issues': issues})
