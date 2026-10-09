"""Explicit pilot adapters. Importing this module never contacts a live system.

No conversational gateway is used as an unrestricted shell. The Sentry worker
accepts a fixed action vocabulary over the existing authenticated SSH transport.
"""
import datetime as dt
import contextlib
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


def ts_order(basis, observed, received, now):
    return basis < parsed(observed).timestamp() <= parsed(received).timestamp() <= now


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
                if p.data.get('owner_maintenance') is not True:
                    return []
                try:
                    from .owner_maintenance import require_config
                    require_config(p.data, time.time(), conn=db)
                except (OSError, ValueError, KeyError, TypeError, sqlite3.Error):
                    return []
            elif p.data.get('owner_maintenance'):
                return []  # An owner SETUP exception never follows a deployment.
            policy = json.loads(Path(p["evidence_policy"]).read_text())
            if policy.get("measurement_version") == 3:
                return self.normal_events(db, policy)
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

    def normal_events(self, db, policy):
        from .normal_evidence import assess, ts
        now = time.time()
        p = self.policy
        state = db.execute("SELECT changed_at FROM operational_state WHERE scope='blue_moon:sentry-ser5'").fetchone()
        cycle = db.execute("SELECT cycle_id FROM blue_setup_cycles WHERE system_name='sentry-ser5' ORDER BY id DESC LIMIT 1").fetchone()
        if (not state or state[0] != p["deployment_state_changed_at"] or not cycle or cycle[0] != policy["cycle_id"]
                or policy["deployment_id"] != p["deployment"]):
            return [self.event("binding:" + p["deployment"], "recorder", "evidence_binding_changed", now)]
        if policy.get('maintenance_window'):
            from .maintenance import check
            try: check(policy, conn=db, deployed=True)
            except (OSError, ValueError, KeyError, TypeError):
                return [self.event('maintenance:' + p['deployment'], 'recorder', 'evidence_binding_changed', now)]
        rows = db.execute("SELECT payload_json FROM blue_field_reports WHERE system_id='sentry-ser5' ORDER BY id DESC LIMIT 2").fetchall()
        if not rows:
            return [self.event("missing:" + p["deployment"], "recorder", "evidence_missing", now)]
        try:
            payload = json.loads(rows[0][0])
            current = assess(payload, policy, now)
            observed = ts(payload["observed_at"])
            if not 0 <= now-observed <= policy["report_fresh_seconds"]:
                raise ValueError("stale")
            events = []
            if any(s == "unknown" for s in current.values()):
                events.append(self.event("invalid:" + str(observed), "recorder", "evidence_invalid", now))
            if len(rows) == 2:
                prior = json.loads(rows[1][0])
                before = assess(prior, policy, now)
                for c in payload["cameras"]:
                    i = c["id"]
                    old = next(v for v in prior["cameras"] if v["id"] == i)
                    # Two complete, non-overlapping 30s windows, bounded gap.
                    if (current[i] == before[i] == "stopped"
                            and ts(c["growth_started_at"]) >= ts(old["growth_observed_at"])
                            and ts(c["growth_started_at"])-ts(old["growth_observed_at"]) <= 120
                            and all(ts(v["growth_observed_at"])-ts(v["growth_started_at"]) >= 30 for v in [c, old])):
                        fault = "manual_recording_stopped" if i == 1 and all(current[n] == before[n] == "recording" for n in [2, 3, 4]) else "recording_stopped_unapproved"
                        events.append(self.event("stopped:" + str(observed) + ":" + str(i), "camera" + str(i), fault, ts(old["growth_started_at"])))
            return events
        except (ValueError, TypeError, KeyError, StopIteration):
            return [self.event("unavailable:" + p["deployment"], "recorder", "evidence_invalid", now)]


