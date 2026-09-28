import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from recovery.deploy.connection_pilot import window, DIGEST, SESSION


class WindowTests(unittest.TestCase):
    def fixture(self, root, sentry):
        release = root if sentry else root / "current"
        release.mkdir(exist_ok=True)
        state = root / ("state" if sentry else "connection-test-state")
        state.mkdir()
        (release / "DISABLED").touch()
        for name in ("DISABLED", "PAUSE_REPAIRS"):
            (state / name).touch()
        (release / "source").write_bytes(b"synthetic")
        (release / "RELEASE.json").write_text(json.dumps({
            "commit": "d5b84d43bc1f699aeae10e7238123771d311f839",
            "files": {"source": hashlib.sha256(b"synthetic").hexdigest()}}))
        config = root / ("config.json" if sentry else "connection-test.json")
        config.write_text(json.dumps({"mode": "disabled", "preserved": "existing-value"}))
        return release, state, config

    def test_normal_and_exception_paths_disable_both_roles(self):
        for sentry in (False, True):
            for fail in (False, True):
                with self.subTest(sentry=sentry, fail=fail), tempfile.TemporaryDirectory() as tmp:
                    root = Path(tmp)
                    release, state, config = self.fixture(root, sentry)
                    try:
                        with window(root, sentry):
                            active = json.loads(config.read_text())
                            self.assertEqual(active["controller_policy"], DIGEST)
                            self.assertEqual(active["session_id"], SESSION)
                            self.assertEqual(active["allowed_actions"], [])
                            self.assertFalse((release / "DISABLED").exists())
                            if fail:
                                raise TimeoutError("synthetic transport failure")
                    except TimeoutError:
                        pass
                    after = json.loads(config.read_text())
                    self.assertEqual(after["mode"], "disabled")
                    self.assertEqual(after["preserved"], "existing-value")
                    self.assertFalse(after["connection_test_approved"])
                    self.assertFalse(after["approval"])
                    self.assertTrue((state / "DISABLED").exists())
                    self.assertTrue((release / "DISABLED").exists())

    def test_interrupted_connection_disables_and_preserves_reservation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            release, state, config = self.fixture(root, False)
            with self.assertRaises(SystemExit):
                with window(root, False):
                    (state / "invocation.json").write_text("synthetic-reservation")
                    raise SystemExit("disconnect")
            self.assertTrue((release / "DISABLED").exists())
            self.assertEqual((state / "invocation.json").read_text(), "synthetic-reservation")
            with self.assertRaises(ValueError):
                with window(root, False):
                    self.fail("budget must not reset")

    def test_source_drift_never_enables(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            release, state, config = self.fixture(root, True)
            (release / "source").write_bytes(b"changed")
            with self.assertRaises(ValueError):
                with window(root, True):
                    self.fail("must remain disabled")
            self.assertTrue((release / "DISABLED").exists())
            self.assertEqual(json.loads(config.read_text())["mode"], "disabled")


if __name__ == "__main__":
    unittest.main()
