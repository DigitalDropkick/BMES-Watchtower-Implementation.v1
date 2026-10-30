"""Synthetic archive/filesystem tests; no host installation or model calls."""
import hashlib
import io
import json
import os
from pathlib import Path
import tarfile
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from recovery.deploy import stage_diagnostic as installer
from recovery.diagnostic_hosts import host_profile


COMMIT = 'a' * 40


def payloads():
    files = {name: b'# synthetic fixture\n' for name in installer.SOURCE_FILES}
    for name in files:
        if name.endswith('.json'):
            config = {'mode': 'disabled', 'approval': False, 'policy_status': 'PROPOSED'}
            if name.endswith('/diagnostic-disabled.json') or name.endswith('/argus-diagnostic-disabled.json'):
                system = 'argus-ser5' if '/argus-' in name else 'sentry-ser5'
                h = installer.host_profile(system)
                config.update(system=system, package_root=h['package_root'], gateway_config=h['gateway_config'])
            files[name] = json.dumps(config).encode()
    return files


def archive(files=None, extra=(), manifest_change=None):
    files = payloads() if files is None else files
    manifest = {'target': 'diagnostic', 'mode': 'disabled', 'commit': COMMIT,
                'files': {name: hashlib.sha256(raw).hexdigest() for name, raw in files.items()}}
    if manifest_change:
        manifest_change(manifest)
    output = io.BytesIO()
    with tarfile.open(fileobj=output, mode='w:gz') as tar:
        for name, data in [*files.items(), ('RELEASE.json', json.dumps(manifest).encode())]:
            member = tarfile.TarInfo(name)
            member.size = len(data)
            tar.addfile(member, io.BytesIO(data))
        for name, kind in extra:
            member = tarfile.TarInfo(name)
            member.type = kind
            member.linkname = '/outside' if kind in (tarfile.SYMTYPE, tarfile.LNKTYPE) else ''
            member.size = 0
            tar.addfile(member, io.BytesIO())
    raw = output.getvalue()
    return raw, hashlib.sha256(raw).hexdigest()


