"""Durable incident state; all external I/O belongs to separate workers.

The watchdog never calls an agent, verifier, or notifier. SQLite transactions are
short and contain no network I/O. A side effect is reserved before dispatch; an
ambiguous or expired repair is never retried automatically.
"""
from contextlib import contextmanager
from dataclasses import dataclass
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import time
import uuid


TERMINAL = {"resolved", "cancelled"}
ACTIONS = {"restart_recorder", "start_camera1_recording"}
SAFE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}\Z")
RELEASE_DISABLED = Path(__file__).resolve().parents[1] / "DISABLED"


def identifier(value):
    if not isinstance(value, str) or not SAFE_ID.fullmatch(value):
        raise ValueError("invalid identifier")
    return value


def number(value):
    return type(value) in (int, float) and math.isfinite(value)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


@dataclass(frozen=True)
class Policy:
    data: dict

    @classmethod
    def load(cls, path):
        return cls(json.loads(Path(path).read_text()))

    def __post_init__(self):
        d = self.data
        if d.get("mode") not in {"disabled", "simulation", "pilot"}:
            raise ValueError("invalid mode")
        if d.get("tenant") != "bmes" or d.get("system") != "sentry-ser5":
            raise ValueError("only BMES Sentry is in scope")
        for key in ("policy_version", "deployment"):
            identifier(d.get(key))
        for key in ("resolution_seconds", "ack_seconds", "job_seconds",
                    "verification_seconds", "retry_seconds", "reminder_seconds",
                    "notification_seconds", "system_cooldown_seconds", "system_budget_seconds"):
            if not number(d.get(key)) or not 1 <= d[key] <= 86400:
                raise ValueError("invalid duration: " + key)
        for key in ("max_actions", "notification_attempts", "system_action_budget"):
            if type(d.get(key)) is not int or not 1 <= d[key] <= 10:
                raise ValueError("invalid budget: " + key)
        if d["ack_seconds"] > d["resolution_seconds"]:
            raise ValueError("acknowledgment must precede resolution deadline")
        for key in ("allowed_actions", "repairable_faults", "operators", "primary_routes", "escalation_routes"):
            values = d.get(key)
            if not isinstance(values, list) or len(values) != len(set(values)):
                raise ValueError("invalid list: " + key)
            for value in values:
                identifier(value)
        if not set(d["allowed_actions"]) <= ACTIONS:
            raise ValueError("action not implemented")
        if d.get("default_action") is not None and d["default_action"] not in d["allowed_actions"]:
            raise ValueError("default action must be explicitly allowed")
        for key in ("diagnostics_enabled", "repairs_paused"):
            if type(d.get(key, False)) is not bool:
                raise ValueError("invalid switch: " + key)
        if not number(d.get("diagnostic_seconds", 60)) or not 5 <= d.get("diagnostic_seconds", 60) <= 90:
            raise ValueError("invalid diagnostic timeout")
        if not isinstance(d.get("critical_faults", []), list):
            raise ValueError("invalid critical faults")
        for value in d.get("critical_faults", []):
            identifier(value)
        if d.get("diagnostic_agent") is not None:
            identifier(d["diagnostic_agent"])
        if d.get("diagnostic_session_key") is not None and d["diagnostic_session_key"] not in {
                "agent:" + str(d.get("diagnostic_agent")) + suffix for suffix in
                (":bmes-recovery-diagnostics", ":subagent:bmes-recovery-diagnostics")}:
            raise ValueError("unapproved diagnostic session")
        exception = d.get("setup_diagnostic_exception")
        if exception is not None:
            fields = {"approved_by", "authorization", "cycle_id", "issued_at", "expires_at"}
            if (not isinstance(exception, dict) or set(exception) != fields
                    or exception["approved_by"] != "owner"
                    or d["mode"] not in {"disabled", "pilot"}
                    or d.get("pilot_kind") != "diagnostic"
                    or d.get("diagnostic_transport") != "phase31-forced-command"
                    or d.get("repairs_paused") is not True
                    or any(d[k] for k in ("allowed_actions", "repairable_faults", "primary_routes", "escalation_routes"))
                    or d["default_action"] is not None
                    or d.get("notification_routes_file") is not None):
                raise ValueError("SETUP exception requires isolated owner-authorized diagnostics only")
            identifier(exception["authorization"])
            if not isinstance(exception["cycle_id"], str) or str(uuid.UUID(exception["cycle_id"])) != exception["cycle_id"]:
                raise ValueError("invalid SETUP cycle")
            issued, expires = exception["issued_at"], exception["expires_at"]
            if not number(issued) or not number(expires) or issued < 0 or not 0 < expires - issued <= 3600:
                raise ValueError("SETUP exception must expire within one hour")
        if d.get('controlled_pilot'):
            if (d['max_actions'] != 1 or d['resolution_seconds'] != 1800
                    or d['default_action'] != 'start_camera1_recording'
                    or d['allowed_actions'] != ['start_camera1_recording']
                    or d['repairable_faults'] != ['manual_recording_stopped']
                    or not number(d.get('maintenance_expires_at')) or not d.get('pilot_fault_file')):
                raise ValueError('controlled pilot requires fixed scope and finite maintenance')
        if d.get('owner_maintenance'):
            if (d['owner_maintenance'] is not True or d.get('controlled_pilot') is not True
                    or exception is not None or d.get('pilot_kind', 'recovery') != 'recovery'
                    or not d.get('evidence_policy')):
                raise ValueError('owner maintenance requires its separate controlled recovery policy')
        if d["mode"] == "pilot":
            if d.get("default_action") == "start_camera1_recording":
                allowance = d.get("worker_allowance_id")
                if not isinstance(allowance, str) or str(uuid.UUID(allowance)) != allowance:
                    raise ValueError("camera repair requires a separate correlated worker allowance")
            approval = d.get("pilot_approval")
            required = {"policy", "maintenance_window", "worker", "recording_inventory",
                        "notification_recipients", "notification_delivery", "adapter_contract"}
            if d.get("pilot_kind") == "diagnostic":
                required = {"policy", "recording_inventory", "adapter_contract", "scoped_runtime_access", "independent_evidence"}
                if not d.get("repairs_paused") or d["allowed_actions"] or d["default_action"] is not None:
                    raise ValueError("diagnostic pilot must prohibit repairs")
            elif d.get("pilot_kind", "recovery") != "recovery":
                raise ValueError("unknown pilot kind")
            if d.get("policy_status") != "APPROVED" or d["deployment"] == "UNCONFIRMED":
                raise ValueError("pilot requires approved policy and deployment")
            if not isinstance(approval, dict) or any(approval.get(k) is not True for k in required):
                raise ValueError("pilot acceptance gates incomplete")
            if not d["operators"] or (d.get("pilot_kind") != "diagnostic" and (not d["primary_routes"] or not d["escalation_routes"])):
                raise ValueError("pilot operator and notification routes required")
            if not d.get("diagnostics_enabled") or not d.get("diagnostic_agent") or approval.get("diagnostic_contract") is not True:
                raise ValueError("pilot requires bounded agent diagnostics")

    def __getitem__(self, key):
        return self.data[key]

    @property
    def digest(self):
        # Changing policy while incidents are open requires an explicit migration.
        return hashlib.sha256(canonical(self.data).encode()).hexdigest()


SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS incidents (
 id TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, tenant TEXT NOT NULL,
 system TEXT NOT NULL, deployment TEXT NOT NULL, component TEXT NOT NULL,
 fault TEXT NOT NULL, created REAL NOT NULL, deadline REAL NOT NULL,
 ack_due REAL NOT NULL, policy TEXT NOT NULL, state TEXT NOT NULL,
 owner TEXT, acknowledged REAL, attempts INTEGER NOT NULL DEFAULT 0,
 next_action REAL NOT NULL, next_reminder REAL NOT NULL, escalation TEXT,
 resolved REAL, cancelled REAL
);
CREATE UNIQUE INDEX IF NOT EXISTS active_fault ON incidents(fingerprint)
 WHERE state NOT IN ('resolved','cancelled');
CREATE TRIGGER IF NOT EXISTS immutable_deadline BEFORE UPDATE OF deadline,created,policy ON incidents
 BEGIN SELECT RAISE(ABORT, 'incident timing and policy are immutable'); END;
CREATE TABLE IF NOT EXISTS sources (
 source TEXT PRIMARY KEY, incident TEXT NOT NULL REFERENCES incidents(id)
);
CREATE TABLE IF NOT EXISTS jobs (
 id TEXT PRIMARY KEY, incident TEXT NOT NULL REFERENCES incidents(id),
 kind TEXT NOT NULL, action TEXT NOT NULL, state TEXT NOT NULL,
 created REAL NOT NULL, expires REAL NOT NULL, token TEXT, started REAL,
 completed REAL, outcome TEXT, basis REAL, available REAL NOT NULL DEFAULT 0
);
CREATE UNIQUE INDEX IF NOT EXISTS one_active_job ON jobs(incident)
 WHERE state IN ('queued','leased');
