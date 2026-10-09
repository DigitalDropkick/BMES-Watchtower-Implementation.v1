import hashlib
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import Mock, patch

from recovery.core import Engine
from recovery.deploy.install_disabled import install
from recovery.worker import execute
from test_core import policy


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.dest = self.home / "bmes-recovery-disabled-test"
        self.archive = self.home / "release.tar.gz"
        self.contents = {"recovery/config/worker-disabled.json": b'{"mode":"disabled"}',
                         "recovery/worker.py": b'# synthetic fixture; never executed\n'}
        patcher = patch("recovery.deploy.install_disabled.pwd.getpwuid", return_value=Mock(pw_dir=str(self.home)))
        patcher.start()
        self.addCleanup(patcher.stop)

    def build(self, extra=None, bad_hash=False):
        contents = dict(self.contents)
        files = {n: hashlib.sha256(b).hexdigest() for n, b in contents.items()}
        if bad_hash:
            files["recovery/worker.py"] = "0" * 64
        contents["RELEASE.json"] = json.dumps({"commit": "synthetic", "mode": "disabled", "files": files}).encode()
        if extra:
            contents.update(extra)
        with tarfile.open(self.archive, "w:gz") as tar:
            for name, data in contents.items():
                info = tarfile.TarInfo(name)
                info.size = len(data)
                tar.addfile(info, io.BytesIO(data))
        return hashlib.sha256(self.archive.read_bytes()).hexdigest()

    def test_disabled_release_installs_only_new_files_and_marker(self):
        result = install(self.archive, self.build(), self.dest)
        self.assertEqual(result["mode"], "disabled")
        self.assertTrue((self.dest / "DISABLED").exists())
        self.assertFalse((self.dest / "recovery.sqlite3").exists())
        self.assertEqual(self.dest.stat().st_mode & 0o777, 0o700)

    def test_existing_directory_never_overwritten(self):
        digest = self.build()
        self.dest.mkdir()
        marker = self.dest / "existing.txt"
        marker.write_text("preserve me")
        with self.assertRaises(ValueError):
            install(self.archive, digest, self.dest)
        self.assertEqual(marker.read_text(), "preserve me")

    def test_hash_or_manifest_failure_does_not_create_destination(self):
        for bad_hash in (False, True):
            digest = self.build(bad_hash=bad_hash)
            with self.assertRaises(ValueError):
                install(self.archive, digest if bad_hash else "0" * 64, self.dest)
            self.assertFalse(self.dest.exists())

    def test_path_traversal_absolute_or_unlisted_member_is_rejected(self):
        for name in ("../outside", "/tmp/outside", "recovery/../../outside", "recovery/unlisted.py"):
            digest = self.build(extra={name: b"bad"})
            with self.assertRaises(ValueError):
                install(self.archive, digest, self.dest)
            self.assertFalse(self.dest.exists())

    def test_enabled_config_rejected_before_writes(self):
        self.contents["recovery/config/worker-disabled.json"] = b'{"mode":"pilot"}'
        digest = self.build()
        with self.assertRaises(ValueError):
            install(self.archive, digest, self.dest)
        self.assertFalse(self.dest.exists())

    def test_additional_observation_and_pilot_configs_cannot_hide_an_enabled_mode(self):
        for name in ("collector-disabled.json", "normal-evidence-disabled.json", "repair-pilot-proposed.json"):
            with self.subTest(name=name):
                key="recovery/config/"+name
                self.contents[key]=b'{"mode":"observe"}'
                digest=self.build()
                with self.assertRaises(ValueError):install(self.archive,digest,self.dest)
                self.assertFalse(self.dest.exists())
                del self.contents[key]

    def test_destination_must_be_scoped_to_new_home_release(self):
        digest = self.build()
        for path in (self.home / "existing-project", self.home / "nested/bmes-recovery-disabled-test", Path("/opt/bmes-recovery-disabled-test")):
            with self.assertRaises(ValueError):
                install(self.archive, digest, path)

    def test_release_marker_overrides_runtime_enabled_config_without_state_io(self):
        marker = self.home / "DISABLED"
        marker.touch()
        state = self.home / "absent"
        with patch("recovery.core.RELEASE_DISABLED", marker):
            engine = Engine(state, policy())
            engine.sweep()
            self.assertFalse(engine.enabled)
        with patch("recovery.worker.RELEASE_DISABLED", marker):
            runner = Mock()
            self.assertEqual(execute({}, {"mode": "pilot"}, state, runner=runner)["outcome"], "disabled")
            runner.assert_not_called()
        self.assertFalse(state.exists())


if __name__ == "__main__":
    unittest.main()
