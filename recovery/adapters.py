"""Explicit pilot adapters. Importing this module never contacts a live system.

No conversational gateway is used as an unrestricted shell. The Sentry worker
accepts a fixed action vocabulary over the existing authenticated SSH transport.
"""
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import sqlite3
import subprocess
import time
import urllib.request

from bridge.vendor.blue_field_evidence import evaluate, parsed
from .core import canonical


def readonly(path):
    db = sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True, timeout=2)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA query_only=ON")
    return db


class WatchtowerSource:
    """Read only Sentry field-guard state. No cursors/acks in the source database.

Missing/stale evidence is routed to humans; it is not recorder-failure proof.
Full per-camera faults come from an independently approved field-report policy.
"""
    def __init__(self, policy):
        self.policy = policy

    def events(self):
        p = self.policy
        if p["mode"] == "disabled":
            return []
        db = readonly(p["source_database"])
        try:
            state = db.execute("SELECT state FROM operational_state WHERE scope='blue_moon:sentry-ser5'").fetchone()
            if not state or state[0] != "DEPLOYED":
                return []
            guard = db.execute("SELECT * FROM blue_field_guard_current WHERE system_id='sentry-ser5'").fetchone()
            if not guard:
                return []  # Source absence surfaced by independent verifier/health audit.
            event = db.execute("SELECT id,occurred_at FROM blue_field_guard_events WHERE system_id='sentry-ser5' "
                               "ORDER BY id DESC LIMIT 1").fetchone()
            report = db.execute("SELECT payload_json,observed_at FROM blue_field_current WHERE system_id='sentry-ser5'").fetchone()
            if not report:
                if not event:
                    return []
                return [self.event(str(event[0]), "recorder", "evidence_missing", parsed(event[1]).timestamp())]
            payload = json.loads(report[0])
            policy = json.loads(Path(p["evidence_policy"]).read_text())
            health, issues = evaluate(payload, policy)
            if health == "healthy":
                return []  # A clean source report cannot resolve a recovery job.
            detected = parsed(report[1]).timestamp()
            result = []
            # Only fresh, deployment-bound, inventory-bound measurements can be
            # classified as a repairable fault. Legacy/stale/absent reports cannot.
            bound = (payload.get("deployment_id") == p["deployment"]
                     and policy.get("inventory_version")
                     and payload.get("inventory_version") == policy["inventory_version"]
                     and 0 <= time.time() - detected <= policy.get("report_fresh_seconds", 180))
            if bound:
                expected = policy.get("systems", {}).get(p["system"], {}).get("cameras", [])
                for mapping in expected:
                    camera = next((c for c in payload.get("cameras", []) if c.get("id") == mapping.get("agent_id")), None)
                    if camera and camera.get("active") is True and (camera.get("recording_enabled") is False
                            or (camera.get("growing") is False and camera.get("recording_fresh") is False)):
                        component = "camera" + str(mapping["slot"])
                        source = hashlib.sha256((report[1] + component + "recording_failed").encode()).hexdigest()
                        result.append(self.event(source, component, "recording_failed", detected))
            for issue in issues:
                # Stable identifiers; no raw strings, pictures or customer data saved.
                match = re.match(r"Camera (\d+) ", issue)
                component = "camera" + match[1] if match else "recorder"
                # Do not turn stale/missing proof into a confirmed recording failure.
                fault = "evidence_invalid"
                code = hashlib.sha256(issue.encode()).hexdigest()[:16]
                result.append(self.event(hashlib.sha256((report[1] + code).encode()).hexdigest(),
                                         component, fault + ":" + code, detected))
            return result
        finally:
            db.close()

    def event(self, source, component, fault, detected):
        return {"source": "watchtower:" + source, "tenant": self.policy["tenant"],
                "system": self.policy["system"], "deployment": self.policy["deployment"],
                "component": component, "fault": fault, "detected_at": detected}


class IndependentVerifier:
    """Use receiver-stored evidence, never the repair worker's claimed result.

Requires a fresh post-repair report bound to the approved deployment and inventory.
This intentionally rejects today's legacy reports lacking those bindings.
"""
    def __init__(self, policy, clock=time.time):
        self.policy, self.clock = policy, clock

    def verify(self, job):
        if self.policy["mode"] == "disabled":
            return None
        db = readonly(self.policy["source_database"])
        try:
            row = db.execute("SELECT payload_json,received_at FROM blue_field_current WHERE system_id=?", (job["system"],)).fetchone()
            if not row:
                return None
            payload = json.loads(row[0])
            expected = json.loads(Path(self.policy["evidence_policy"]).read_text())
            now = self.clock()
            observed = parsed(payload.get("observed_at")).timestamp()
            received = parsed(row[1]).timestamp()
            if (payload.get("system_id") != job["system"]
                    or payload.get("deployment_id") != job["deployment"]
                    or not expected.get("inventory_version")
                    or payload.get("inventory_version") != expected["inventory_version"]
                    or not job["basis"] < observed <= received <= now
                    or now - observed > self.policy["verification_seconds"]):
                return None
            state, _ = evaluate(payload, expected, dt.datetime.fromtimestamp(now, dt.timezone.utc))
            if state != "healthy":
                return None
            # A newly decoded old recording does not prove current useful work.
            bound = expected.get("max_completed_clip_age_seconds")
            if type(bound) not in (int, float) or not 1 <= bound <= 3600:
                return None
            for camera in payload.get("cameras", []):
                clip_end = parsed(camera.get("completed_clip_at")).timestamp()
                growth = parsed(camera.get("growth_observed_at")).timestamp()
                playback = parsed(camera.get("playback_checked_at")).timestamp()
                if not (job["basis"] < growth <= observed and job["basis"] < playback <= observed
                        and 0 <= now - clip_end <= bound):
                    return None
            return {"system": job["system"], "deployment": job["deployment"], "independent": True,
                    "healthy": True, "observed_at": observed,
                    "digest": hashlib.sha256(canonical(payload).encode()).hexdigest()}
        finally:
            db.close()


