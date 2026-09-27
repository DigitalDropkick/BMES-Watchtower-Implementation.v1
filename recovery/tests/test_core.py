import concurrent.futures
import copy
import json
import multiprocessing
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import Mock

from recovery.adapters import run_job, run_notification
from recovery.core import Engine, Policy


ROOT = Path(__file__).resolve().parents[2]
DEFAULTS = json.loads((ROOT / "recovery/config/disabled.json").read_text())


def policy(**changes):
    data = copy.deepcopy(DEFAULTS)
    data.update(mode="simulation", deployment="synthetic-pilot", operators=["operator"],
                diagnostics_enabled=False, repairs_paused=False, diagnostic_agent="synthetic-agent",
                allowed_actions=["restart_recorder"], repairable_faults=["recording_failed"],
                default_action="restart_recorder", primary_routes=["primary"], escalation_routes=["backup"],
                resolution_seconds=100, ack_seconds=10, job_seconds=20, verification_seconds=15,
                retry_seconds=5, reminder_seconds=30, notification_seconds=3,
                system_cooldown_seconds=1, system_action_budget=5, max_actions=2)
    data.update(changes)
    return Policy(data)


def make_event(source="synthetic-1", component="camera1", fault="recording_failed", detected=1000):
    return dict(source=source, tenant="bmes", system="sentry-ser5", deployment="synthetic-pilot",
                component=component, fault=fault, detected_at=detected)


def blocked_transport(state, data, ready):
    engine = Engine(state, Policy(data), lambda: 1001)
    job = engine.claim("repair")
    ready.send(job["id"])
    # Represents an unresponsive remote agent; this process never holds SQLite.
    ready.recv()


class CoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.now = 1000.0
        self.p = policy()
        self.e = Engine(self.root / "state", self.p, lambda: self.now)

    def incident(self, ident):
        return next(i for i in self.e.status()["incidents"] if i["id"] == ident)

    def open(self, **kw):
        return self.e.ingest(make_event(**kw))

    def verified(self, job):
        return dict(system="sentry-ser5", deployment="synthetic-pilot", independent=True,
                    healthy=True, observed_at=self.now, digest="a" * 64)

    def repair_then_verify(self, outcome="success"):
        ident = self.open()
        repair = self.e.claim("repair")
        self.now += 1
        self.assertTrue(self.e.complete(repair, outcome))
        verification = self.e.claim("verify")
        self.now += 1
        return ident, repair, verification

    def test_disabled_all_entrypoints_no_database_or_adapter_calls(self):
        e = Engine(self.root / "absent", Policy(copy.deepcopy(DEFAULTS)))
        trap = Mock()
        self.assertIsNone(e.ingest({"malformed": "ignored while disabled"}))
        self.assertFalse(e.acknowledge("any", "any"))
        self.assertFalse(e.cancel("any", "any"))
        self.assertFalse(run_job(e, "repair", trap))
        self.assertFalse(run_job(e, "verify", trap))
        self.assertFalse(run_notification(e, trap))
        e.sweep()
        self.assertFalse(e.root.exists())
        self.assertEqual(trap.mock_calls, [])

    def test_duplicate_incidents_and_multiple_source_observations_share_deadline(self):
        ident = self.open()
        self.now += 20
        self.assertEqual(ident, self.open())
        self.assertEqual(ident, self.open(source="synthetic-2", detected=self.now))
        self.assertEqual(self.incident(ident)["deadline"], 1100)
        self.assertEqual(len(self.e.status()["incidents"]), 1)

    def test_distinct_camera_faults_not_suppressed(self):
        one = self.open()
        two = self.open(source="synthetic-2", component="camera2")
        self.assertNotEqual(one, two)
        self.e.sweep()
        self.assertEqual(len(self.e.status()["incidents"]), 2)
        self.assertEqual(len(self.e.status()["jobs"]), 1)

    def test_source_identity_cannot_be_rebound(self):
        self.open()
        with self.assertRaises(ValueError):
            self.open(component="camera2")

    def test_foreign_scope_rejected(self):
        event = make_event()
        for field, value in [("system", "argus-ser5"), ("tenant", "other"), ("deployment", "other")]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.e.ingest({**event, field: value})

    def test_invalid_timestamps_and_extra_payload_rejected(self):
        for value in [True, float("nan"), float("inf"), 1001, -1]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.open(detected=value)
        with self.assertRaises(ValueError):
            self.e.ingest({**make_event(), "payload": "private data"})

    def test_acknowledgment_is_authorized_and_not_resolution(self):
        ident = self.open()
        with self.assertRaises(PermissionError):
            self.e.acknowledge(ident, "viewer")
        self.assertTrue(self.e.acknowledge(ident, "operator"))
        self.assertEqual(self.incident(ident)["state"], "open")
        self.now = 1100
        self.e.sweep()
        self.assertEqual(self.incident(ident)["escalation"], "deadline_expired")

    def test_routine_detection_does_not_request_human_acknowledgment(self):
        ident = self.open()
        self.now = 1011
        self.e.sweep()
        self.assertNotIn("ack_overdue", [n["event"] for n in self.e.status()["notifications"]])
        self.assertIsNone(self.incident(ident)["owner"])

    def test_agent_unavailable_before_claim(self):
        ident = self.open()
        self.e.sweep()
        self.now = 1021
        self.e.sweep()
        self.assertEqual(self.incident(ident)["escalation"], "repair_unavailable")
        self.assertEqual(self.incident(ident)["attempts"], 0)

    def test_hung_job_is_unknown_never_repaired_again(self):
        ident = self.open()
        self.e.claim("repair")
        self.now = 1021
        self.e.sweep()
        self.assertEqual(self.incident(ident)["escalation"], "repair_outcome_unknown")
        self.assertIsNone(self.e.claim("repair"))

    def test_real_blocked_process_cannot_block_independent_watchdog(self):
        ident = self.open()
        parent, child = multiprocessing.Pipe()
        process = multiprocessing.Process(target=blocked_transport, args=(self.e.root, self.p.data, child))
        process.start()
        try:
            self.assertTrue(parent.poll(5))
            parent.recv()
            self.now = 1101
            start = time.monotonic()
            # Recreated independent engine; agent process is still blocked.
            Engine(self.e.root, self.p, lambda: self.now).sweep()
            self.assertLess(time.monotonic() - start, 2)
            self.assertTrue(process.is_alive())
            self.assertEqual(self.incident(ident)["escalation"], "deadline_expired")
        finally:
            parent.send("stop")
            process.join(5)
            if process.is_alive():
                process.terminate()
                process.join()
            parent.close()
            child.close()

    def test_agent_success_is_not_resolution(self):
        ident, _, verification = self.repair_then_verify()
        self.assertEqual(self.incident(ident)["state"], "open")
        self.assertEqual(verification["kind"], "verify")

    def test_independent_post_repair_evidence_resolves(self):
        ident, _, verification = self.repair_then_verify()
        self.assertTrue(self.e.complete(verification, "success", self.verified(verification)))
        self.assertEqual(self.incident(ident)["state"], "resolved")

    def test_false_success_and_unsuccessful_repair_exhaust_budget(self):
        ident, _, verification = self.repair_then_verify("failed")
        self.e.complete(verification, "failed")
        self.now += 6
        second = self.e.claim("repair")
        self.assertIsNotNone(second)
        self.now += 1
        self.e.complete(second, "success")
        check = self.e.claim("verify")
        self.now += 1
        self.e.complete(check, "success", {"healthy": True})
        self.assertEqual(self.incident(ident)["escalation"], "verification_failed")
        self.assertEqual(self.incident(ident)["attempts"], 2)
        self.assertEqual(self.incident(ident)["deadline"], 1100)

    def test_invalid_verification_identity_freshness_or_provenance_fails(self):
        changes = [{"independent": False}, {"observed_at": 1000}, {"observed_at": 2000},
                   {"deployment": "old"}, {"system": "argus-ser5"}, {"healthy": "true"},
                   {"digest": "missing"}]
        for i, change in enumerate(changes):
            with self.subTest(change=change):
                e = Engine(self.root / str(i), policy(max_actions=1), lambda: self.now)
                ident = e.ingest(make_event(detected=self.now))
                job = e.claim("repair")
                self.now += 1
                e.complete(job, "success")
                check = e.claim("verify")
                self.now += 1
                e.complete(check, "success", {**self.verified(check), **change})
                self.assertNotEqual(e.status()["incidents"][0]["state"], "resolved")

    def test_verification_polling_never_resets_deadline(self):
        ident, _, check = self.repair_then_verify()
        end = check["expires"]
        self.assertTrue(self.e.defer_verification(check))
        self.assertIsNone(self.e.claim("verify"))
        self.now += 5
        check = self.e.claim("verify")
        self.assertEqual(check["expires"], end)
        self.e.defer_verification(check)
        self.now = end
        self.e.sweep()
        self.assertEqual(self.incident(ident)["state"], "escalated")
        self.assertEqual(self.incident(ident)["deadline"], 1100)

    def test_late_results_do_not_resolve_or_enqueue_more_work(self):
        ident, _, check = self.repair_then_verify()
        self.now = 1100
        self.assertFalse(self.e.complete(check, "success", self.verified(check)))
        self.e.sweep()
        self.assertEqual(self.incident(ident)["state"], "escalated")

    def test_cancellation_fences_queued_and_inflight_work_and_notices(self):
        ident = self.open()
        job = self.e.claim("repair")
        notice = self.e.claim_notification()
        self.assertTrue(self.e.cancel(ident, "operator"))
        self.assertFalse(self.e.current_lease(job))
        self.assertFalse(self.e.current_notification(notice))
        self.assertFalse(self.e.complete(job, "success"))
        self.assertFalse(self.e.delivered(notice, True))
        self.now += 200
        self.e.sweep()
        self.assertEqual(self.incident(ident)["state"], "cancelled")

    def test_disable_file_prevents_io_and_ledger_mutation(self):
        ident = self.open()
        job = self.e.claim("repair")
        self.e.kill_file.touch()
        before = self.e.status()
        adapter = Mock()
        self.now += 500
        self.e.sweep()
        self.e.ingest(make_event("synthetic-2"))
        self.e.complete(job, "success")
        self.e.acknowledge(ident, "operator")
        self.e.cancel(ident, "operator")
        self.assertFalse(run_job(self.e, "repair", adapter))
        self.assertFalse(run_notification(self.e, adapter))
        self.assertEqual(self.e.status(), before)
        self.assertEqual(adapter.mock_calls, [])
        self.e.kill_file.unlink()  # Synthetic test directory only.
        self.e.sweep()
        self.assertEqual(self.incident(ident)["escalation"], "deadline_expired")

    def test_notification_failure_retries_bounded_then_uses_backup(self):
        ident = self.open()
        self.e.acknowledge(ident, "operator")
        for _ in range(3):
            notice = self.e.claim_notification()
            self.e.delivered(notice, False)
            self.now += 5
        notices = self.e.status()["notifications"]
        self.assertTrue(any(n["state"] == "failed" and n["attempts"] == 3 for n in notices))
        self.assertTrue(any(n["event"].startswith("delivery_failed:") and n["route"] == "backup" for n in notices))

    def test_notification_acceptance_is_not_human_ack(self):
        ident = self.open()
        notice = self.e.claim_notification()
        self.assertTrue(self.e.delivered(notice, True))
        self.assertIsNone(self.incident(ident)["acknowledged"])

    def test_crashed_notification_lease_recovers_without_deadline_change(self):
        ident = self.open()
        old = self.e.claim_notification()
        self.now += 4
        self.e.sweep()
        self.now += 5
        new = Engine(self.e.root, self.p, lambda: self.now).claim_notification()
        self.assertEqual(new["id"], old["id"])
        self.assertNotEqual(new["token"], old["token"])
        self.assertFalse(self.e.delivered(old, True))
        self.assertEqual(self.incident(ident)["deadline"], 1100)

    def test_process_restart_durable_state(self):
        ident = self.open()
        self.e.claim("repair")
        code = "from recovery.core import Engine,Policy; import json,sys; e=Engine(sys.argv[1],Policy(json.loads(sys.argv[2])),lambda:1101); e.sweep(); print(e.status()['incidents'][0]['state'])"
        result = subprocess.run([sys.executable, "-c", code, str(self.e.root), json.dumps(self.p.data)],
                                cwd=ROOT, capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "escalated")
        self.assertEqual(self.incident(ident)["deadline"], 1100)

    def test_concurrent_ingest_and_dispatch_reserve_only_one_job(self):
        def ingest(_):
            return Engine(self.e.root, self.p, lambda: 1000).ingest(make_event())
        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
            ids = list(pool.map(ingest, range(12)))
        self.assertEqual(len(set(ids)), 1)
        def claim(_):
            return Engine(self.e.root, self.p, lambda: 1001).claim("repair")
        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
            jobs = list(pool.map(claim, range(12)))
        self.assertEqual(sum(j is not None for j in jobs), 1)
        self.assertEqual(self.incident(ids[0])["attempts"], 1)

    def test_deadline_and_audit_sql_mutation_rejected(self):
        ident = self.open()
        with sqlite3.connect(self.e.database) as db:
            for sql, parameters in [("UPDATE incidents SET deadline=9999 WHERE id=?", (ident,)),
                                    ("DELETE FROM audit", ())]:
                with self.assertRaises(sqlite3.IntegrityError):
                    db.execute(sql, parameters)

    def test_policy_change_cannot_reset_existing_incident(self):
        ident = self.open()
        other = Engine(self.e.root, policy(resolution_seconds=200), lambda: 1001)
        with self.assertRaises(ValueError):
            other.sweep()
        self.assertEqual(self.incident(ident)["deadline"], 1100)

    def test_backward_clock_escalates_and_stops_execution(self):
        ident = self.open()
        job = self.e.claim("repair")
        self.now -= 10
        self.e.sweep()
        self.assertFalse(self.e.current_lease(job))
        self.assertEqual(self.incident(ident)["escalation"], "clock_untrusted")

    def test_old_source_event_expires_immediately(self):
        ident = self.open(detected=100)
        self.e.sweep()
        self.assertEqual(self.incident(ident)["escalation"], "deadline_expired")
        self.assertEqual(self.e.status()["jobs"], [])

    def test_reopen_uses_new_occurrence_but_old_event_stays_closed(self):
        ident, _, check = self.repair_then_verify()
        self.e.complete(check, "success", self.verified(check))
        self.assertEqual(self.open(), ident)
        self.now += 1
        next_id = self.open(source="synthetic-2", detected=self.now)
        self.assertNotEqual(next_id, ident)

    def test_new_observation_cannot_undo_cancel_or_reopen_pre_resolution_fault(self):
        ident = self.open()
        self.e.cancel(ident, "operator")
        self.now += 20
        self.assertEqual(self.open(source="another-report", detected=self.now), ident)
        self.assertIsNone(self.e.claim("repair"))
        self.assertEqual(self.incident(ident)["state"], "cancelled")

    def test_unseen_late_report_cannot_reopen_resolved_incident(self):
        ident, _, check = self.repair_then_verify()
        self.e.complete(check, "success", self.verified(check))
        self.now += 20
        self.assertEqual(self.open(source="late-report", detected=1001), ident)

    def test_unknown_transport_response_never_retries(self):
        ident = self.open()
        adapter = Mock()
        adapter.execute.side_effect = TimeoutError("private error must not escape")
        run_job(self.e, "repair", adapter)
        self.assertEqual(self.incident(ident)["escalation"], "repair_outcome_unknown")

    def test_missing_recording_evidence_is_not_permission_to_restart(self):
        ident = self.open(fault="evidence_missing")
        self.assertIsNone(self.e.claim("repair"))
        self.assertEqual(self.incident(ident)["escalation"], "no_approved_action")

    def test_system_budget_limits_distinct_incidents(self):
        self.e = Engine(self.e.root, policy(system_action_budget=1), lambda: self.now)
        _, _, check = self.repair_then_verify()
        self.e.complete(check, "success", self.verified(check))
        ident = self.open(source="synthetic-2", component="camera2", detected=self.now)
        self.now += 2
        self.assertIsNone(self.e.claim("repair"))
        self.assertEqual(self.incident(ident)["escalation"], "system_action_budget_exhausted")


if __name__ == "__main__":
    unittest.main()