class ArchiveTests(unittest.TestCase):
    def test_complete_diagnostic_only_disabled_archive(self):
        raw, digest = archive()
        files, manifest = installer.validate_archive(raw, digest, COMMIT)
        self.assertEqual(set(files), installer.SOURCE_FILES | {'RELEASE.json'})
        self.assertEqual(manifest['commit'], COMMIT)
        self.assertEqual(len(installer.SOURCE_FILES), 29)
        self.assertIn('recovery/diagnostic_catalog_preflight.mjs', files)
        self.assertIn('recovery/config/openclaw-2026.10.1-catalog-contract.json', files)

    def test_archive_and_source_hash_and_commit_target_rejections(self):
        raw, digest = archive()
        for sha, commit in [('0' * 64, COMMIT), (digest, 'b' * 40), (digest, '../candidate')]:
            with self.subTest(sha=sha[:4], commit=commit[:4]), self.assertRaises(ValueError):
                installer.validate_archive(raw, sha, commit)
        for mutation in [lambda m: m.update(target='repair-pilot'), lambda m: m.update(mode='pilot'),
                         lambda m: m['files'].update({'recovery/diagnostic_worker.py': '0' * 64})]:
            raw, digest = archive(manifest_change=mutation)
            with self.assertRaises(ValueError):
                installer.validate_archive(raw, digest, COMMIT)

    def test_traversal_symlink_hardlink_duplicate_and_unlisted_rejected(self):
        cases = [('../outside', tarfile.REGTYPE), ('/tmp/outside', tarfile.REGTYPE),
                 ('recovery/../outside', tarfile.REGTYPE), ('recovery/diagnostic_worker.py', tarfile.REGTYPE),
                 ('recovery/extra.py', tarfile.REGTYPE), ('recovery/diagnostic_worker.py', tarfile.SYMTYPE),
                 ('recovery/diagnostic_worker.py', tarfile.LNKTYPE)]
        for member in cases:
            with self.subTest(member=member):
                raw, digest = archive(extra=[member])
                with self.assertRaises(ValueError):
                    installer.validate_archive(raw, digest, COMMIT)

    def test_disabled_archive_cannot_carry_live_configuration_or_credentials(self):
        changes = [{'mode': 'pilot'}, {'approval': True}, {'policy_status': 'APPROVED'},
                   {'binding_file': '/host/actual-binding.json'}, {'session_id': 'live-session'},
                   {'credential_sha256': 'a' * 64}, {'notification_routes': ['owner']},
                   {'allowed_actions': ['start']}, {'auth': {'key': 'synthetic-secret-only'}}]
        for change in changes:
            with self.subTest(change=change):
                files = payloads()
                name = 'recovery/config/argus-diagnostic-disabled.json'
                config = json.loads(files[name]); config.update(change); files[name] = json.dumps(config).encode()
                raw, digest = archive(files)
                with self.assertRaises(ValueError):
                    installer.validate_archive(raw, digest, COMMIT)

    def test_missing_source_and_oversized_member_rejected(self):
        files = payloads(); files.pop('recovery/diagnostic_hosts.py')
        raw, digest = archive(files)
        with self.assertRaises(ValueError):
            installer.validate_archive(raw, digest, COMMIT)
        raw = b'x' * (installer.MAX_ARCHIVE + 1)
        with self.assertRaises(ValueError):
            installer.validate_archive(raw, hashlib.sha256(raw).hexdigest(), COMMIT)
        files = payloads(); files['recovery/diagnostic_worker.py'] = b'x' * 1_000_001
        raw, digest = archive(files)
        with self.assertRaises(ValueError):
            installer.validate_archive(raw, digest, COMMIT)

    def test_duplicate_json_keys_rejected(self):
        files = payloads()
        files['recovery/config/diagnostic-binding-proposed.json'] = b'{"approval":true,"approval":false}'
        raw, digest = archive(files)
        with self.assertRaises(ValueError):
            installer.validate_archive(raw, digest, COMMIT)


