import copy
import datetime as dt
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
import uuid

from recovery.adapters import IndependentVerifier, OpenClawDiagnostic, SSHWorker, TelegramNotifier, WatchtowerSource, run_job
from recovery.core import Engine, Policy
from recovery.worker import execute
from test_core import ROOT, DEFAULTS, make_event, policy


def stamp(value):
    return dt.datetime.fromtimestamp(value, dt.timezone.utc).isoformat()


def pilot(**changes):
    return policy(mode="pilot", policy_status="APPROVED", diagnostics_enabled=True, pilot_approval={key: True for key in
                  ("policy", "maintenance_window", "worker", "recording_inventory",
                   "notification_recipients", "notification_delivery", "adapter_contract", "diagnostic_contract")}, **changes)


class AdapterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.dbfile = self.root / "source.sqlite3"
        self.evidence_file = self.root / "evidence.json"
        self.evidence_policy = {"inventory_version": "synthetic-v1", "report_fresh_seconds": 180,
                                "max_completed_clip_age_seconds": 900,
                                "systems": {"sentry-ser5": {"cameras": [{"slot": i, "agent_id": i} for i in range(1, 5)]}}}
        self.evidence_file.write_text(json.dumps(self.evidence_policy))
        self.p = policy(source_database=str(self.dbfile), evidence_policy=str(self.evidence_file))
        with sqlite3.connect(self.dbfile) as db:
            db.executescript("""
            CREATE TABLE operational_state(scope TEXT,state TEXT);
            INSERT INTO operational_state VALUES ('blue_moon:sentry-ser5','DEPLOYED');
            CREATE TABLE blue_field_current(system_id TEXT,payload_json TEXT,observed_at TEXT,received_at TEXT);
            CREATE TABLE blue_field_guard_current(system_id TEXT,field_state TEXT);
            INSERT INTO blue_field_guard_current VALUES ('sentry-ser5','no_report');
            CREATE TABLE blue_field_guard_events(id INTEGER,system_id TEXT,occurred_at TEXT);
            """)
            db.execute("INSERT INTO blue_field_guard_events VALUES (1,'sentry-ser5',?)", (stamp(1000),))
        self.payload = {"system_id": "sentry-ser5", "deployment_id": "synthetic-pilot", "inventory_version": "synthetic-v1",
                        "observed_at": stamp(1005), "agent": {"process_alive": True, "http_ok": True},
                        "storage": {"free_percent": 40, "mount_verified": True, "baseline_confirmed": True},
                        "cameras": [{"id": i, "active": True, "recording_enabled": True, "recording_fresh": True,
                                     "growing": True, "playback_verified": True, "playback_checked_at": stamp(1004),
                                     "growth_observed_at": stamp(1004), "completed_clip_at": stamp(1003)} for i in range(1, 5)]}
        self.job = {"id": str(uuid.uuid4()), "incident": str(uuid.uuid4()), "token": str(uuid.uuid4()),
                    "kind": "repair", "action": "restart_recorder", "system": "sentry-ser5", "deployment": "synthetic-pilot",
                    "basis": 1002, "expires": 1020, "deadline": 1100, "started": 1000, "policy": self.p.digest,
                    "fault": "recording_failed"}
        for camera in self.payload["cameras"]:
            camera.update(recording_started_at=stamp(1002.5), growth_started_at=stamp(1002.5),
                          growth_bytes=100, decoded_frames=[20,20,20])

    def write_report(self, payload=None):
        payload = payload or self.payload
        with sqlite3.connect(self.dbfile) as db:
            db.execute("DELETE FROM blue_field_current")
            db.execute("INSERT INTO blue_field_current VALUES (?,?,?,?)", ("sentry-ser5", json.dumps(payload), payload["observed_at"], stamp(1006)))

    def verify(self):
        return IndependentVerifier(self.p, lambda: 1007).verify(self.job)

    def test_source_adapter_does_not_write_consume_or_ack(self):
        before = hashlib.sha256(self.dbfile.read_bytes()).hexdigest()
        events = WatchtowerSource(self.p).events()
        self.assertEqual(events[0]["fault"], "evidence_missing")
        self.assertEqual(events[0]["system"], "sentry-ser5")
        self.assertEqual(before, hashlib.sha256(self.dbfile.read_bytes()).hexdigest())
        self.assertEqual(events, WatchtowerSource(self.p).events())

    def test_disabled_adapters_do_not_read_live_inputs(self):
        disabled = Policy(copy.deepcopy(DEFAULTS))
        with patch("recovery.adapters.readonly", side_effect=AssertionError("must not read")):
            self.assertEqual(WatchtowerSource(disabled).events(), [])
            self.assertIsNone(IndependentVerifier(disabled).verify({}))
            self.assertIsNone(OpenClawDiagnostic(disabled).snapshot())
            self.assertIsNone(OpenClawDiagnostic(disabled).execute({}, Mock()))
            self.assertFalse(TelegramNotifier(disabled).send({}))

    def test_fresh_bound_measured_fault_is_repairable_but_stale_is_not(self):
        self.payload["cameras"][0]["recording_enabled"] = False
        self.write_report()
        with patch("recovery.adapters.time.time", return_value=1007):
            events = WatchtowerSource(self.p).events()
        self.assertTrue(any(e["fault"] == "recording_failed" and e["component"] == "camera1" for e in events))
        with patch("recovery.adapters.time.time", return_value=1400):
            events = WatchtowerSource(self.p).events()
        self.assertFalse(any(e["fault"] == "recording_failed" for e in events))

    def test_expected_transit_suppresses_new_incidents(self):
        with sqlite3.connect(self.dbfile) as db:
            db.execute("UPDATE operational_state SET state='TRANSIT'")
        self.assertEqual(WatchtowerSource(self.p).events(), [])

    def test_missing_report_cannot_verify(self):
        self.assertIsNone(self.verify())

    def test_strict_fresh_deployment_bound_report_passes(self):
        self.write_report()
        result = self.verify()
        self.assertTrue(result["healthy"])
        self.assertTrue(result["independent"])

    def test_diagnostic_snapshot_is_typed_and_omits_raw_customer_fields(self):
        from recovery.diagnostic_contract import validate_snapshot
        self.payload["private"] = "SYNTHETIC_PRIVATE_FIELD"
        self.payload["cameras"][0]["name"] = "SYNTHETIC_PRIVATE_FIELD"
        self.write_report()
        with patch("recovery.adapters.time.time", return_value=1007):
            snapshot = OpenClawDiagnostic(self.p).snapshot()
        validate_snapshot(snapshot)
        self.assertNotIn("SYNTHETIC_PRIVATE_FIELD", json.dumps(snapshot))
        self.assertEqual(len(snapshot["checks"]["cameras"]), 4)
        self.assertTrue(snapshot["checks"]["cameras"][0]["growing"])

    def test_wrong_deployment_inventory_and_system_rejected(self):
        for key in ("deployment_id", "inventory_version", "system_id"):
            with self.subTest(key=key):
                self.write_report({**self.payload, key: "other"})
                self.assertIsNone(self.verify())

    def test_recent_playback_of_old_clip_is_rejected(self):
        self.payload["cameras"][0]["completed_clip_at"] = stamp(1)
        self.write_report()
        self.assertIsNone(self.verify())

    def test_growth_and_playback_must_be_post_repair(self):
        for key in ("growth_observed_at", "playback_checked_at"):
            with self.subTest(key=key):
                payload = copy.deepcopy(self.payload)
                payload["cameras"][0][key] = stamp(1000)
                self.write_report(payload)
                self.assertIsNone(self.verify())

    def test_false_truthy_missing_duplicate_and_unapproved_disk_rejected(self):
        payloads = []
        for key in ("growing", "active", "playback_verified", "recording_enabled"):
            payload = copy.deepcopy(self.payload)
            payload["cameras"][0][key] = "true"
            payloads.append(payload)
        payload = copy.deepcopy(self.payload)
        payload["cameras"].pop()
        payloads.append(payload)
        payload = copy.deepcopy(self.payload)
        payload["cameras"][1]["id"] = 1
        payloads.append(payload)
        payload = copy.deepcopy(self.payload)
        payload["storage"]["baseline_confirmed"] = False
        payloads.append(payload)
        for payload in payloads:
            self.write_report(payload)
            self.assertIsNone(self.verify())

    def test_verifier_failure_requeues_without_trusting_agent_or_changing_expiry(self):
        now = [1000]
        e = Engine(self.root / "state", self.p, lambda: now[0])
        e.ingest(make_event())
        job = e.claim("repair")
        now[0] += 1
        e.complete(job, "success")
        verifier = Mock()
        verifier.verify.side_effect = OSError("unavailable")
        run_job(e, "verify", verifier)
        check = next(j for j in e.status()["jobs"] if j["kind"] == "verify")
        self.assertEqual(check["state"], "queued")
        self.assertEqual(check["expires"], 1016)
        self.assertEqual(e.status()["incidents"][0]["state"], "open")

    def test_ssh_only_inspected_sentry_and_explicit_paths(self):
        for destination in [None, "root@100.122.49.102", "ddropkick@other"]:
            with self.assertRaises(ValueError):
                SSHWorker(policy(ssh_destination=destination))
        p = policy(ssh_destination="ddropkick@100.122.49.102", worker_path="/home/ddropkick/a;echo",
                   worker_config="/home/ddropkick/config.json", worker_state="/home/ddropkick/state")
        with self.assertRaises(ValueError):
            SSHWorker(p)

    def test_dispatch_rechecks_current_fault_and_lifecycle_before_ssh(self):
        p = pilot(source_database=str(self.dbfile), evidence_policy=str(self.evidence_file),
                  ssh_destination="ddropkick@100.122.49.102", worker_path="/home/ddropkick/recovery/worker.py",
                  worker_config="/home/ddropkick/recovery/config.json", worker_state="/home/ddropkick/recovery/state")
        with patch("recovery.adapters.subprocess.run") as runner:
            self.assertEqual(SSHWorker(p).execute({**self.job, "component": "camera1"}), "failed")
            runner.assert_not_called()

    def test_transport_has_bounded_timeout_and_accepts_only_matching_receipt(self):
        p = pilot(ssh_destination="ddropkick@100.122.49.102", worker_path="/home/ddropkick/recovery/worker.py",
                  worker_config="/home/ddropkick/recovery/config.json", worker_state="/home/ddropkick/recovery/state")
        job = {**self.job, "component": "camera1"}
        event = make_event()
        reply = dict(id=job["id"], token=job["token"], outcome="success")
        with patch("recovery.adapters.WatchtowerSource.events", return_value=[event]), \
                patch("recovery.adapters.time.time", return_value=1001), \
                patch("recovery.adapters.subprocess.run", return_value=Mock(returncode=0, stdout=json.dumps(reply))) as runner:
            self.assertEqual(SSHWorker(p).execute(job), "success")
            self.assertLessEqual(runner.call_args.kwargs["timeout"], 15)
            self.assertIn("StrictHostKeyChecking=yes", runner.call_args.args[0])
            runner.return_value.stdout = json.dumps({**reply, "id": str(uuid.uuid4())})
            self.assertEqual(SSHWorker(p).execute(job), "unknown")

    def test_notification_adapter_acceptance_and_failure_use_mock_http_only(self):
        token_file = self.root / "synthetic-token"
        token_file.write_text("1:SYNTHETIC_NOT_A_CREDENTIAL")
        routes = self.root / "routes.json"
        routes.write_text(json.dumps({"primary": {"token_file": str(token_file), "chat_id": "1"}}))
        p = pilot(notification_routes_file=str(routes))
        notice = dict(route="primary", event="opened", incident="synthetic", id="delivery-1")
        response = Mock()
        response.read.return_value = b'{"ok":true,"result":{"message_id":1}}'
        opener = Mock()
        opener.open.return_value.__enter__ = Mock(return_value=response)
        opener.open.return_value.__exit__ = Mock(return_value=False)
        with patch("recovery.adapters.urllib.request.build_opener", return_value=opener):
            self.assertTrue(TelegramNotifier(p).send(notice))
            self.assertEqual(opener.open.call_args.kwargs["timeout"], 5)
            opener.open.side_effect = OSError("mock unavailable")
            self.assertFalse(TelegramNotifier(p).send(notice))

    def test_pilot_cannot_use_proposed_or_missing_approval(self):
        with self.assertRaises(ValueError):
            policy(mode="pilot")
        with self.assertRaises(ValueError):
            policy(allowed_actions=["run_shell"])

    def test_disabled_cli_roles_leave_state_absent(self):
        state = self.root / "never-created"
        for role in ("validate", "source", "dispatch", "diagnose", "pilot-diagnose", "verify", "notify", "sweep", "ack", "cancel", "ingest", "health"):
            result = subprocess.run([sys.executable, "-m", "recovery.cli", "--state", str(state), role],
                                    cwd=ROOT, capture_output=True, text=True, timeout=5)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertFalse(state.exists(), role)


class WorkerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "worker"
        self.config = dict(mode="pilot", approval=True, system="sentry-ser5", deployment="synthetic-pilot",
                           allowed_actions=["restart_recorder"], repairable_faults=["recording_failed"],
                           controller_policy="a" * 64, cooldown_seconds=3600)
        self.job = dict(id=str(uuid.uuid4()), token=str(uuid.uuid4()), incident=str(uuid.uuid4()),
                        kind="repair", action="restart_recorder", system="sentry-ser5", deployment="synthetic-pilot",
                        policy="a" * 64, fault="recording_failed", expires=1020, deadline=1100, started=1000)
        self.runner = Mock(return_value=Mock(returncode=0))

    def run_worker(self, job=None, config=None):
        return execute(job or self.job, config or self.config, self.root, runner=self.runner, clock=lambda: 1001)

    def test_disabled_worker_no_files_or_processes(self):
        self.assertEqual(self.run_worker(config={"mode": "disabled"})["outcome"], "disabled")
        self.assertFalse(self.root.exists())
        self.runner.assert_not_called()

    def test_fixed_allowlisted_action_once_on_duplicate_delivery(self):
        first = self.run_worker()
        second = self.run_worker()
        self.assertEqual(first, second)
        self.assertEqual(first["outcome"], "success")
        self.assertEqual(self.runner.call_count, 1)
        self.assertEqual(self.runner.call_args.args[0], ["sudo", "-n", "/usr/bin/systemctl", "restart", "agentdvr.service"])

    def test_changed_job_with_same_id_never_executes(self):
        self.run_worker()
        self.assertEqual(self.run_worker(job={**self.job, "token": str(uuid.uuid4())})["outcome"], "unknown")
        self.assertEqual(self.runner.call_count, 1)

    def test_hung_systemctl_unknown_survives_worker_restart_and_no_retry(self):
        self.runner.side_effect = subprocess.TimeoutExpired("mock", 10)
        self.assertEqual(self.run_worker()["outcome"], "unknown")
        self.runner.side_effect = None
        self.assertEqual(self.run_worker()["outcome"], "unknown")
        self.assertEqual(self.runner.call_count, 1)

    def test_worker_process_death_after_reservation_does_not_repeat_action(self):
        code = "from recovery.worker import execute; import os,json,sys; execute(json.loads(sys.argv[1]),json.loads(sys.argv[2]),sys.argv[3],runner=lambda *a,**k:os._exit(7),clock=lambda:1001)"
        result = subprocess.run([sys.executable, "-c", code, json.dumps(self.job), json.dumps(self.config), str(self.root)],
                                cwd=ROOT, capture_output=True, timeout=5)
        self.assertEqual(result.returncode, 7)
        self.assertEqual(self.run_worker()["outcome"], "unknown")
        self.runner.assert_not_called()

    def test_denied_action_scope_policy_time_and_approval_never_spawn(self):
        for changes in [{"system": "argus-ser5"}, {"action": "shell"}, {"expires": 1000},
                        {"started": 2000}, {"policy": "unapproved"}, {"fault": "evidence_missing"},
                        {"deployment": "old"}, {"expires": float("nan")}]:
            self.assertEqual(self.run_worker(job={**self.job, **changes})["outcome"], "unknown")
        self.assertEqual(self.run_worker(config={**self.config, "approval": False})["outcome"], "unknown")
        self.runner.assert_not_called()

    def test_worker_cooldown_survives_new_incident_and_job_id(self):
        self.run_worker()
        other = {**self.job, "id": str(uuid.uuid4()), "incident": str(uuid.uuid4()), "token": str(uuid.uuid4())}
        self.assertEqual(self.run_worker(job=other)["outcome"], "unknown")
        self.assertEqual(self.runner.call_count, 1)

    def test_worker_kill_switch_prevents_execution(self):
        self.root.mkdir()
        (self.root / "DISABLED").touch()
        self.assertEqual(self.run_worker()["outcome"], "disabled")
        self.runner.assert_not_called()
        self.assertFalse((self.root / "worker.sqlite3").exists())


if __name__ == "__main__":
    unittest.main()
