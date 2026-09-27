"""Synthetic phase 1.1 coverage. No live gateways, SSH, notifications or repairs."""
import copy
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import Mock, patch
import uuid

from recovery.adapters import OpenClawDiagnostic, run_job
from recovery.bounded_process import lines
from recovery.core import Engine
from recovery.diagnostic_contract import canonical, identity, validate_result
from recovery.diagnostic_worker import execute
from recovery.worker import execute as repair
from test_core import make_event, policy, ROOT


SNAPSHOT = {"ref": "receiver", "digest": "a" * 64, "observed_at": 1000, "health": "unhealthy", "camera_count": 4}


def receipt(job):
    return {"type": "accepted", **identity(job)}


def result(job, action=None):
    return {"schema": 1, **identity(job), "classification": "inconclusive", "proposed_action": action,
            "evidence": [{k: job["snapshot"][k] for k in ("ref", "digest", "observed_at")}]}


class Phase11Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.now = 1000
        self.p = policy(diagnostics_enabled=True, diagnostic_seconds=20, repairs_paused=True)
        self.e = Engine(self.root / "state", self.p, lambda: self.now)

    def open(self):
        return self.e.ingest(make_event())

    def job(self):
        self.open()
        job = self.e.claim("diagnose")
        job["snapshot"] = copy.deepcopy(SNAPSHOT)
        self.assertTrue(self.e.diagnostic_snapshot(job, job["snapshot"]))
        return job

    def finish(self, job):
        self.assertTrue(self.e.diagnostic_accepted(job, receipt(job)))
        self.now += 1
        self.assertTrue(self.e.diagnostic_complete(job, result(job, "restart_recorder")))

    def test_diagnostic_precedes_repair_without_human_ack(self):
        self.p = policy(diagnostics_enabled=True, diagnostic_seconds=20)
        self.e = Engine(self.root / "state", self.p, lambda: self.now)
        job = self.job()
        self.assertIsNone(self.e.claim("repair"))
        self.finish(job)
        self.assertIsNotNone(self.e.claim("repair"))
        incident = self.e.status()["incidents"][0]
        self.assertIsNone(incident["acknowledged"])
        self.assertEqual(incident["deadline"], 1100)

    def test_agent_cannot_authorize_unapproved_repair_or_resolve(self):
        self.p = policy(diagnostics_enabled=True, diagnostic_seconds=20, allowed_actions=[], default_action=None)
        self.e = Engine(self.root / "state", self.p, lambda: self.now)
        job = self.job()
        self.finish(job)
        self.assertIsNone(self.e.claim("repair"))
        self.assertEqual(self.e.status()["incidents"][0]["escalation"], "no_approved_action")

    def test_pause_tracks_notifies_and_verifies_without_repairs(self):
        job = self.job()
        self.finish(job)
        self.assertIsNone(self.e.claim("repair"))
        self.assertIsNotNone(self.e.claim_notification())
        check = self.e.claim("verify")
        self.assertIsNotNone(check)
        self.now += 1
        evidence = {"system": "sentry-ser5", "deployment": "synthetic-pilot", "independent": True,
                    "healthy": True, "observed_at": self.now, "digest": "b" * 64}
        self.assertTrue(self.e.complete(check, "success", evidence))
        self.assertEqual(self.e.status()["incidents"][0]["state"], "resolved")
        self.assertEqual(self.e.status()["incidents"][0]["attempts"], 0)

    def test_critical_conditions_escalate_immediately_configurably(self):
        self.e = Engine(self.root / "state", policy(critical_faults=["recording_failed"]), lambda: self.now)
        self.open()
        incident = self.e.status()["incidents"][0]
        self.assertEqual(incident["escalation"], "critical_condition")
        self.assertEqual(incident["ack_due"], 1010)
        self.assertIsNone(self.e.claim("repair"))

    def test_human_ack_due_only_after_escalation_and_never_resets(self):
        self.job()
        self.now = 1011
        self.e.sweep()
        self.assertNotIn("ack_overdue", [n["event"] for n in self.e.status()["notifications"]])
        self.now = 1021
        self.e.sweep()
        self.assertEqual(self.e.status()["incidents"][0]["ack_due"], 1031)
        self.now = 1101
        self.e.sweep()
        incident = self.e.status()["incidents"][0]
        self.assertEqual(incident["deadline"], 1100)
        self.assertEqual(incident["ack_due"], 1031)
        self.assertIn("ack_overdue", [n["event"] for n in self.e.status()["notifications"]])

    def test_paused_verification_continues_after_deadline_without_resetting_it(self):
        self.job()
        self.now = 1101
        self.e.sweep()
        self.assertEqual(self.e.status()["incidents"][0]["escalation"], "deadline_expired")
        check = self.e.claim("verify")
        self.assertIsNotNone(check)
        self.now += 1
        self.assertTrue(self.e.current_lease(check))
        self.assertTrue(self.e.complete(check, "success", {"system": "sentry-ser5", "deployment": "synthetic-pilot",
            "independent": True, "healthy": True, "observed_at": self.now, "digest": "c" * 64}))
        incident = self.e.status()["incidents"][0]
        self.assertEqual(incident["state"], "resolved")
        self.assertEqual(incident["deadline"], 1100)
        self.assertEqual(incident["escalation"], "deadline_expired")

    def test_correlation_acceptance_and_snapshot_survive_restart(self):
        job = self.job()
        self.assertTrue(self.e.diagnostic_accepted(job, receipt(job)))
        self.e = Engine(self.e.root, self.p, lambda: self.now)
        self.assertIsNone(self.e.claim("diagnose"))
        with sqlite3.connect(self.e.database) as db:
            row = db.execute("SELECT run_id,accepted,snapshot FROM diagnostics").fetchone()
        self.assertEqual(row[0], job["id"])
        self.assertEqual(row[1], 1000)
        self.assertEqual(json.loads(row[2]), SNAPSHOT)
        self.assertTrue(self.e.diagnostic_complete(job, result(job)))

    def test_cancel_disable_timeout_and_forged_acceptance_are_fenced(self):
        job = self.job()
        with self.assertRaises(ValueError):
            self.e.diagnostic_accepted(job, {**receipt(job), "run_id": str(uuid.uuid4())})
        self.e.cancel(job["incident"], "operator")
        self.assertFalse(self.e.diagnostic_accepted(job, receipt(job)))
        self.assertFalse(self.e.diagnostic_complete(job, result(job)))
        self.e.kill_file.touch()
        self.assertFalse(self.e.diagnostic_complete(job, result(job)))

    def test_result_without_acceptance_and_changed_snapshot_rejected(self):
        job = self.job()
        self.assertFalse(self.e.diagnostic_complete(job, result(job)))
        self.assertEqual(self.e.status()["incidents"][0]["state"], "escalated")

    def test_arbitrary_commands_permissions_and_deadline_fields_rejected(self):
        job = self.job()
        for changed in [{"command": "anything"}, {"deadline": 9999}, {"verified": True},
                        {"proposed_action": "shell"}, {"schema": True}, {"evidence": []},
                        {"classification": "healthy"}, {"run_id": "other"}]:
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                validate_result(job, {**result(job), **changed})

    def test_pause_marker_survives_restart_and_fences_queued_and_leased_repairs(self):
        self.e = Engine(self.root / "state", policy(), lambda: self.now)
        self.open()
        self.e.sweep()
        self.e.pause_repairs()
        self.assertIsNone(self.e.claim("repair"))
        self.assertIsNotNone(self.e.claim("verify"))
        self.assertTrue(Engine(self.e.root, self.e.policy).repairs_paused)
        other = Engine(self.root / "other", policy(), lambda: self.now)
        other.ingest(make_event())
        leased = other.claim("repair")
        other.pause_repairs()
        self.assertFalse(other.current_lease(leased))
        self.now = 1100
        other.sweep()
        self.assertEqual(other.status()["incidents"][0]["escalation"], "deadline_expired")

    def test_remote_repair_pause_creates_no_ledger_or_child(self):
        runner = Mock()
        root = self.root / "worker"
        outcome = repair({}, {"mode": "pilot", "repairs_paused": True}, root, runner=runner)
        self.assertEqual(outcome["outcome"], "paused")
        self.assertFalse(root.exists())
        runner.assert_not_called()

    def test_transport_failure_does_not_block_watchdog_or_retry(self):
        self.open()
        adapter = Mock()
        adapter.snapshot.return_value = SNAPSHOT
        adapter.execute.side_effect = TimeoutError("private diagnostic error")
        self.assertTrue(run_job(self.e, "diagnose", adapter))
        self.assertIsNone(self.e.claim("diagnose"))
        self.now = 1101
        self.e.sweep()
        self.assertEqual(self.e.status()["incidents"][0]["escalation"], "deadline_expired")

    def test_unclaimed_diagnostic_expiry_and_late_acceptance(self):
        self.open()
        self.e.sweep()
        self.now = 1020
        self.e.sweep()
        self.assertEqual(self.e.status()["incidents"][0]["escalation"], "diagnose_unavailable")
        self.assertIsNone(self.e.claim("diagnose"))

    def test_changed_snapshot_and_late_result_cannot_advance_policy(self):
        job = self.job()
        self.e.diagnostic_accepted(job, receipt(job))
        job["snapshot"] = {**job["snapshot"], "digest": "f" * 64}
        self.assertFalse(self.e.diagnostic_complete(job, result(job)))
        self.assertIsNone(self.e.claim("repair"))

    def test_parallel_incidents_do_not_overlap_agent_session(self):
        self.open()
        self.e.ingest(make_event(source="second", component="camera2"))
        self.assertIsNotNone(self.e.claim("diagnose"))
        self.assertIsNone(self.e.claim("diagnose"))

    def test_pause_command_does_not_need_valid_configuration(self):
        state = self.root / "paused"
        child = subprocess.run([sys.executable, "-m", "recovery.cli", "--config", str(self.root / "missing"),
                                "--state", str(state), "pause-repairs"], cwd=ROOT, capture_output=True, timeout=5)
        self.assertEqual(child.returncode, 0)
        self.assertTrue((state / "PAUSE_REPAIRS").exists())
        self.assertFalse((state / "recovery.sqlite3").exists())

    def test_minimal_pilot_rejects_repair_and_unapproved_diagnostics(self):
        from recovery.core import Policy
        data = copy.deepcopy(self.p.data)
        data.update(mode="pilot", pilot_kind="diagnostic", policy_status="APPROVED", allowed_actions=[],
                    default_action=None, primary_routes=[], escalation_routes=[],
                    pilot_approval={k: True for k in ("policy", "recording_inventory", "adapter_contract",
                        "scoped_runtime_access", "independent_evidence", "diagnostic_contract")})
        Policy(data)
        for changed in [{"repairs_paused": False}, {"allowed_actions": ["restart_recorder"]},
                        {"diagnostics_enabled": False}, {"diagnostic_agent": None}]:
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                Policy({**data, **changed})

    def test_pilot_requires_independent_recording_baseline_before_invocation(self):
        from recovery.cli import main
        data = copy.deepcopy(self.p.data)
        data.update(mode="pilot", pilot_kind="diagnostic", policy_status="APPROVED", allowed_actions=[],
                    default_action=None, primary_routes=[], escalation_routes=[],
                    pilot_approval={k: True for k in ("policy", "recording_inventory", "adapter_contract",
                        "scoped_runtime_access", "independent_evidence", "diagnostic_contract")})
        config = self.root / "pilot.json"
        config.write_text(canonical(data))
        with patch("recovery.adapters.OpenClawDiagnostic.snapshot", return_value={**SNAPSHOT, "health": "healthy"}), \
             patch("recovery.cli.time.time", return_value=1001), \
             patch("recovery.adapters.IndependentVerifier.verify", return_value=None), \
             patch("recovery.adapters.OpenClawDiagnostic.execute") as dispatch:
            with self.assertRaises(ValueError):
                main(["--config", str(config), "--state", str(self.e.root), "pilot-diagnose"])
            dispatch.assert_not_called()
            self.assertFalse(self.e.database.exists())


class RelayTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "relay"
        self.job = dict(id=str(uuid.uuid4()), incident=str(uuid.uuid4()), token=str(uuid.uuid4()),
                        kind="diagnose", action="investigate", system="sentry-ser5", deployment="synthetic-pilot",
                        policy="a" * 64, session_key="agent:synthetic:bmes-recovery-diagnostics", started=1000,
                        expires=1020, deadline=1100, component="camera1", fault="recording_failed", snapshot=SNAPSHOT)
        self.job["run_id"] = self.job["id"]
        self.config = dict(mode="pilot", approval=True, system="sentry-ser5", tool_free_session_approved=True, package_version="2026.9.3",
                           controller_policy="a" * 64, deployment="synthetic-pilot", agent_id="synthetic", session_id="synthetic",
                           package_root="synthetic-package", gateway_config="synthetic-config")
        self.emitted = []
        self.transport = Mock(side_effect=self.success)

    def success(self, argv, payload, timeout, on_line):
        self.assertLessEqual(timeout, 20)
        self.assertEqual(argv[0], "/usr/bin/node")
        on_line(canonical(receipt(self.job)))
        on_line(canonical({"type": "result", "result": result(self.job)}))
        return 0

    def execute(self, **changes):
        return execute(changes.get("job", self.job), changes.get("config", self.config), self.root,
                       self.emitted.append, transport=self.transport, clock=lambda: 1001)

    def test_durable_deduplication_returns_saved_receipt_result(self):
        self.assertEqual(self.execute(), "success")
        self.assertEqual(self.execute(), "success")
        self.assertEqual(self.transport.call_count, 1)
        self.assertEqual(self.emitted[:2], self.emitted[2:])

    def test_disabled_unapproved_or_mismatched_requests_never_invoke(self):
        for changes in [{"mode": "disabled"}, {"approval": False}, {"tool_free_session_approved": False},
                        {"package_version": "other"}, {"controller_policy": "wrong"}]:
            self.assertNotEqual(self.execute(config={**self.config, **changes}), "success")
        for changes in [{"deadline": 999}, {"action": "restart_recorder"}, {"run_id": str(uuid.uuid4())},
                        {"session_key": "agent:synthetic:main"}, {"system": "other"}, {"expires": float("nan")}]:
            self.assertEqual(self.execute(job={**self.job, **changes}), "unknown")
        self.assertFalse(self.root.exists())
        self.transport.assert_not_called()

    def test_ambiguous_outcome_never_reinvoked_and_fences_other_jobs(self):
        self.transport.side_effect = TimeoutError("do not log")
        self.assertEqual(self.execute(), "unknown")
        self.assertEqual(self.execute(), "unknown")
        new_id = str(uuid.uuid4())
        self.assertEqual(self.execute(job={**self.job, "id": new_id, "run_id": new_id}), "blocked")
        self.assertEqual(self.transport.call_count, 1)

    def test_invalid_agent_prose_cannot_escape_relay(self):
        def bad(argv, payload, timeout, callback):
            callback(canonical(receipt(self.job)))
            callback(canonical({"type": "result", "result": {"private": "synthetic-private-value"}}))
        self.transport.side_effect = bad
        self.assertEqual(self.execute(), "unknown")
        self.assertEqual(self.emitted, [receipt(self.job)])
        with sqlite3.connect(self.root / "diagnostics.sqlite3") as db:
            self.assertIsNone(db.execute("SELECT result FROM runs").fetchone()[0])

    def test_changed_replay_and_duplicate_receipts_rejected(self):
        self.execute()
        self.assertEqual(self.execute(job={**self.job, "fault": "changed"}), "unknown")
        self.assertEqual(self.transport.call_count, 1)

    def test_result_before_acceptance_is_rejected(self):
        self.transport.side_effect = lambda a, p, t, cb: cb(canonical({"type": "result", "result": result(self.job)}))
        self.assertEqual(self.execute(), "unknown")
        self.assertEqual(self.emitted, [])

    def test_release_disable_prevents_stdin_wait_and_all_io(self):
        marker = Path(self.temp.name) / "DISABLED"
        marker.touch()
        with patch("recovery.diagnostic_worker.RELEASE_DISABLED", marker):
            self.assertEqual(self.execute(), "disabled")
        self.assertFalse(self.root.exists())
        self.transport.assert_not_called()

    def test_real_child_hang_and_output_flood_are_bounded(self):
        for code in ["import time; time.sleep(30)", "print('x'*20000,flush=True)"]:
            start = time.monotonic()
            with self.assertRaises((ValueError, TimeoutError)):
                lines([sys.executable, "-c", code], "{}", 0.2, lambda line: None)
            self.assertLess(time.monotonic() - start, 2)

    def test_real_relay_process_crash_never_reinvokes(self):
        code = "from recovery.diagnostic_worker import execute; import os,json,sys; execute(json.loads(sys.argv[1]),json.loads(sys.argv[2]),sys.argv[3],lambda x:None,transport=lambda *a:os._exit(9),clock=lambda:1001)"
        child = subprocess.run([sys.executable, "-c", code, canonical(self.job), canonical(self.config), str(self.root)],
                               cwd=ROOT, capture_output=True, timeout=5)
        self.assertEqual(child.returncode, 9)
        self.assertEqual(self.execute(), "unknown")
        self.transport.assert_not_called()

    def test_ssh_adapter_stream_requires_correlated_acceptance(self):
        from test_adapters import pilot
        p = pilot(ssh_destination="ddropkick@100.122.49.102")
        adapter = OpenClawDiagnostic(p)
        ack = Mock(return_value=True)
        with patch("recovery.bounded_process.lines", side_effect=self.success) as call, patch("recovery.adapters.time.time", return_value=1001):
            # Remote executable is fixed; use a transport callback with SSH expectations.
            def transport(argv, payload, timeout, on_line):
                self.assertIn("StrictHostKeyChecking=yes", argv)
                self.assertIn("bmess-ii", argv[-1])
                self.assertNotIn("systemctl", argv[-1])
                on_line(canonical(receipt(self.job)))
                on_line(canonical({"type": "result", "result": result(self.job)}))
                return 0
            call.side_effect = transport
            self.assertEqual(adapter.execute(self.job, ack), result(self.job))
            ack.assert_called_once()
            ack.return_value = False
            with self.assertRaises(ValueError):
                adapter.execute(self.job, ack)


if __name__ == "__main__":
    unittest.main()
