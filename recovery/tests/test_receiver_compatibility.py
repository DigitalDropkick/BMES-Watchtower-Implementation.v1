import copy
import datetime as dt
import hashlib
import hmac
import importlib.util
import io
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

from bridge.vendor import blue_field_evidence as evidence
from recovery.staged.reporter_contract import report


class ReceiverCompatibilityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
        self.stamp = lambda seconds: (self.now + dt.timedelta(seconds=seconds)).isoformat()
        self.policy = {"policy_status": "APPROVED", "system_id": "sentry-ser5", "deployment_id": "synthetic-deployment",
                       "inventory_version": "synthetic-v1", "cameras": [{"slot": i, "agent_id": i} for i in range(1, 5)]}
        self.measurements = {"observed_at": self.stamp(-1), "agent": {"process_alive": True, "http_ok": True},
                             "storage": {"mount_verified": True, "baseline_confirmed": True, "free_percent": 40},
                             "cameras": [{"id": i, "active": True, "recording_enabled": True, "recording_fresh": True,
                                          "growing": True, "playback_verified": True, "growth_observed_at": self.stamp(-3),
                                          "playback_checked_at": self.stamp(-2), "completed_clip_at": self.stamp(-10)} for i in range(1, 5)]}
        self.payload = report(self.policy, self.measurements)
        self.expected = {"report_fresh_seconds": 180, "systems": {"sentry-ser5": {"cameras": self.policy["cameras"]}}}
        self.secret = b"synthetic-test-only-not-a-credential"

    def receiver(self, name):
        spec = importlib.util.spec_from_file_location(name, Path(__file__).parent / "fixtures" / (name + ".py"))
        module = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, blue_field_evidence=evidence):
            spec.loader.exec_module(module)
        module.DB_PATH = self.root / (name + ".sqlite3")
        module.SECRETS = self.root / "synthetic-auth"
        module.SECRETS.mkdir(exist_ok=True)
        (module.SECRETS / "sentry-ser5").write_bytes(self.secret)
        module.initialize()
        return module

    def post(self, module, payload, signature=None):
        body = json.dumps(payload).encode()
        handler = object.__new__(module.Handler)
        handler.path = "/field/report"
        handler.headers = {"X-DDK-System": "sentry-ser5", "Content-Length": str(len(body)),
                           "X-DDK-Signature": signature or hmac.new(self.secret, body, hashlib.sha256).hexdigest()}
        handler.rfile = io.BytesIO(body)
        replies = []
        handler.reply = lambda status, value: replies.append((status, value))
        with patch.object(evidence, "load_policy", return_value=self.expected):
            handler.do_POST()
        return replies[0]

    def saved(self, module):
        with sqlite3.connect(module.DB_PATH) as db:
            row = db.execute("SELECT payload_json,observed_at,received_at FROM blue_field_current").fetchone()
        return row

    def test_existing_receiver_preserves_new_fields_without_schema_change(self):
        module = self.receiver("legacy_receiver")
        self.assertEqual(self.post(module, self.payload)[0], 202)
        row = self.saved(module)
        self.assertEqual(json.loads(row[0]), self.payload)
        self.assertEqual(row[1], self.payload["observed_at"])
        self.assertGreaterEqual(evidence.parsed(row[2]), evidence.parsed(row[1]))

    def test_proposed_receiver_preserves_contract_and_rejects_replay(self):
        module = self.receiver("proposed_receiver")
        self.assertEqual(self.post(module, self.payload)[0], 202)
        saved = self.saved(module)
        self.assertEqual(json.loads(saved[0]), self.payload)
        self.assertEqual(self.post(module, self.payload)[0], 409)
        older = {**self.payload, "observed_at": self.stamp(-20)}
        self.assertEqual(self.post(module, older)[0], 409)
        self.assertEqual(self.saved(module), saved)

    def test_authentication_is_required_for_both_receiver_versions(self):
        for name in ("legacy_receiver", "proposed_receiver"):
            module = self.receiver(name)
            self.assertEqual(self.post(module, self.payload, "invalid-synthetic-signature")[0], 401)
            self.assertIsNone(self.saved(module))

    def test_false_legacy_green_is_rejected_by_strict_evaluator(self):
        module = self.receiver("legacy_receiver")
        payload = copy.deepcopy(self.payload)
        for c in payload["cameras"]:
            c.pop("growing")
            c.pop("playback_verified")
        self.assertEqual(self.post(module, payload)[1]["status"], "healthy")
        self.assertEqual(evidence.evaluate(json.loads(self.saved(module)[0]), self.expected, self.now)[0], "degraded")

    def test_proposed_receiver_rejects_future_and_non_object_payload(self):
        module = self.receiver("proposed_receiver")
        self.assertEqual(self.post(module, {**self.payload, "observed_at": self.stamp(90)})[0], 400)
        self.assertEqual(self.post(module, ["synthetic"])[0], 400)
        self.assertIsNone(self.saved(module))

    def test_reporter_exports_only_evidence_and_does_not_infer_missing_proof(self):
        measurements = copy.deepcopy(self.measurements)
        measurements["private"] = "synthetic-private"
        measurements["cameras"][0]["name"] = "synthetic-private"
        measurements["cameras"][0].pop("growth_observed_at")
        measurements["cameras"][0].pop("completed_clip_at")
        payload = report(self.policy, measurements)
        self.assertNotIn("synthetic-private", json.dumps(payload))
        self.assertIsNone(payload["cameras"][0]["growing"])
        self.assertIsNone(payload["cameras"][0]["playback_verified"])
        self.assertEqual(evidence.evaluate(payload, self.expected, self.now)[0], "degraded")

    def test_reporter_requires_approved_inventory_and_real_boolean_types(self):
        with self.assertRaises(ValueError):
            report({**self.policy, "policy_status": "PROPOSED"}, self.measurements)
        with self.assertRaises(ValueError):
            report(self.policy, {**self.measurements, "agent": {"http_ok": "true"}})


if __name__ == "__main__":
    unittest.main()