class IndependentVerifier:
    """Use receiver-stored evidence, never the repair worker's claimed result.

Requires a fresh post-repair report bound to the approved deployment and inventory.
This intentionally rejects today's legacy reports lacking those bindings.
"""
    def __init__(self, policy, clock=time.time):
        self.policy, self.clock = policy, clock

    def progress(self, job):
        """Fresh post-action byte growth before takeover; NOT playable recovery."""
        if not self.policy.data.get('controlled_pilot'): return None
        from .normal_evidence import validate, ts
        try:
            expected=json.loads(Path(self.policy['evidence_policy']).read_bytes())
            now=self.clock()
            with contextlib.closing(readonly(self.policy['source_database'])) as db:
                from .maintenance import check
                check(expected, conn=db, now=now, deployed=True)
                row=db.execute("SELECT payload_json,received_at FROM blue_field_current WHERE system_id='sentry-ser5'").fetchone()
                payload=json.loads(row[0]); digest=validate(payload,expected,now)
                c=next(c for c in payload['cameras'] if c['id']==1)
                if (not ts_order(job['basis'],payload['observed_at'],row[1],now)
                        or payload['deployment_id'] != job['deployment'] or c['growth_bytes'] is None
                        or c['growth_bytes'] <= 0 or c['growing'] is not True or c['recording_now'] is not True
                        or ts(c['growth_started_at']) <= job['basis']+2
                        or ts(c['growth_observed_at'])-ts(c['growth_started_at']) < 30): return None
                return dict(kind='camera1_growth',system=job['system'],deployment=job['deployment'],
                            independent=True,basis=job['basis'],observed_at=ts(payload['observed_at']),digest=digest)
        except (OSError,ValueError,KeyError,TypeError,sqlite3.Error): return None

    def verify(self, job, *, diagnostic=False):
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
            if expected.get("measurement_version") == 3:
                from .normal_evidence import assess, continuity, recovered, validate
                try:
                    digest = validate(payload, expected, now)
                    if expected.get('maintenance_window'):
                        from .maintenance import check
                        check(expected, conn=db, now=now, deployed=True)
                    if not diagnostic:
                        if self.policy.data.get('controlled_pilot'):
                            from .normal_evidence import ts
                            if any(ts(c['growth_observed_at'])-ts(c['growth_started_at']) < 30 for c in payload['cameras']):
                                return None
                        history = [json.loads(r[0]) for r in db.execute("SELECT payload_json FROM blue_field_reports WHERE system_id='sentry-ser5' ORDER BY id DESC LIMIT 128")]
                        if now >= job["deadline"] or not continuity(history, expected, job.get("fault_started_at", job["basis"]), now):
                            return None
                    production = readonly(self.policy["production_state_database"])
                    try:
                        state = production.execute("SELECT state,changed_at FROM operational_state WHERE scope='blue_moon:sentry-ser5'").fetchone()
                        cycle = production.execute("SELECT cycle_id FROM blue_setup_cycles WHERE system_name='sentry-ser5' ORDER BY id DESC LIMIT 1").fetchone()
                    finally:
                        production.close()
                    required_state = 'SETUP' if self.policy.data.get('owner_maintenance') else 'DEPLOYED'
                    if self.policy.data.get('owner_maintenance'):
                        from .owner_maintenance import require_config
                        require_config(self.policy.data, now)
                    if (not state or state[0] != required_state or state[1] != self.policy["deployment_state_changed_at"]
                            or not cycle or cycle[0] != expected["cycle_id"]
                            or payload["system_id"] != job["system"] or payload["deployment_id"] != job["deployment"]
                            or not ts_order(job["basis"], payload["observed_at"], row[1], now)
                            or (any(s == "unknown" for s in assess(payload, expected, now).values()) if diagnostic
                                else not recovered(payload, expected, job["basis"], now))):
                        return None
                    return {"system": job["system"], "deployment": job["deployment"], "independent": True,
                            "healthy": all(s == "recording" for s in assess(payload, expected, now).values()),
                            "observed_at": parsed(payload["observed_at"]).timestamp(), "digest": digest}
                except (OSError, ValueError, KeyError, TypeError, sqlite3.Error):
                    return None
            exception = self.policy.data.get("setup_diagnostic_exception")
            if exception is not None and (not diagnostic or expected.get("phase3_measurements") is not True
                                          or expected.get("measurement_version") != 2):
                return None
            if expected.get("phase3_measurements") is True:
                from .evidence_ingest import validate
                try:
                    validate(payload, expected, now)
                    production = readonly(self.policy["production_state_database"])
                    try:
                        current = production.execute("SELECT state,changed_at FROM operational_state WHERE scope='blue_moon:sentry-ser5'").fetchone()
                        if exception is not None:
                            # A diagnostic exception never authorizes recovery or
                            # writes a production readiness/approval record.
                            if (not diagnostic or self.policy.data.get("pilot_kind") != "diagnostic"
                                    or not exception["issued_at"] <= now
                                    or now + self.policy.data.get("diagnostic_seconds", 60) > exception["expires_at"]):
                                return None
                            cycles = production.execute("SELECT cycle_id FROM blue_setup_cycles WHERE system_name='sentry-ser5' "
                                                        "AND completed_at IS NULL ORDER BY id DESC LIMIT 2").fetchall()
                            if len(cycles) != 1 or cycles[0][0] != exception["cycle_id"]:
                                return None
                        required_state = "SETUP" if exception is not None else "DEPLOYED"
                        if not current or current[0] != required_state or current[1] != self.policy["deployment_state_changed_at"]:
                            return None
                    finally:
                        production.close()
                except (ValueError, TypeError, KeyError):
                    return None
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
                if not diagnostic:
                    # Fresh inspection of an old clip is baseline evidence only.
                    # Existing diagnostics retain their original baseline contract.
                    try:
                        recorded = parsed(camera["recording_started_at"]).timestamp()
                        growth_start = parsed(camera["growth_started_at"]).timestamp()
                        frames = camera["decoded_frames"]
                        if (not job["basis"] < recorded < clip_end or not job["basis"] < growth_start < growth
                                or type(camera["growth_bytes"]) is not int or camera["growth_bytes"] <= 0
                                or not isinstance(frames, list) or len(frames) != 3
                                or any(type(n) is not int or n <= 0 for n in frames)):
                            return None
                    except (ValueError, KeyError, TypeError):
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
        from .pilot_safety import action_allowed
        if not action_allowed(self.policy.data, job, time.time()):
            from .repair_receipt import RepairResult
            return RepairResult('failed', not_dispatched=True)
        p = self.policy
        from .repair_receipt import ACTION, RepairResult, validate as validate_receipt
        structured = job.get("action") == ACTION
        def result(outcome, receipt=None, not_dispatched=False):
            return RepairResult(outcome, receipt, not_dispatched) if structured else outcome
        if p["mode"] != "pilot":
            return result("unknown")
        # Re-read lifecycle and fault immediately before transport. A queued job
        # must not restart a recorder after a case moves to transit or recovers.
        try:
            current = WatchtowerSource(p).events()
            if not any(all(event[key] == job[key] for key in ("system", "deployment", "component", "fault")) for event in current):
                return result("failed", not_dispatched=True)
        except Exception:
            return result("unknown")
        command = ["python3", "-B", p["worker_path"], "--config", p["worker_config"], "--state", p["worker_state"]]
        argv = ["ssh", "-T", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5",
                "-o", "StrictHostKeyChecking=yes", "-o", "ServerAliveInterval=5",
                "-o", "ServerAliveCountMax=1", p["ssh_destination"], shlex.join(command)]
        if p.data.get("repair_transport") == "repairpilot-forced-command":
            argv = ["ssh", "-T", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5", "-o", "StrictHostKeyChecking=yes",
                    "-o", "IdentitiesOnly=yes", "-o", "IdentityAgent=none", "-i",
                    "/opt/ddk-watchtower/bmes-repair-pilot/ssh/id_ed25519_repair", p["ssh_destination"],
                    "bmes-repair-pilot-action-v1"]
        if p.data.get('controlled_pilot'):
            root = p['controller_root']
            if not re.fullmatch(r'/opt/ddk-watchtower/repair-candidates/[0-9a-f]{40}', root):
                raise ValueError('new candidate root required')
            argv[argv.index('-i')+1] = root+'/maintenance/ssh/id_ed25519_repair'
            argv[1:1] = ['-F','/dev/null','-o','UserKnownHostsFile='+root+'/maintenance/ssh/known_hosts','-o','GlobalKnownHostsFile=/dev/null']
        remaining = min(15, job["expires"] - time.time())
        if remaining <= 0:
            return result("unknown")
        try:
            process = subprocess.run(argv, input=canonical(job), text=True,
                                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=remaining)
            if process.returncode or len(process.stdout) > 4096:
                return result("unknown")
            reply = json.loads(process.stdout)
            if reply.get("id") != job["id"] or reply.get("token") != job["token"]:
                return result("unknown")
            if structured:
                validate_receipt(reply, job, p.data.get("worker_allowance_id"))
                return result(reply["outcome"], receipt=reply)
            return result(reply["outcome"] if reply.get("outcome") in {"success", "failed", "unknown"} else "unknown")
        except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.TimeoutExpired):
            return result("unknown")


