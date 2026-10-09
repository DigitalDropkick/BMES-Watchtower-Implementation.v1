import hashlib
import io
import json
import tarfile
import unittest

from recovery.deploy.stage_scoped_disabled import contents


class ScopedReleaseTests(unittest.TestCase):
    def archive(self, files=None, extra=None, mode="disabled", target="coordinator"):
        files = files or {"recovery/config/disabled.json": b'{"mode":"disabled"}',
                          "recovery/config/connection-disabled.json": b'{"mode":"disabled"}'}
        manifest = {"mode": mode, "target": target, "commit": "synthetic",
                    "files": {n: hashlib.sha256(data).hexdigest() for n, data in files.items()}}
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
            for name, data in {**files, "RELEASE.json": json.dumps(manifest).encode(), **(extra or {})}.items():
                member = tarfile.TarInfo(name)
                member.size = len(data)
                archive.addfile(member, io.BytesIO(data))
        raw = buffer.getvalue()
        return raw, hashlib.sha256(raw).hexdigest()

    def test_valid_disabled_archive(self):
        raw, digest = self.archive()
        files, manifest = contents(raw, digest, "coordinator")
        self.assertEqual(len(files), 3)
        self.assertEqual(manifest["mode"], "disabled")

    def test_wrong_hash_or_target_rejected(self):
        raw, digest = self.archive()
        for sha, target in (("0" * 64, "coordinator"), (digest, "diagnostic")):
            with self.assertRaises(ValueError):
                contents(raw, sha, target)

    def test_traversal_or_unlisted_member_rejected(self):
        for name in ("../outside", "/tmp/outside", "recovery/../../outside", "recovery/unlisted.py"):
            raw, digest = self.archive(extra={name: b"synthetic"})
            with self.assertRaises(ValueError):
                contents(raw, digest, "coordinator")

    def test_both_controller_and_connection_configs_must_be_disabled(self):
        for name in ("disabled.json", "connection-disabled.json"):
            raw, digest = self.archive(files={"recovery/config/" + name: b'{"mode":"pilot"}'})
            with self.assertRaises(ValueError):
                contents(raw, digest, "coordinator")

    def test_nonlegacy_enabled_config_is_also_rejected(self):
        raw,digest=self.archive(files={"recovery/config/disabled.json":b'{"mode":"disabled"}',
                                      "recovery/config/repair-pilot-proposed.json":b'{"mode":"pilot"}'})
        with self.assertRaises(ValueError):contents(raw,digest,"coordinator")


if __name__ == "__main__":
    unittest.main()