class SSHWorker:
    def __init__(self, policy):
        self.policy = policy
        if policy["ssh_destination"] != "ddropkick@100.122.49.102":
            raise ValueError("only the inspected Sentry SSH target is permitted")
        for key in ("worker_path", "worker_config", "worker_state"):
            value = policy[key]
            if not isinstance(value, str) or not value.startswith("/home/ddropkick/") or not re.fullmatch(r"/[A-Za-z0-9_./-]+", value) or "/../" in value:
                raise ValueError("worker paths must be explicit Sentry user-local paths")

    def execute(self, job):
        p = self.policy
        if p["mode"] != "pilot":
            return "unknown"
        # Re-read lifecycle and fault immediately before transport. A queued job
        # must not restart a recorder after a case moves to transit or recovers.
        try:
            current = WatchtowerSource(p).events()
            if not any(all(event[key] == job[key] for key in ("system", "deployment", "component", "fault")) for event in current):
                return "failed"  # No repair performed; independent verification follows.
        except Exception:
            return "unknown"
        command = ["python3", "-B", p["worker_path"], "--config", p["worker_config"], "--state", p["worker_state"]]
        argv = ["ssh", "-T", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5",
                "-o", "StrictHostKeyChecking=yes", "-o", "ServerAliveInterval=5",
                "-o", "ServerAliveCountMax=1", p["ssh_destination"], shlex.join(command)]
        remaining = min(15, job["expires"] - time.time())
        if remaining <= 0:
            return "unknown"
        try:
            result = subprocess.run(argv, input=canonical(job), text=True,
                                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=remaining)
            if result.returncode or len(result.stdout) > 4096:
                return "unknown"
            reply = json.loads(result.stdout)
            if reply.get("id") != job["id"] or reply.get("token") != job["token"]:
                return "unknown"
            return reply["outcome"] if reply.get("outcome") in {"success", "failed", "unknown"} else "unknown"
        except (OSError, ValueError, subprocess.TimeoutExpired):
            return "unknown"


class TelegramNotifier:
    """Acceptance is recorded separately from acknowledgment; errors omit payloads.

Runtime route file stays host-local. Each alias maps to token_file and chat_id.
No recipient, key or production route is included in this release.
"""
    def __init__(self, policy):
        self.policy = policy

    def send(self, notice):
        if self.policy["mode"] != "pilot":
            return False
        routes = json.loads(Path(self.policy["notification_routes_file"]).read_text())
        route = routes[notice["route"]]
        token = Path(route["token_file"]).read_text().strip()
        if not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]+", token) or not re.fullmatch(r"-?[0-9]+", str(route["chat_id"])):
            return False
        raw = canonical({"chat_id": route["chat_id"], "text":
                         "Sentry recovery " + notice["event"] + "\nIncident: " + notice["incident"]
                         + "\nDelivery: " + notice["id"] + "\nAcknowledge in the operator console; delivery is not acknowledgment."}).encode()
        request = urllib.request.Request("https://api.telegram.org/bot" + token + "/sendMessage",
                                         data=raw, headers={"Content-Type": "application/json"}, method="POST")
        # Explicitly refuse redirects so a credential-bearing URL cannot be forwarded.
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *args, **kwargs):
                return None
        try:
            with urllib.request.build_opener(NoRedirect).open(request, timeout=5) as response:
                data = json.loads(response.read(4096))
                return data.get("ok") is True and isinstance(data.get("result", {}).get("message_id"), int)
        except (OSError, ValueError):
            return False


def run_job(engine, kind, adapter):
    job = engine.claim(kind)
    if not job or not engine.current_lease(job):
        return False
    try:
        if kind == "repair":
            engine.complete(job, adapter.execute(job))
        else:
            evidence = adapter.verify(job)
            if evidence:
                engine.complete(job, "success", evidence)
            else:
                engine.defer_verification(job)
    except Exception:
        # Never log adapter exceptions: transport URLs and diagnostics can contain secrets.
        if kind == "verify":
            engine.defer_verification(job)
        else:
            engine.complete(job, "unknown")
    return True


def run_notification(engine, notifier):
    notice = engine.claim_notification()
    if not notice or not engine.current_notification(notice):
        return False
    try:
        accepted = notifier.send(notice)
    except Exception:
        accepted = False
    engine.delivered(notice, accepted)
    return True