CREATE TABLE IF NOT EXISTS notifications (
 id TEXT PRIMARY KEY, incident TEXT NOT NULL REFERENCES incidents(id),
 event TEXT NOT NULL, route TEXT NOT NULL, state TEXT NOT NULL,
 attempts INTEGER NOT NULL DEFAULT 0, next_try REAL NOT NULL,
 token TEXT, lease_until REAL, accepted REAL,
 UNIQUE(incident,event,route)
);
CREATE TABLE IF NOT EXISTS audit (
 sequence INTEGER PRIMARY KEY, incident TEXT, at REAL NOT NULL,
 event TEXT NOT NULL, detail TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS diagnostics (
 job TEXT PRIMARY KEY REFERENCES jobs(id), run_id TEXT NOT NULL,
 session_key TEXT NOT NULL, accepted REAL, result TEXT, snapshot TEXT
);
CREATE TABLE IF NOT EXISTS repair_receipts (
 job TEXT PRIMARY KEY REFERENCES jobs(id), payload TEXT NOT NULL,
 received REAL NOT NULL, accepted INTEGER NOT NULL CHECK(accepted IN (0,1))
);
CREATE TRIGGER IF NOT EXISTS immutable_audit_update BEFORE UPDATE ON audit
 BEGIN SELECT RAISE(ABORT, 'append-only audit'); END;
CREATE TRIGGER IF NOT EXISTS immutable_audit_delete BEFORE DELETE ON audit
 BEGIN SELECT RAISE(ABORT, 'append-only audit'); END;
"""


class Engine:
    def __init__(self, state_dir, policy, clock=time.time):
        self.root, self.policy, self.clock = Path(state_dir), policy, clock
        self.database = self.root / "recovery.sqlite3"
        self.kill_file = self.root / "DISABLED"
        self.pause_file = self.root / "PAUSE_REPAIRS"

    @property
    def repairs_paused(self):
        return self.policy.data.get("repairs_paused", False) or self.pause_file.exists()

    def pause_repairs(self):
        """Fail-safe local control; does not disable tracking or alter policy."""
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        fd = os.open(self.pause_file, os.O_CREAT | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
        os.close(fd)

    @property
    def enabled(self):
        return self.policy["mode"] != "disabled" and not self.kill_file.exists() and not RELEASE_DISABLED.exists()

    @contextmanager
    def transaction(self):
        if not self.enabled:
            yield None
            return
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        if self.database.is_symlink():
            raise ValueError("state database must not be a symlink")
        # Exclusive creation avoids the default SQLite world-readable mode.
        fd = os.open(self.database, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        os.close(fd)
        db = sqlite3.connect(self.database, timeout=2, isolation_level=None)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA foreign_keys=ON")
            # First startup can race another role while SQLite switches journal
            # modes; that PRAGMA can report BUSY without honoring busy_timeout.
            # Retry only this initialization lock, with an absolute local bound.
            init_deadline = time.monotonic() + 2
            while True:
                try:
                    db.execute("PRAGMA journal_mode=WAL")
                    break
                except sqlite3.OperationalError as error:
                    if "locked" not in str(error) or time.monotonic() >= init_deadline:
                        raise
                    time.sleep(0.01)
            db.execute("PRAGMA synchronous=FULL")
            db.executescript(SCHEMA)
            db.execute("BEGIN IMMEDIATE")
            if not self.enabled:
                db.rollback()
                yield None
                return
            saved = db.execute("SELECT value FROM meta WHERE key='policy'").fetchone()
            if saved and saved[0] != self.policy.digest:
                raise ValueError("state belongs to a different policy; explicit migration required")
            db.execute("INSERT OR IGNORE INTO meta VALUES ('policy',?)", (self.policy.digest,))
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def now(self, db):
        value = self.clock()
        if not number(value):
            raise ValueError("invalid clock")
        row = db.execute("SELECT value FROM meta WHERE key='clock'").fetchone()
        if row and value < float(row[0]) - 2:
            db.execute("INSERT OR REPLACE INTO meta VALUES ('clock_fault','1')")
        # Backwards wall-clock jumps must not restart a budget, even after restart.
        value = max(value, float(row[0]) if row else value)
        db.execute("INSERT OR REPLACE INTO meta VALUES ('clock',?)", (str(value),))
        return value

    @staticmethod
    def clock_fault(db):
        return bool(db.execute("SELECT 1 FROM meta WHERE key='clock_fault'").fetchone())

    def audit(self, db, ident, now, event, detail=None):
        db.execute("INSERT INTO audit(incident,at,event,detail) VALUES (?,?,?,?)",
                   (ident, now, event, canonical(detail or {})))

    def notify(self, db, ident, now, event, escalation=False):
        routes = self.policy["escalation_routes" if escalation else "primary_routes"]
        for route in routes:
            db.execute("INSERT OR IGNORE INTO notifications(id,incident,event,route,state,next_try) "
                       "VALUES (?,?,?,?, 'queued',?)", (str(uuid.uuid4()), ident, event, route, now))
        if not routes:
            self.audit(db, ident, now, "notification_unrouted", {"event": event})

    def ingest(self, event):
        if not self.enabled:
            return None
        required = {"source", "tenant", "system", "deployment", "component", "fault", "detected_at"}
        if set(event) != required:
            raise ValueError("invalid event fields; raw customer payloads are not accepted")
        for key in required - {"detected_at"}:
            identifier(event[key])
        for key in ("tenant", "system", "deployment"):
            if event[key] != self.policy[key]:
                raise ValueError("event outside approved scope")
        if not number(event["detected_at"]):
            raise ValueError("invalid detection time")
        fingerprint = hashlib.sha256(canonical({k: event[k] for k in
            ("tenant", "system", "deployment", "component", "fault")}).encode()).hexdigest()
        with self.transaction() as db:
            if db is None:
                return None
            now = self.now(db)
            if event["detected_at"] > now or event["detected_at"] < 0:
                raise ValueError("detection time outside valid range")
            old = db.execute("SELECT incident FROM sources WHERE source=?", (event["source"],)).fetchone()
            if old:
                row = db.execute("SELECT fingerprint FROM incidents WHERE id=?", (old[0],)).fetchone()
                if row[0] != fingerprint:
                    raise ValueError("source identity conflict")
                return old[0]
            old = db.execute("SELECT id FROM incidents WHERE fingerprint=? AND state NOT IN "
                             "('resolved','cancelled')", (fingerprint,)).fetchone()
            if not old:
                latest = db.execute("SELECT id,state,resolved FROM incidents WHERE fingerprint=? ORDER BY rowid DESC LIMIT 1",
                                    (fingerprint,)).fetchone()
                # Cancellation is a durable hold for this fault/deployment. A new
                # observation ID must not silently undo an operator's cancellation.
                # Reports observed before a verified resolution are late, not a new
                # recurrence, even if their source identifier was never seen before.
                if latest and (latest["state"] == "cancelled" or
                               (latest["resolved"] is not None and event["detected_at"] <= latest["resolved"])):
                    old = latest
            ident = old[0] if old else str(uuid.uuid4())
            if not old:
                detected = event["detected_at"]
                if self.policy.data.get('controlled_pilot'):
                    from .pilot_safety import fault
                    f = fault(self.policy.data, now)
                    if now >= self.policy['maintenance_expires_at'] or detected < f['started_at']:
                        raise ValueError('controlled fault timing mismatch')
                    detected = f['started_at']
                deadline = detected + self.policy["resolution_seconds"]
                db.execute("INSERT INTO incidents(id,fingerprint,tenant,system,deployment,component,fault,"
                           "created,deadline,ack_due,policy,state,next_action,next_reminder) "
                           "VALUES (?,?,?,?,?,?,?,?,?,?,?,'open',?,?)",
                           (ident, fingerprint, event["tenant"], event["system"], event["deployment"],
                            event["component"], event["fault"], detected, deadline,
                            0, self.policy.digest, now,
                            deadline + self.policy["reminder_seconds"]))
                self.audit(db, ident, now, "opened", {"deadline": deadline})
                if self.policy.data.get('owner_maintenance'):
                    from .owner_maintenance import require_config
                    window = require_config(self.policy.data, now)
                    self.audit(db, ident, now, 'owner_maintenance_exception', {
                        'pilot_id': window['window_id'], 'candidate_commit': window['candidate_commit'],
                        'authorization_sha256': window['owner_authorization_sha256'],
                        'expires_at': window['deadline_epoch'], 'operational_state': 'SETUP',
                    })
                self.notify(db, ident, now, "opened")
                if event["fault"] in self.policy.data.get("critical_faults", []):
                    self.escalate(db, self.incident(db, ident), now, "critical_condition")
            db.execute("INSERT INTO sources VALUES (?,?)", (event["source"], ident))
            return ident

    def authorize(self, actor):
        if actor not in self.policy["operators"]:
            raise PermissionError("operator not authorized")

    def acknowledge(self, ident, actor):
        if not self.enabled:
            return False
        self.authorize(actor)
        with self.transaction() as db:
            if db is None:
                return False
            now = self.now(db)
            row = self.incident(db, ident)
            if row["state"] in TERMINAL:
                return False
            if row["owner"]:
                return row["owner"] == actor
            db.execute("UPDATE incidents SET owner=?,acknowledged=? WHERE id=?", (actor, now, ident))
            db.execute("UPDATE notifications SET state='cancelled' WHERE incident=? AND event='ack_overdue' "
                       "AND state IN ('queued','leased')", (ident,))
            self.audit(db, ident, now, "acknowledged", {"actor": actor})
            return True

    def cancel(self, ident, actor):
        if not self.enabled:
            return False
        self.authorize(actor)
        with self.transaction() as db:
            if db is None:
                return False
            now = self.now(db)
            row = self.incident(db, ident)
            if row["state"] in TERMINAL:
                return row["state"] == "cancelled"
            db.execute("UPDATE incidents SET state='cancelled',cancelled=? WHERE id=?", (now, ident))
            db.execute("UPDATE jobs SET state='cancelled' WHERE incident=? AND state IN ('queued','leased')", (ident,))
            db.execute("UPDATE notifications SET state='cancelled' WHERE incident=? AND state IN ('queued','leased')", (ident,))
            self.audit(db, ident, now, "cancelled", {"actor": actor})
            return True

    @staticmethod
    def incident(db, ident):
        row = db.execute("SELECT * FROM incidents WHERE id=?", (ident,)).fetchone()
        if row is None:
            raise ValueError("unknown incident")
        return row

    def escalate(self, db, row, now, reason):
        # Reason-specific audit/outbox keys prevent repeated sweeps creating noise.
        if not db.execute("SELECT 1 FROM audit WHERE incident=? AND event='escalated' AND detail=?",
                          (row["id"], canonical({"reason": reason}))).fetchone():
            # Only first escalation starts the human ownership timer. Detection,
            # worker acceptance and message delivery are not human acknowledgment.
            db.execute("UPDATE incidents SET state='escalated',escalation=?,ack_due=CASE "
                       "WHEN escalation IS NULL THEN ? ELSE ack_due END WHERE id=?",
                       (reason, now + self.policy["ack_seconds"], row["id"]))
            self.audit(db, row["id"], now, "escalated", {"reason": reason})
            self.notify(db, row["id"], now, "escalated:" + reason, True)

    def sweep(self):
        """Deadline enforcement; deliberately no external calls."""
        with self.transaction() as db:
            if db is None:
                return
            now = self.now(db)
            for row in db.execute("SELECT * FROM incidents WHERE state NOT IN ('resolved','cancelled')").fetchall():
                ident = row["id"]
                if row["escalation"] and row["acknowledged"] is None and now >= row["ack_due"]:
                    self.notify(db, ident, now, "ack_overdue", True)
                stop = self.controlled_stop(db, row, now)
                if stop:
                    self.escalate(db, row, now, stop)
                    db.execute("UPDATE jobs SET state='expired',outcome='unknown' WHERE incident=? AND state IN ('queued','leased')", (ident,))
                    continue
                if self.clock_fault(db):
                    self.escalate(db, row, now, "clock_untrusted")
                    db.execute("UPDATE jobs SET state='expired',outcome='clock_untrusted' WHERE incident=? "
                               "AND state IN ('queued','leased')", (ident,))
                    continue
                if now >= row["deadline"]:
                    self.escalate(db, row, now, "deadline_expired")
                    db.execute("UPDATE jobs SET state='expired',outcome='deadline' WHERE incident=? "
                               "AND state IN ('queued','leased') AND (kind!='verify' OR ?=0)", (ident, int(self.repairs_paused)))
                    if now >= row["next_reminder"]:
                        self.notify(db, ident, now, "overdue:" + str(int(row["next_reminder"])), True)
                        db.execute("UPDATE incidents SET next_reminder=? WHERE id=?",
                                   (now + self.policy["reminder_seconds"], ident))
                    continue
                active = db.execute("SELECT * FROM jobs WHERE incident=? AND state IN ('queued','leased')", (ident,)).fetchone()
                if active and active["kind"] == "repair" and active["state"] == "queued" and self.repairs_paused:
                    db.execute("UPDATE jobs SET state='cancelled',outcome='repairs_paused' WHERE id=?", (active["id"],))
                    active = None
                if active and now >= active["expires"]:
                    db.execute("UPDATE jobs SET state='expired',outcome='unknown' WHERE id=?", (active["id"],))
                    self.audit(db, ident, now, "job_expired", {"job": active["id"], "kind": active["kind"]})
                    if active["kind"] == "repair" and active["state"] == "leased":
                        self.escalate(db, row, now, "repair_outcome_unknown")
                    else:
                        self.escalate(db, row, now, active["kind"] + "_unavailable")
                    continue
                if active or row["state"] != "open" or now < row["next_action"]:
                    continue
                if self.policy.data.get("diagnostics_enabled"):
                    diagnostic = db.execute("SELECT * FROM jobs WHERE incident=? AND kind='diagnose' ORDER BY rowid DESC LIMIT 1", (ident,)).fetchone()
                    if not diagnostic:
                        busy = db.execute("SELECT 1 FROM jobs WHERE kind='diagnose' AND state IN ('queued','leased')").fetchone()
                        if not busy:
                            self.queue_job(db, row, now, "diagnose", "investigate", self.policy.data["diagnostic_seconds"])
                        continue
                    if diagnostic["outcome"] != "success":
                        self.escalate(db, row, now, "diagnostic_unavailable")
                        continue
                if self.repairs_paused:
                    self.queue_job(db, row, now, "verify", "recording_evidence", self.policy["verification_seconds"], row["created"])
                    continue
                if row["attempts"] >= self.policy["max_actions"]:
                    self.escalate(db, row, now, "action_budget_exhausted")
                    continue
                action = self.policy["default_action"]
                if action is None or row["fault"] not in self.policy["repairable_faults"]:
                    self.escalate(db, row, now, "no_approved_action")
                    continue
                # One active repair per system, and a cooldown across incidents.
                busy = db.execute("SELECT 1 FROM jobs j JOIN incidents i ON i.id=j.incident WHERE "
                                  "i.system=? AND j.kind='repair' AND j.state IN ('queued','leased')", (row["system"],)).fetchone()
                last = db.execute("SELECT max(j.started) FROM jobs j JOIN incidents i ON i.id=j.incident "
                                  "WHERE i.system=? AND j.kind='repair'", (row["system"],)).fetchone()[0]
                if busy or (last is not None and now < last + self.policy["system_cooldown_seconds"]):
                    continue
                count = db.execute("SELECT count(*) FROM jobs j JOIN incidents i ON i.id=j.incident "
                                   "WHERE i.system=? AND j.kind='repair' AND j.started>?",
                                   (row["system"], now - self.policy["system_budget_seconds"])).fetchone()[0]
                if count >= self.policy["system_action_budget"]:
                    self.escalate(db, row, now, "system_action_budget_exhausted")
                    continue
                self.queue_job(db, row, now, "repair", action, self.policy["job_seconds"])
            # A repair pause must not blind independent verification after an
            # escalation. The original deadline still escalates on time; a fresh
            # read-only verification lease can establish later recovery.
            if self.repairs_paused and not self.clock_fault(db):
                for row in db.execute("SELECT * FROM incidents WHERE state='escalated'").fetchall():
                    active = db.execute("SELECT * FROM jobs WHERE incident=? AND state IN ('queued','leased')", (row["id"],)).fetchone()
                    if active and active["kind"] == "verify" and now >= active["expires"]:
                        db.execute("UPDATE jobs SET state='expired',outcome='unknown' WHERE id=?", (active["id"],))
                        self.audit(db, row["id"], now, "verification_window_expired", {"job": active["id"]})
                        active = None
                    if not active and now >= row["next_action"]:
                        basis = db.execute("SELECT max(completed) FROM jobs WHERE incident=? AND kind='repair'", (row["id"],)).fetchone()[0]
                        self.queue_job(db, row, now, "verify", "recording_evidence", self.policy["verification_seconds"], basis or row["created"])
            for notice in db.execute("SELECT * FROM notifications WHERE state='leased' AND lease_until<=?", (now,)).fetchall():
                self.delivery_failed(db, notice, now)
            db.execute("INSERT OR REPLACE INTO meta VALUES ('last_sweep',?)", (str(now),))

    def queue_job(self, db, row, now, kind, action, seconds, basis=None):
        ident = str(uuid.uuid4())
        if self.policy.data.get('controlled_pilot') and kind in {'repair','diagnose'}:
            seconds = min(seconds, row['created']+300-now, self.policy['maintenance_expires_at']-now)
        db.execute("INSERT INTO jobs(id,incident,kind,action,state,created,expires,basis) "
                   "VALUES (?,?,?,?,'queued',?,?,?)", (ident, row["id"], kind, action, now,
                        now + seconds if kind == "verify" and self.repairs_paused else min(row["deadline"], now + seconds), basis))
        self.audit(db, row["id"], now, "job_queued", {"job": ident, "kind": kind})
        if kind == "diagnose":
            agent = self.policy.data.get("diagnostic_agent")
            if not agent:
                raise ValueError("diagnostic agent identity required")
            # Dedicated pre-approved recovery session, never a staff session.
            db.execute("INSERT INTO diagnostics(job,run_id,session_key) VALUES (?,?,?)",
                       (ident, ident, self.policy.data.get("diagnostic_session_key") or "agent:" + agent + ":bmes-recovery-diagnostics"))

    def claim(self, kind):
        if kind not in {"repair", "verify", "diagnose"}:
            raise ValueError("invalid job kind")
        self.sweep()
        with self.transaction() as db:
            if db is None:
                return None
            now = self.now(db)
            monitor = kind == "verify" and self.repairs_paused
            row = db.execute("SELECT j.* FROM jobs j JOIN incidents i ON i.id=j.incident WHERE j.kind=? "
                             "AND j.state='queued' AND j.expires>? AND (i.deadline>? OR ?) "
                             "AND (i.state='open' OR (? AND i.state='escalated')) "
                             "AND j.available<=? ORDER BY j.created,j.id LIMIT 1", (kind, now, now, monitor, monitor, now)).fetchone()
            if not row:
                return None
            if kind == "repair" and self.repairs_paused:
                return None
            if kind == "repair" and row["action"] not in self.policy["allowed_actions"]:
                raise PermissionError("action revoked")
            token = str(uuid.uuid4())
            db.execute("UPDATE jobs SET state='leased',token=?,started=? WHERE id=?", (token, now, row["id"]))
            if kind == "repair":
                db.execute("UPDATE incidents SET attempts=attempts+1 WHERE id=?", (row["incident"],))
            incident = self.incident(db, row["incident"])
            self.audit(db, row["incident"], now, "job_claimed", {"job": row["id"], "kind": kind})
            result = dict(row)
            if self.policy.data.get('controlled_pilot'):
                result['fault_started_at'] = incident['created']
            result.update(token=token, started=now, state="leased", deadline=incident["deadline"],
                          system=incident["system"], deployment=incident["deployment"],
                          component=incident["component"], fault=incident["fault"], policy=self.policy.digest)
            if kind == "diagnose":
                diagnostic = db.execute("SELECT run_id,session_key FROM diagnostics WHERE job=?", (row["id"],)).fetchone()
                result.update(dict(diagnostic))
            return result

    def owner_eligible(self, now):
        if self.policy.data.get('owner_maintenance'):
            try:
                from .owner_maintenance import require_config
                require_config(self.policy.data, now)
            except (OSError, ValueError, KeyError, TypeError, sqlite3.Error):
                return False
        return True

    def controlled_stop(self, db, row, now):
        if not self.policy.data.get('controlled_pilot'):
            return None
        if not self.owner_eligible(now):
            return 'owner_maintenance_ineligible'
        if now >= self.policy['maintenance_expires_at']:
            return 'maintenance_expired'
        if (Path(self.policy['pilot_fault_file']).parent/'MANUAL_TAKEOVER').exists():
            return 'manual_takeover'
        if now >= row['created']+300 and not db.execute(
                "SELECT 1 FROM audit WHERE incident=? AND event='camera1_growth_resumed' AND at<?",
                (row['id'], row['created']+300)).fetchone():
            return 'manual_takeover_due'
        return None

    def record_progress(self, job, evidence):
        """Only the independent evidence adapter supplies this non-recovery fact."""
        if not self.policy.data.get('controlled_pilot') or not self.current_lease(job):
            return False
        with self.transaction() as db:
            if db is None: return False
            now=self.now(db); row=self.incident(db,job['incident'])
            if (now >= row['created']+300 or evidence.get('kind') != 'camera1_growth'
                    or evidence.get('system') != row['system'] or evidence.get('deployment') != row['deployment']
                    or evidence.get('independent') is not True or evidence.get('basis') != job['basis']
                    or not number(evidence.get('observed_at')) or not job['basis'] < evidence['observed_at'] <= now
                    or now-evidence['observed_at'] > 180 or not re.fullmatch(r'[0-9a-f]{64}', evidence.get('digest',''))):
                return False
            if not db.execute("SELECT 1 FROM audit WHERE incident=? AND event='camera1_growth_resumed'", (row['id'],)).fetchone():
                self.audit(db,row['id'],now,'camera1_growth_resumed',evidence)
            return True

    def current_lease(self, job):
        """Rechecked immediately before I/O; cancellation fences late results too."""
        if not self.enabled:
            return False
        with self.transaction() as db:
            if db is None:
                return False
            now = self.now(db)
            row = db.execute("SELECT j.*,i.state AS incident_state,i.deadline FROM jobs j "
                             "JOIN incidents i ON i.id=j.incident WHERE j.id=?", (job["id"],)).fetchone()
            monitor = bool(row and row["kind"] == "verify" and self.repairs_paused)
            return bool(not self.clock_fault(db) and row and not (row["kind"] == "repair" and self.repairs_paused)
                        and row["state"] == "leased" and row["incident_state"] in ({"open", "escalated"} if monitor else {"open"})
                        and not self.controlled_stop(db, self.incident(db, row['incident']), now)
                        and row["token"] == job["token"] and now < (row["expires"] if monitor else min(row["expires"], row["deadline"])))

    def complete(self, job, outcome, evidence=None, *, worker_receipt=None, not_dispatched=False):
        """Agent success cannot resolve: only a distinct verification job can."""
        if not self.enabled:
            return False
        if outcome not in {"success", "failed", "unknown"}:
            raise ValueError("invalid outcome")
        with self.transaction() as db:
            if db is None:
                return False
            now = self.now(db)
            stored = db.execute("SELECT * FROM jobs WHERE id=?", (job["id"],)).fetchone()
            if not stored or stored["token"] != job.get("token"):
                return False
            row = self.incident(db, stored["incident"])
            if stored["kind"] == "diagnose":
                raise ValueError("diagnostics require validated structured completion")
            monitor = stored["kind"] == "verify" and self.repairs_paused
            current = not (self.controlled_stop(db, row, now) or self.clock_fault(db) or stored["state"] != "leased"
                    or row["state"] not in ({"open", "escalated"} if monitor else {"open"})
                    or now >= (stored["expires"] if monitor else min(stored["expires"], row["deadline"])))
            if stored["kind"] == "repair" and stored["action"] == "start_camera1_recording":
                from .repair_receipt import validate as validate_receipt
                expected = {**dict(stored), **{k: row[k] for k in ("system", "deployment", "component", "fault", "policy", "deadline")}}
                try:
                    if worker_receipt is not None:
                        validate_receipt(worker_receipt, expected, self.policy.data.get("worker_allowance_id"))
                        if worker_receipt["outcome"] != outcome:
                            raise ValueError("receipt outcome mismatch")
                        saved = db.execute("SELECT payload FROM repair_receipts WHERE job=?", (job["id"],)).fetchone()
                        payload = canonical(worker_receipt)
                        if saved and saved[0] != payload:
                            raise ValueError("conflicting repair receipt")
                        db.execute("INSERT OR IGNORE INTO repair_receipts VALUES (?,?,?,?)", (job["id"], payload, now, int(current)))
                    elif not (not_dispatched is True and outcome == "failed"):
                        raise ValueError("structured camera receipt missing")
                    elif current:
                        self.audit(db, row["id"], now, "repair_not_dispatched", {"job": job["id"], "reason": "fault_not_confirmed_at_dispatch"})
                except (ValueError, KeyError, TypeError, AttributeError):
                    outcome = "unknown"
                    self.audit(db, row["id"], now, "repair_receipt_rejected", {"job": job["id"]})
            if not current:
                self.audit(db, row["id"], now, "late_result_rejected", {"job": stored["id"]})
                return False
            if stored["kind"] == "verify" and outcome == "success":
                # This envelope comes only from the separately configured verifier,
                # never from the repair worker. Store a digest, not footage/payloads.
                valid = (isinstance(evidence, dict) and evidence.get("system") == row["system"]
                         and evidence.get("deployment") == row["deployment"]
                         and evidence.get("independent") is True and evidence.get("healthy") is True
                         and number(evidence.get("observed_at"))
                         and stored["basis"] < evidence["observed_at"] <= now
                         and now - evidence["observed_at"] <= self.policy["verification_seconds"]
                         and isinstance(evidence.get("digest"), str)
                         and re.fullmatch(r"[0-9a-f]{64}", evidence["digest"]))
                if not valid:
                    outcome = "failed"
            db.execute("UPDATE jobs SET state='done',completed=?,outcome=? WHERE id=?", (now, outcome, stored["id"]))
            self.audit(db, row["id"], now, "job_completed", {"job": stored["id"], "kind": stored["kind"], "outcome": outcome})
            if stored["kind"] == "repair":
                if outcome == "unknown":
                    self.escalate(db, row, now, "repair_outcome_unknown")
                else:
                    # Also verify explicit failures: useful work may have recovered
                    # despite a failed transport/result. Never trust agent text.
                    self.queue_job(db, row, now, "verify", "recording_evidence", self.policy["verification_seconds"], now)
            elif outcome == "success":
                db.execute("UPDATE incidents SET state='resolved',resolved=? WHERE id=?", (now, row["id"]))
                db.execute("UPDATE notifications SET state='cancelled' WHERE incident=? AND state IN ('queued','leased')", (row["id"],))
                self.audit(db, row["id"], now, "independently_verified", {"digest": evidence["digest"]})
                self.notify(db, row["id"], now, "resolved")
            elif self.repairs_paused:
                db.execute("UPDATE incidents SET next_action=? WHERE id=?", (now + self.policy["retry_seconds"], row["id"]))
            elif row["attempts"] >= self.policy["max_actions"]:
                self.escalate(db, row, now, "verification_failed")
            else:
                db.execute("UPDATE incidents SET next_action=? WHERE id=?", (now + self.policy["retry_seconds"], row["id"]))
            return True

    def diagnostic_accepted(self, job, receipt):
        if job.get("kind") != "diagnose":
            return False
        if not self.current_lease(job):
            return False
        from .diagnostic_contract import validate_receipt
        validate_receipt(job, receipt)
        with self.transaction() as db:
            if db is None:
                return False
            now = self.now(db)
            current = db.execute("SELECT j.state,j.token,i.state AS incident_state FROM jobs j JOIN incidents i "
                                 "ON i.id=j.incident WHERE j.id=?", (job["id"],)).fetchone()
            if (current["state"] != "leased" or current["token"] != job["token"] or current["incident_state"] != "open"
                    or now >= min(job["expires"], job["deadline"]) or self.clock_fault(db)):
                return False
            db.execute("UPDATE diagnostics SET accepted=COALESCE(accepted,?) WHERE job=?", (now, job["id"]))
            self.audit(db, job["incident"], now, "diagnostic_accepted", {"job": job["id"], "run_id": job["run_id"]})
            return True

    def diagnostic_snapshot(self, job, snapshot):
        from .diagnostic_contract import canonical, validate_snapshot
        validate_snapshot(snapshot)
        if not self.current_lease(job):
            return False
        with self.transaction() as db:
            if db is None:
                return False
            stored_job = db.execute("SELECT j.*,i.state AS incident_state FROM jobs j JOIN incidents i "
                                    "ON i.id=j.incident WHERE j.id=?", (job["id"],)).fetchone()
            now = self.now(db)
            if (not stored_job or stored_job["kind"] != "diagnose" or stored_job["state"] != "leased"
                    or stored_job["incident_state"] != "open" or stored_job["token"] != job["token"]
                    or now >= min(job["expires"], job["deadline"]) or self.clock_fault(db)):
                return False
            db.execute("UPDATE diagnostics SET snapshot=? WHERE job=? AND snapshot IS NULL", (canonical(snapshot), job["id"]))
            stored = db.execute("SELECT snapshot FROM diagnostics WHERE job=?", (job["id"],)).fetchone()
            return stored[0] == canonical(snapshot)

    def diagnostic_complete(self, job, result):
        from .diagnostic_contract import validate_result
        if not self.enabled:
            return False
        with self.transaction() as db:
            if db is None:
                return False
            now = self.now(db)
            stored = db.execute("SELECT * FROM jobs WHERE id=? AND kind='diagnose'", (job["id"],)).fetchone()
            if not stored:
                return False
            row = self.incident(db, stored["incident"])
            if (self.clock_fault(db) or stored["state"] != "leased" or stored["token"] != job["token"]
                    or row["state"] != "open" or now >= min(row["deadline"], stored["expires"])):
                return False
            saved = db.execute("SELECT * FROM diagnostics WHERE job=?", (job["id"],)).fetchone()
            try:
                if saved["accepted"] is None:
                    raise ValueError("no authenticated agent acceptance")
                if saved["snapshot"] != canonical(job.get("snapshot")):
                    raise ValueError("evidence changed after dispatch")
                validate_result(job, result)
                valid = True
            except (ValueError, TypeError, KeyError):
                valid = False
            db.execute("UPDATE jobs SET state='done',completed=?,outcome=? WHERE id=?",
                       (now, "success" if valid else "unknown", job["id"]))
            self.audit(db, row["id"], now, "diagnostic_completed", {"job": job["id"], "valid": valid})
            if valid:
                db.execute("UPDATE diagnostics SET result=? WHERE job=?", (canonical(result), job["id"]))
                # Agent proposals are advisory. The next sweep applies the fixed
                # policy and current independent source check, or verifies while paused.
            else:
                self.escalate(db, row, now, "diagnostic_unavailable")
            return valid

    def defer_verification(self, job):
        """Wait for new independent evidence without extending either deadline."""
        with self.transaction() as db:
            if db is None:
                return False
            now = self.now(db)
            row = db.execute("SELECT * FROM jobs WHERE id=?", (job["id"],)).fetchone()
            incident = self.incident(db, job["incident"])
            if (not row or row["kind"] != "verify" or row["state"] != "leased"
                    or row["token"] != job["token"] or incident["state"] not in ({"open", "escalated"} if self.repairs_paused else {"open"})
                    or now >= (row["expires"] if self.repairs_paused else min(row["expires"], incident["deadline"]))):
                return False
            db.execute("UPDATE jobs SET state='queued',token=NULL,available=? WHERE id=?", (now + 5, row["id"]))
            self.audit(db, row["incident"], now, "verification_pending", {"job": row["id"]})
            return True

    def claim_notification(self):
        if not self.owner_eligible(self.clock()):
            return None
        if self.policy.data.get("controlled_pilot") and self.clock() >= self.policy["maintenance_expires_at"]:
            return None
        self.sweep()
        with self.transaction() as db:
            if db is None:
                return None
            now = self.now(db)
            row = db.execute("SELECT * FROM notifications WHERE state='queued' AND next_try<=? "
                             "ORDER BY next_try,id LIMIT 1", (now,)).fetchone()
            if not row:
                return None
            token = str(uuid.uuid4())
            until = now + self.policy["notification_seconds"]
            db.execute("UPDATE notifications SET state='leased',attempts=attempts+1,token=?,lease_until=? WHERE id=?", (token, until, row["id"]))
            result = dict(row)
            result.update(token=token, lease_until=until, attempts=row["attempts"] + 1)
            result["deadline"] = self.incident(db, row["incident"])["deadline"]
            from .repair_receipt import pilot_outcome
            result["pilot_outcome"] = pilot_outcome(db, self.incident(db, row["incident"]))
            return result

    def delivery_failed(self, db, row, now):
        exhausted = row["attempts"] >= self.policy["notification_attempts"]
        db.execute("UPDATE notifications SET state=?,token=NULL,next_try=? WHERE id=?",
                   ("failed" if exhausted else "queued", now + self.policy["retry_seconds"], row["id"]))
        self.audit(db, row["incident"], now, "notification_failed", {"notification": row["id"], "exhausted": exhausted})
        if exhausted and not row["event"].startswith("delivery_failed:"):
            self.notify(db, row["incident"], now, "delivery_failed:" + row["id"], True)

    def current_notification(self, notice):
        if not self.owner_eligible(self.clock()):
            return False
        if self.policy.data.get("controlled_pilot") and self.clock() >= self.policy["maintenance_expires_at"]:
            return False
        with self.transaction() as db:
            if db is None:
                return False
            now = self.now(db)
            row = db.execute("SELECT * FROM notifications WHERE id=?", (notice["id"],)).fetchone()
            return bool(row and row["state"] == "leased" and row["token"] == notice["token"]
                        and now < row["lease_until"])

    def delivered(self, notice, accepted):
        with self.transaction() as db:
            if db is None:
                return False
            now = self.now(db)
            row = db.execute("SELECT * FROM notifications WHERE id=?", (notice["id"],)).fetchone()
            if not row or row["state"] != "leased" or row["token"] != notice.get("token") or now >= row["lease_until"]:
                return False
            if accepted is True:
                db.execute("UPDATE notifications SET state='accepted',accepted=? WHERE id=?", (now, row["id"]))
                self.audit(db, row["incident"], now, "notification_accepted", {"notification": row["id"]})
            else:
                self.delivery_failed(db, row, now)
            return True

    def status(self):
        if not self.database.exists():
            return {"enabled": self.enabled, "mode": self.policy["mode"], "repairs_paused": self.repairs_paused,
                    "incidents": [], "jobs": [], "notifications": [], "diagnostics": [], "repair_receipts": [], "pilot_outcomes": []}
        db = sqlite3.connect(self.database.as_uri() + "?mode=ro", uri=True)
        db.row_factory = sqlite3.Row
        try:
            diagnostics = ([dict(row) for row in db.execute("SELECT * FROM diagnostics")]
                           if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='diagnostics'").fetchone() else [])
            receipts = ([dict(row) for row in db.execute("SELECT * FROM repair_receipts")]
                        if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='repair_receipts'").fetchone() else [])
            from .repair_receipt import pilot_outcome
            outcomes = [v for row in db.execute("SELECT * FROM incidents") if (v := pilot_outcome(db, row)) is not None]
            return {"enabled": self.enabled, "mode": self.policy["mode"], "repairs_paused": self.repairs_paused,
                    "diagnostics": diagnostics, "repair_receipts": receipts, "pilot_outcomes": outcomes,
                    **{name: [dict(row) for row in db.execute("SELECT * FROM " + name)]
                       for name in ("incidents", "jobs", "notifications")}}
        finally:
            db.close()