class OpenClawDiagnostic:
    """Authenticated SSH to a fixed Sentry relay; gateway credentials stay there."""
    def __init__(self, policy):
        self.policy = policy

    def snapshot(self):
        p = self.policy
        if p["mode"] == "disabled":
            return None
        db = readonly(p["source_database"])
        try:
            row = db.execute("SELECT payload_json FROM blue_field_current WHERE system_id=?", (p["system"],)).fetchone()
            if not row:
                return {"ref": "receiver", "digest": hashlib.sha256(b"missing").hexdigest(),
                        "observed_at": 0, "health": "missing", "camera_count": 0}
            payload = json.loads(row[0])
            expected = json.loads(Path(p["evidence_policy"]).read_text())
            health, _ = evaluate(payload, expected)
            bound = (payload.get("system_id") == p["system"] and payload.get("deployment_id") == p["deployment"]
                     and expected.get("inventory_version") and payload.get("inventory_version") == expected["inventory_version"])
            def flags(section, fields):
                return {key: section.get(key) if type(section.get(key)) is bool else None for key in fields}
            cameras = []
            mappings = expected.get("systems", {}).get(p["system"], {}).get("cameras", [])
            normal_states = None
            if expected.get("measurement_version") == 3:
                # The normal collector uses a fixed camera_ids inventory, not
                # the legacy systems/cameras mapping. Carry all four slots into
                # the model's bounded summary without promoting unknown proof.
                from .normal_evidence import assess
                normal_states = assess(payload, expected, time.time())
                mappings = [{"slot": i, "agent_id": i} for i in expected.get("camera_ids", [])]
            for mapping in mappings:
                camera = next((c for c in payload.get("cameras", []) if c.get("id") == mapping.get("agent_id")), {})
                summary = {"slot": mapping["slot"], **flags(camera,
                    ("active", "recording_enabled", "recording_fresh", "growing", "playback_verified"))}
                if normal_states is not None:
                    state = normal_states.get(mapping["slot"], "unknown")
                    summary.update(recording_fresh=True if state == "recording" else False if state == "stopped" else None,
                                   growing=True if state == "recording" else False if state == "stopped" else None,
                                   playback_verified=True if state == "recording" else None)
                cameras.append(summary)
            storage = payload.get("storage", {})
            free = storage.get("free_percent")
            from .diagnostic_contract import finite
            checks = {"agent": flags(payload.get("agent", {}), ("process_alive", "http_ok")),
                      "storage": {**flags(storage, ("mount_verified", "baseline_confirmed")),
                                  "free_percent": free if finite(free) and 0 <= free <= 100 else None},
                      "cameras": cameras}
            return {"ref": "receiver", "digest": hashlib.sha256(canonical(payload).encode()).hexdigest(),
                    "observed_at": parsed(payload["observed_at"]).timestamp(),
                    "health": ("healthy" if health == "healthy" else "unhealthy") if bound else "unknown",
                    "camera_count": len(payload.get("cameras", [])), "checks": checks}
        finally:
            db.close()

    def execute(self, job, accepted):
        from .bounded_process import lines
        from .diagnostic_contract import validate_receipt, validate_result
        p = self.policy
        if p["mode"] != "pilot":
            return None
        if p["ssh_destination"] != "ddropkick@100.122.49.102":
            raise ValueError("only Sentry transport is permitted")
        # This exact scoped sudo command is a proposed future access rule.
        command = ["sudo", "-n", "-u", "bmess-ii", "/usr/bin/python3", "-B",
                   "/home/bmess-ii/bmes-recovery-diagnostic/recovery/diagnostic_worker.py",
                   "--config", "/home/bmess-ii/bmes-recovery-diagnostic/config.json",
                   "--state", "/home/bmess-ii/bmes-recovery-diagnostic/state"]
        argv = ["ssh", "-T", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5",
                "-o", "StrictHostKeyChecking=yes", "-o", "ServerAliveInterval=5",
                "-o", "ServerAliveCountMax=1", p["ssh_destination"], shlex.join(command)]
        receipt_seen, result = False, None
        transport_kind = p.data.get("diagnostic_transport")
        if transport_kind in {"phase3-forced-command", "phase31-forced-command", "repairpilot-forced-command"}:
            from .connection_test import ssh_command
            argv = ssh_command()
            # A separate equally restricted, temporary key; Phase 2 key/state unchanged.
            phase = "repair-pilot" if transport_kind == "repairpilot-forced-command" else "phase31" if transport_kind == "phase31-forced-command" else "phase3"
            argv[argv.index("-i") + 1] = f"/opt/ddk-watchtower/bmes-{phase}/ssh/id_ed25519_diagnostic"
            argv[-1] = f"bmes-{phase}-diagnostic-v1"
            if p.data.get('controlled_pilot'):
                root=p['controller_root']
                if not re.fullmatch(r'/opt/ddk-watchtower/repair-candidates/[0-9a-f]{40}',root):
                    raise ValueError('new candidate root required')
                argv[argv.index('-i')+1]=root+'/maintenance/ssh/id_ed25519_diagnostic'
                argv[1:1]=['-F','/dev/null','-o','UserKnownHostsFile='+root+'/maintenance/ssh/known_hosts','-o','GlobalKnownHostsFile=/dev/null']
            # Recheck the actual evidence gate at the last point before transport.
            current = self.snapshot()
            proof = IndependentVerifier(p).verify({"system": p["system"], "deployment": p["deployment"], "basis": time.time() - (180 if phase == "repair-pilot" else 60)}, diagnostic=True)
            if not proof or current["digest"] != job["snapshot"]["digest"] or proof["digest"] != current["digest"]:
                return None
            fd = os.open(Path(p["invocation_state"]) / "invocation.json", os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, "w") as stream:
                stream.write(canonical({"job": job["id"], "run_id": job["run_id"], "started": job["started"],
                                        "deadline": min(job["expires"], job["deadline"]), "outcome": "unknown"}))
                stream.flush()
                os.fsync(stream.fileno())
            directory = os.open(p["invocation_state"], os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)

        def receive(raw):
            nonlocal receipt_seen, result
            item = json.loads(raw)
            if item.get("type") == "accepted":
                if receipt_seen or result is not None:
                    raise ValueError("duplicate receipt")
                validate_receipt(job, item)
                if not accepted(item):
                    raise ValueError("cancelled or expired")
                receipt_seen = True
            elif set(item) == {"type", "result"} and item["type"] == "result":
                if not receipt_seen or result is not None:
                    raise ValueError("invalid result sequence")
                validate_result(job, item["result"])
                result = item["result"]
            else:
                raise ValueError("unexpected record")

        code = lines(argv, canonical(job), min(job["expires"], job["deadline"]) - time.time(), receive)
        return result if code == 0 and receipt_seen else None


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
        if ("chat_id" in route) == ("chat_id_file" in route):
            return False
        chat_id = route["chat_id"] if "chat_id" in route else Path(route["chat_id_file"]).read_text().strip()
        if not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]+", token) or not re.fullmatch(r"-?[0-9]+", str(chat_id)):
            return False
        message = ("Sentry recovery " + notice["event"] + "\nIncident: " + notice["incident"]
                         + "\nDelivery: " + notice["id"]
                         + ("\nHuman ownership requested in the operator console."
                            if notice["event"].startswith(("escalated:", "overdue:", "ack_overdue"))
                            else "\nInformational; no human acknowledgment required."))
        if self.policy.data.get("notification_format") == "repairpilot-v1":
            from .pilot_messages import render
            message = render(notice)
        raw = canonical({"chat_id": chat_id, "text": message}).encode()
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
        if kind == "diagnose":
            job["snapshot"] = adapter.snapshot()
            from .diagnostic_contract import validate_snapshot
            validate_snapshot(job["snapshot"])
            if not engine.diagnostic_snapshot(job, job["snapshot"]) or not engine.current_lease(job):
                return False
            result = adapter.execute(job, lambda receipt: engine.diagnostic_accepted(job, receipt))
            engine.diagnostic_complete(job, result)
        elif kind == "repair":
            from .repair_receipt import RepairResult
            result = adapter.execute(job)
            if isinstance(result, RepairResult):
                engine.complete(job, result.outcome, worker_receipt=result.receipt, not_dispatched=result.not_dispatched)
            else:
                engine.complete(job, result)
        else:
            if engine.policy.data.get('controlled_pilot'):
                progress = adapter.progress(job)
                if progress: engine.record_progress(job, progress)
            evidence = adapter.verify(job)
            if evidence:
                engine.complete(job, "success", evidence)
            else:
                engine.defer_verification(job)
    except Exception:
        # Never log adapter exceptions: transport URLs and diagnostics can contain secrets.
        if kind == "diagnose":
            engine.diagnostic_complete(job, None)
        elif kind == "verify":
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
