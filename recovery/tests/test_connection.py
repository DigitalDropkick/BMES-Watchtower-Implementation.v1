import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from recovery.connection_test import job_for, run
from recovery.diagnostic_contract import canonical, identity, prompt, validate_job, validate_result, validate_snapshot
from recovery.diagnostic_worker import execute, main


class ConnectionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "test-state"
        self.config = dict(mode="connection-test", connection_test_approved=True, connection_test_only=True,
                           repairs_paused=True, allowed_actions=[], notification_routes=[],
                           scoped_access_verified=True, session_policy_verified=True, harness_verified=True,
                           system="sentry-ser5", deployment="CONNECTION-TEST", controller_policy="a" * 64,
                           agent_id="synthetic", session_key="agent:synthetic:subagent:bmes-recovery-diagnostics")
        self.now = 1000

    def completion(self, job):
        return dict(schema=1, **identity(job), classification="connection_test", proposed_action=None,
                    evidence=[{k: job["snapshot"][k] for k in ("ref", "digest", "observed_at")}])

    def success(self, argv, raw, timeout, emit):
        job = json.loads(raw)
        self.assertEqual(job["kind"], "connection_test")
        self.assertIn("StrictHostKeyChecking=yes", argv)
        self.assertIn("IdentityAgent=none", argv)
        self.assertEqual(timeout, 60)
        emit(canonical({"type": "accepted", **identity(job)}))
        emit(canonical({"type": "result", "result": self.completion(job)}))
        return 0

    def test_disabled_has_no_state_or_transport(self):
        transport = Mock()
        result = run({**self.config, "mode": "disabled"}, self.root, transport, lambda: self.now)
        self.assertEqual(result["status"], "disabled")
        self.assertFalse(self.root.exists())
        transport.assert_not_called()

    def test_missing_gates_reject_without_state(self):
        for key in ("connection_test_approved", "connection_test_only", "repairs_paused",
                    "scoped_access_verified", "session_policy_verified", "harness_verified"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                run({**self.config, key: False}, self.root, Mock(), lambda: self.now)
        self.assertFalse(self.root.exists())

    def test_correlated_result_and_automatic_disable(self):
        result = run(self.config, self.root, self.success, lambda: self.now)
        self.assertEqual(result["status"], "PASS")
        self.assertTrue(result["accepted"])
        self.assertTrue(result["schema_valid_result"])
        self.assertFalse(result["recording_health_verified"])
        self.assertTrue((self.root / "DISABLED").exists())

    def test_restart_and_new_identifiers_cannot_replenish_budget(self):
        run(self.config, self.root, self.success, lambda: self.now)
        (self.root / "DISABLED").unlink()
        old = (self.root / "invocation.json").read_text()
        transport = Mock()
        self.assertEqual(run(self.config, self.root, transport, lambda: self.now + 10)["status"], "already-reserved")
        self.assertEqual((self.root / "invocation.json").read_text(), old)
        transport.assert_not_called()

    def test_timeout_is_unknown_and_never_retried(self):
        transport = Mock(side_effect=TimeoutError("synthetic private error"))
        self.assertEqual(run(self.config, self.root, transport, lambda: self.now)["status"], "unknown")
        run(self.config, self.root, transport, lambda: self.now)
        self.assertEqual(transport.call_count, 1)
        self.assertNotIn("synthetic private error", (self.root / "events.jsonl").read_text())

    def test_late_completion_cannot_pass(self):
        def late(argv, raw, timeout, emit):
            self.now += 61
            return self.success(argv, raw, timeout, emit)
        result = run(self.config, self.root, late, lambda: self.now)
        self.assertEqual(result["status"], "unknown")
        self.assertFalse(result["schema_valid_result"])

    def test_cancel_fences_result_and_preserves_reservation(self):
        def cancelled(argv, raw, timeout, emit):
            (self.root / "DISABLED").touch()
            return self.success(argv, raw, timeout, emit)
        self.assertEqual(run(self.config, self.root, cancelled, lambda: self.now)["status"], "unknown")
        self.assertTrue((self.root / "invocation.json").exists())

    def test_connection_result_cannot_assert_health_or_repair(self):
        job = job_for(self.config, self.now)
        for change in ({"classification": "no_fault_observed"}, {"proposed_action": "restart_recorder"}):
            with self.assertRaises(ValueError):
                validate_result(job, {**self.completion(job), **change})
        self.assertIn("CONNECTION TEST ONLY", prompt(job))

    def test_synthetic_summary_cannot_enter_real_evidence_contract(self):
        job = job_for(self.config, self.now)
        with self.assertRaises(ValueError):
            validate_snapshot(job["snapshot"])
        with self.assertRaises(ValueError):
            validate_job({**job, "kind": "diagnose", "action": "investigate"}, self.config, self.now)

    def test_relay_durable_single_invocation_and_replay(self):
        job = job_for(self.config, self.now)
        config = {**self.config, "mode": "pilot", "approval": True, "tool_free_session_approved": True,
                  "package_version": "2026.9.3", "package_root": "synthetic", "gateway_config": "synthetic", "session_id": "synthetic"}
        def gateway(argv, raw, timeout, emit):
            envelope = json.loads(raw)
            emit(canonical({"type": "accepted", **identity(envelope["job"])}))
            emit(canonical({"type": "result", "result": self.completion(envelope["job"])}))
            return 0
        transport = Mock(side_effect=gateway)
        self.assertEqual(execute(job, config, self.root, lambda x: None, transport, lambda: self.now), "success")
        self.assertEqual(execute(job, config, self.root, lambda x: None, transport, lambda: self.now), "success")
        self.assertEqual(execute(job_for(self.config, self.now), config, self.root, lambda x: None, transport, lambda: self.now), "blocked")
        self.assertEqual(transport.call_count, 1)

    def test_disabled_relay_handshake_does_not_read_stdin_or_create_state(self):
        cfg = Path(self.temp.name) / "config.json"
        cfg.write_text('{"mode":"disabled"}')
        output = io.StringIO()
        stdin = Mock()
        stdin.buffer.read.side_effect = AssertionError("must not read stdin")
        with patch("sys.argv", ["relay", "--config", str(cfg), "--state", str(self.root)]), patch("sys.stdin", stdin), contextlib.redirect_stdout(output):
            self.assertEqual(main(), 0)
        self.assertEqual(json.loads(output.getvalue()), {"type": "handshake", "protocol": "bmes-diagnostic-v1", "disabled": True})
        self.assertFalse(self.root.exists())


if __name__ == "__main__":
    unittest.main()
