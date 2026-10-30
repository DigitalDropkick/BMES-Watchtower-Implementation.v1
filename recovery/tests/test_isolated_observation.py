"""Synthetic-only isolated intake; no production receiver, key, camera or network."""
import concurrent.futures
import copy
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
import uuid

from recovery.isolated_observation import ObservationStore, canonical, sign, render_html
from recovery.tests.test_boot_inventory import BOOT, envelope, policy


class IsolatedObservationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.path = self.root / 'argus-observation.sqlite3'
        self.key = b'synthetic-only-credential-material-0000'
        self.policy = {**policy(), 'disable_file': str(self.root / 'OBSERVATION_DISABLED'),
                       'observation_issued_at': BOOT, 'observation_expires_at': BOOT + 1800,
                       'authentication_key_sha256': hashlib.sha256(self.key).hexdigest()}
        self.store = ObservationStore(self.path, self.policy, self.key, create=True)

    def tearDown(self):
        self.temp.cleanup()

    def send(self, end=40, sequence=1, *, modify=None, now=None, store=None, boot=BOOT, boot_id=None):
        kwargs = {'boot': boot}
        if boot_id: kwargs['boot_id'] = boot_id
        report = envelope(self.policy, end=end, sequence=sequence, **kwargs)['report']
        if modify: modify(report)
        raw = canonical(report)
        return (store or self.store).ingest(raw, sign(raw, self.key), now=boot + end + .25 if now is None else now)

    def qualified(self):
        self.assertTrue(self.send()['accepted'])
        result = self.send(345, 2)
        self.assertEqual(result['status'], 'qualified_sampled')
        return result

    def test_fresh_stale_fresh_survives_new_process_store_and_preserves_fractional_receipts(self):
        ready = self.qualified()
        self.assertEqual(ready['received_at'], BOOT + 345.25)
        self.assertEqual(ready['report_id'], 2)
        reopened = ObservationStore(self.path, self.policy, self.key)
        self.assertEqual(reopened.status(now=BOOT + 525)['status'], 'qualified_sampled')
        stale = reopened.status(now=BOOT + 526)
        self.assertEqual(stale['status'], 'unknown')
        self.assertTrue(all(row['status'] == 'unknown' for row in stale['current_view_measurements'].values()))
        self.assertEqual(self.send(600, 3, store=reopened)['status'], 'qualified_sampled')
        with sqlite3.connect(self.path) as db:
            state = json.loads(db.execute('SELECT value FROM state').fetchone()[0])
            self.assertEqual(state['qualification_due_at'], BOOT + 340.25)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM reports').fetchone()[0], 3)

    def test_authentication_missing_wrong_key_and_tampering_are_rejected_without_fabricated_health(self):
        raw = canonical(envelope(self.policy)['report'])
        for signature in [None, '', sign(raw, b'wrong-synthetic-credential-00000000'), '0' * 64]:
            result = self.store.ingest(raw, signature, now=BOOT + 41)
            self.assertFalse(result['accepted']); self.assertEqual(result['status'], 'unknown')
        result = self.store.ingest(raw + b' ', sign(raw, self.key), now=BOOT + 41)
        self.assertFalse(result['accepted'])
        self.assertEqual(self.store.status(now=BOOT + 41)['report_count'], 0)
        with self.assertRaisesRegex(ValueError, 'authentication_binding_mismatch'):
            ObservationStore(self.path, self.policy, b'different-credential-material-000000')

    def test_duplicate_and_out_of_order_are_durable_and_never_renew_gate(self):
        self.qualified()
        self.assertFalse(self.send(345, 2)['accepted'])
        self.assertEqual(self.store.status(now=BOOT + 347)['status'], 'unknown')
        self.assertFalse(self.send(340, 3)['accepted'])
        self.assertEqual(self.send(400, 4)['status'], 'qualified_sampled')
        with sqlite3.connect(self.path) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM reports').fetchone()[0], 3)

    def test_concurrent_duplicate_commits_only_once(self):
        report = canonical(envelope(self.policy)['report'])
        def submit(_):
            return ObservationStore(self.path, self.policy, self.key).ingest(report, sign(report, self.key), now=BOOT + 41)
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(submit, range(2)))
        self.assertEqual(sum(r['accepted'] for r in results), 1)
        self.assertEqual(self.store.status(now=BOOT + 41)['report_count'], 1)

    def test_valid_negative_or_old_optional_playback_is_retained_unknown(self):
        self.qualified()
        def negative(report):
            report['devices'][0]['views'][0].update(growth_bytes=0, media_observed_at=BOOT - 1)
        result = self.send(400, 3, modify=negative)
        self.assertTrue(result['accepted']); self.assertEqual(result['status'], 'unknown')
        self.assertTrue(result['baseline_established'])

    def test_dropouts_do_not_shrink_baseline_and_boot_audit_is_retained(self):
        self.qualified()
        missing = self.send(400, 3, modify=lambda r: r['devices'].pop())
        self.assertEqual(len(missing['differences']['missing_devices']), 1)
        fresh_boot = self.send(40, 1, boot=BOOT + 1000, boot_id=str(uuid.uuid4()))
        self.assertFalse(fresh_boot['baseline_established'])
        with sqlite3.connect(self.path) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM prior_boots').fetchone()[0], 1)
            previous = json.loads(db.execute('SELECT state FROM prior_boots').fetchone()[0])
            self.assertEqual(len(previous['baseline']), 4)
        self.assertFalse(self.send(1100, 4)['accepted'])

    def test_no_boot_capture_remains_unknown_despite_current_playable_samples(self):
        first = self.send(400)
        second = self.send(750, 2)
        self.assertEqual(first['reason'], 'no_authenticated_boot_capture')
        self.assertEqual(second['reason'], 'no_authenticated_boot_capture')
        self.assertTrue(all(v['status'] == 'sampled_recording' for v in second['current_view_measurements'].values()))
        self.assertFalse(second['baseline_established'])

    def test_state_policy_host_storage_and_actual_deployment_drift_fail_closed(self):
        self.qualified()
        for key, value in [('system', 'sentry-ser5'), ('host_sha256', 'e' * 64),
                           ('storage_sha256', 'f' * 64), ('operational_state', 'SETUP'),
                           ('observation_deployment_id', str(uuid.uuid4()))]:
            self.assertFalse(self.send(400, 3, modify=lambda r: r.update({key: value}))['accepted'])
        altered = {**self.policy, 'report_fresh_seconds': 120}
        with self.assertRaisesRegex(ValueError, 'durable_policy_drift'):
            ObservationStore(self.path, altered, self.key)

    def test_future_stale_malformed_and_secret_fields_are_never_accepted(self):
        for now in (BOOT + 39, BOOT + 221):
            self.assertFalse(self.send(now=now)['accepted'])
        for raw in (b'{"schema_version":1,"schema_version":1}', b'{"bad":NaN}', b'[]'):
            self.assertFalse(self.store.ingest(raw, sign(raw, self.key), now=BOOT + 41)['accepted'])
        self.assertFalse(self.send(modify=lambda r: r.update(password='not-a-real-secret'))['accepted'])
        self.assertEqual(self.store.status(now=BOOT + 41)['report_count'], 0)
        with sqlite3.connect(self.path) as db:
            self.assertNotIn('not-a-real-secret', repr(db.execute('SELECT * FROM audit').fetchall()))

    def test_disabled_marker_blocks_new_data_but_read_time_expiry_still_withdraws(self):
        self.qualified()
        (self.root / 'OBSERVATION_DISABLED').touch()
        self.assertEqual(self.send(400, 3)['reason'], 'observation_disabled')
        result = self.store.status(now=BOOT + 526)
        self.assertFalse(result['observation_enabled'])
        self.assertEqual(result['status'], 'unknown')

    def test_private_store_is_exclusive_no_symlinks_no_normal_db_and_no_policy_rebind(self):
        with self.assertRaises(FileExistsError):
            ObservationStore(self.path, self.policy, self.key, create=True)
        with self.assertRaisesRegex(ValueError, 'isolated_database_path_required'):
            ObservationStore(self.root / 'production.sqlite3', self.policy, self.key, create=True)
        self.path.chmod(0o644)
        with self.assertRaisesRegex(ValueError, 'unprotected_file'):
            ObservationStore(self.path, self.policy, self.key)
        self.path.chmod(0o600)
        linked = self.root / 'link'; linked.symlink_to(self.root, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, 'isolated_database_path_required'):
            ObservationStore(linked / self.path.name, self.policy, self.key)
        with tempfile.TemporaryDirectory() as other:
            target = Path(other) / self.path.name
            target.symlink_to(self.path)
            with self.assertRaisesRegex(ValueError, 'unprotected_file'):
                ObservationStore(target, {**self.policy, 'disable_file': str(Path(other) / 'OBSERVATION_DISABLED')}, self.key)

    def test_cli_status_is_an_actual_finite_display_without_credentials(self):
        self.qualified()
        policy_path = self.root / 'policy.json'; policy_path.write_bytes(canonical(self.policy)); policy_path.chmod(0o600)
        result = subprocess.run([sys.executable, '-B', '-m', 'recovery.isolated_observation', 'status',
                                 '--database', str(self.path), '--policy', str(policy_path)],
                                capture_output=True, text=True, timeout=5, check=True)
        rendered = json.loads(result.stdout)
        self.assertTrue(rendered['isolated'])
        self.assertEqual(rendered['report_count'], 2)
        self.assertNotIn(self.key.decode(), result.stdout)

    def test_absolute_lease_expires_without_new_reports_or_automatic_renewal(self):
        self.qualified()
        result = self.send(1800, 3)
        self.assertEqual(result['reason'], 'observation_lease_inactive')
        reopened = ObservationStore(self.path, self.policy, self.key)
        self.assertFalse(reopened.status(now=BOOT + 1800)['observation_enabled'])
        self.assertEqual(reopened.status(now=BOOT + 1800)['status'], 'unknown')
        for changed in ({'observation_expires_at': BOOT + 1801}, {'observation_issued_at': None}):
            with self.assertRaisesRegex(ValueError, 'explicit_finite_observation_lease_required'):
                ObservationStore(self.path, {**self.policy, **changed}, self.key)

    def test_local_html_marks_expiry_and_escapes_untrusted_display_values(self):
        self.qualified()
        result = self.store.status(now=BOOT + 346)
        result['reason'] = '<script>unsafe</script>'
        rendered = render_html(result)
        self.assertIn('&lt;script&gt;unsafe&lt;/script&gt;', rendered)
        self.assertNotIn('<script>unsafe</script>', rendered)
        self.assertIn('Date.now()/1000>expiry', rendered)
        self.assertIn('Missing authentic boot-window evidence remains unknown', rendered)
        self.assertNotIn(self.key.decode(), rendered)
        self.assertIn('SYNTHETIC DEMO', rendered)


if __name__ == '__main__':
    unittest.main()