class InstallationTests(unittest.TestCase):
    def setUp(self):
        # A private local fixture below HOME avoids weakening production ancestor checks.
        self.tmp = tempfile.TemporaryDirectory(prefix='.bmes-stage-fixture-', dir=Path.home())
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name)
        self.profile = {**host_profile('argus-ser5'), 'home': str(self.home),
                        'diagnostic_parent': str(self.home / 'diagnostic-candidates'),
                        'package_root': str(self.home / '.npm-global/lib/node_modules/openclaw'),
                        'gateway_config': str(self.home / '.openclaw/openclaw.json')}
        def selected(system):
            return self.profile if system == 'argus-ser5' else host_profile(system)
        for patcher in [patch.object(installer, 'host_profile', side_effect=selected),
                        patch.object(installer.os, 'geteuid', return_value=0),
                        patch.object(installer.socket, 'gethostname', return_value=self.profile['hostname']),
                        patch.object(installer.pwd, 'getpwnam', return_value=SimpleNamespace(
                            pw_uid=1000, pw_gid=os.getgid(), pw_dir=str(self.home)))]:
            patcher.start(); self.addCleanup(patcher.stop)
        self.chown = patch.object(installer.os, 'chown').start()
        patch.object(installer.os, 'fchown').start()
        self.addCleanup(patch.stopall)
        self.raw, self.digest = archive()
        self.path = self.home / 'candidate.tar.gz'; self.path.write_bytes(self.raw)
        self.target = Path(self.profile['diagnostic_parent']) / COMMIT

    def install(self, **kwargs):
        return installer.stage(self.path, kwargs.pop('sha256', self.digest), 'argus-ser5', COMMIT, **kwargs)

    def test_disabled_install_hashes_permissions_and_no_overwrite(self):
        result = self.install()
        self.assertEqual(result['mode'], 'disabled')
        self.assertEqual(result['system'], 'argus-ser5')
        self.assertFalse(result['credentials_created']); self.assertFalse(result['allowances_created'])
        self.assertFalse(result['services_changed'])
        self.assertEqual(set(result['source_hashes']), installer.SOURCE_FILES)
        for name in result['stop_markers']:
            self.assertTrue((self.target / name).is_file())
        self.assertEqual((self.target / 'diagnostic-state').stat().st_mode & 0o777, 0o700)
        self.assertEqual((self.target / 'catalog-state').stat().st_mode & 0o777, 0o700)
        self.assertEqual(list((self.target / 'catalog-state').iterdir()), [])
        self.assertEqual((self.target / 'maintenance').stat().st_mode & 0o777, 0o750)
        self.assertEqual(json.loads((self.target / 'diagnostic.json').read_bytes())['system'], 'argus-ser5')
        self.assertTrue(all(not (self.target / name).stat().st_mode & 0o022 for name in installer.SOURCE_FILES))
        self.chown.assert_any_call(self.target, 0, os.getgid())
        self.chown.assert_any_call(self.target / 'diagnostic-state', 1000, os.getgid())
        self.chown.assert_any_call(self.target / 'catalog-state', 1000, os.getgid())
        before = (self.target / 'INSTALLATION.json').read_bytes()
        with self.assertRaisesRegex(ValueError, 'already_present'):
            self.install()
        self.assertEqual((self.target / 'INSTALLATION.json').read_bytes(), before)

    def test_failed_archive_validation_has_no_installation_side_effects(self):
        with self.assertRaises(ValueError):
            self.install(sha256='0' * 64)
        self.assertFalse(self.target.parent.exists())
        self.chown.assert_not_called()

    def test_wrong_host_account_privilege_or_destination_rejected_before_writes(self):
        for patcher in [patch.object(installer.socket, 'gethostname', return_value='other-host'),
                        patch.object(installer.os, 'geteuid', return_value=1000),
                        patch.object(installer.pwd, 'getpwnam', return_value=SimpleNamespace(
                            pw_uid=1001, pw_gid=1001, pw_dir=str(self.home)))]:
            with patcher, self.assertRaises(ValueError):
                self.install()
        with self.assertRaises(ValueError):
            self.install(destination=str(self.home / 'wrong-root'))
        self.assertFalse(self.target.parent.exists())

    def test_symlink_parent_archive_and_existing_symlink_target_rejected(self):
        self.target.parent.symlink_to(self.home, target_is_directory=True)
        with self.assertRaises(ValueError):
            self.install()
        self.target.parent.unlink()
        real = self.home / 'real.tar.gz'; self.path.rename(real); self.path.symlink_to(real)
        with self.assertRaises(ValueError):
            self.install()
        self.path.unlink(); real.rename(self.path)
        self.target.parent.mkdir(); self.target.symlink_to(self.home / 'absent')
        with self.assertRaisesRegex(ValueError, 'already_present'):
            self.install()

    def test_partial_write_failure_leaves_root_disabled_without_automatic_retry(self):
        actual_write = installer._write
        def fail_source(path, *args, **kwargs):
            if path.name == 'RELEASE.json':
                raise OSError('synthetic disk failure')
            return actual_write(path, *args, **kwargs)
        with patch.object(installer, '_write', side_effect=fail_source), self.assertRaises(OSError):
            self.install()
        self.assertTrue((self.target / 'DISABLED').is_file())
        self.assertTrue((self.target / 'diagnostic-state/DISABLED').is_file())
        with self.assertRaisesRegex(ValueError, 'already_present'):
            self.install()

    def test_nonregular_archive_and_writable_parent_are_rejected(self):
        self.path.unlink(); os.mkfifo(self.path)
        with self.assertRaisesRegex(ValueError, 'invalid_archive_file'):
            self.install()
        self.assertFalse(self.target.parent.exists())
        self.path.unlink(); self.path.write_bytes(self.raw)
        self.target.parent.mkdir(); self.target.parent.chmod(0o777)
        with self.assertRaisesRegex(ValueError, 'unprotected_installation_ancestor'):
            self.install()
        self.assertFalse(self.target.exists())


if __name__ == '__main__':
    unittest.main()
