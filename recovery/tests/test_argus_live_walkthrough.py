"""Actual glue/SQLite/HMAC with synthetic host data and finite simulated clocks."""
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock
import uuid

from recovery import argus_live_walkthrough as walkthrough
from recovery.isolated_observation import ObservationStore
from recovery.tests.test_argus_observation_adapter import collector_fixture, stamp
from recovery.tests.test_boot_inventory import BOOT, opaque


class Clock:
    def __init__(self):
        self.value = BOOT + 1000.125
        self.sleeps = []

    def now(self):
        return self.value

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.value += seconds


class FakeTrial:
    """No network, services, camera API or production filesystem access."""
    def __init__(self, clock):
        self.clock = clock
        self.prepared = self.closed = 0
        self.calls = []
        self.fail_number = None
        self.failure = RuntimeError('synthetic secret must not appear')
        self.unknown_all = False
        self.rollovers = 1
        self.drift_number = None
        self.elapsed = 35
        self.receipt_delay = .375
        self.close_unknown = False
        self.target_delay = 0

    def prepare(self, directory, *, clock):
        self.prepared += 1
        directory.mkdir(mode=0o700)
        p, report = collector_fixture()
        self.lease = {'identifier': uuid.uuid4().hex, 'issued_at': clock(), 'expires_at': clock() + 1800,
                      'maximum_collections': 2, 'source_sha256': {'collector': opaque('source')},
                      'collector_policy_sha256': p['collector_policy_sha256'],
                      'operational_state': {'state': 'DEPLOYED', 'changed_at': p['operational_state_changed_at']},
                      'collector_policy': {'operational_binding_sha256': p['operational_binding_sha256'],
                                           'instance': report['instance']},
                      'preflight': {'inventory': report['inventory'], 'host_sha256': p['host_sha256']}}
        walkthrough.write_json(directory / 'LEASE.json', self.lease)
        return self.lease

    def rollover_start(self, lease, now):
        return now + self.target_delay

    def collect_once(self, directory, number, *, clock, on_receipt):
        self.calls.append(number)
        if number == self.fail_number:
            raise self.failure
        self.clock.sleep(self.elapsed)
        _, report = collector_fixture(end=clock() - BOOT)
        for row in report['views']:
            row['rollovers'] = self.rollovers
            row['sample']['recording_started_at'] = stamp(clock() - 100)
            row['sample']['sample_offset_seconds'] = 2
        # Keep one genuine negative view in every valid accepted window.
        report['views'][-1].update(growth_bytes=0, sample=None, recording_now=False)
        if self.unknown_all:
            for row in report['views']:
                row.update(growth_bytes=0, sample=None, recording_now=False)
        if number == self.drift_number:
            report['policy_sha256'] = 'f' * 64
        result = {'measurement': report, 'preservation_matched': True,
                  'accounting': {'accounting_complete': True, 'caps_verified': True,
                                 'resources': {'CPUUsageNSec': '1000000000', 'MemoryPeak': '99999',
                                               'NOT_ALLOWED_PATH': '/private/no-export'}},
                  'audit_directory': '/private/no-export'}
        ssh_time = clock()
        self.clock.sleep(self.receipt_delay)
        on_receipt(result, ssh_time)
        return result

    def close(self, directory, *, clock):
        self.closed += 1
        walkthrough.write_json(directory / 'OBSERVATION_DISABLED', {'at': clock()})
        return {'disabled': None, 'reason': 'remote_cleanup_unconfirmed'} if self.close_unknown else {'disabled': True}


class LiveWalkthroughTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.directory = self.root / 'private-run'
        self.export = self.root / 'redacted-export'
        self.clock = Clock()
        self.trial = FakeTrial(self.clock)
        self.events = []

    def tearDown(self):
        self.temp.cleanup()

    def run_case(self, **kwargs):
        # Real store default time, rather than passing fake `now` through glue.
        with mock.patch('recovery.isolated_observation.time.time', self.clock.now):
            return walkthrough.run(self.directory, export_directory=self.export,
                trial_api=self.trial, clock=self.clock.now, monotonic=self.clock.now,
                sleep=self.clock.sleep, emit=self.events.append, **kwargs)

    def test_actual_glue_fresh_stale_fresh_uses_default_receipt_time_and_closes(self):
        calls = []
        original = ObservationStore.ingest
        def observe(store, *args, **kwargs):
            calls.append(kwargs.copy())
            return original(store, *args, **kwargs)
        with mock.patch.object(ObservationStore, 'ingest', observe):
            result = self.run_case()
        self.assertEqual(result['outcome'], 'PASS')
        self.assertEqual(calls, [{}, {}])
        self.assertEqual(self.trial.calls, [1, 2]); self.assertEqual(self.trial.prepared, 1)
        self.assertEqual(self.trial.closed, 1)
        self.assertTrue(result['checks']['real_time_expiry_observed'])
        self.assertEqual(len(result['checks']['fresh_stale_fresh_views']), 5)
        self.assertFalse(result['checks']['boot_baseline_established'])
        self.assertEqual(result['checks']['overall_sampled_status'], 'unknown')
        self.assertFalse(result['snapshots']['final']['observation_enabled'])
        self.assertTrue((self.directory / 'intake/OBSERVATION_DISABLED').exists())
        self.assertLessEqual(max(self.clock.sleeps), 35)
        receipt = json.loads((self.export / 'fresh-receipt.json').read_text())
        self.assertEqual(receipt['received_at'] - receipt['ssh_received_at'], .375)
        self.assertGreater(receipt['received_at'], receipt['observed_at'])
        self.assertTrue(all(r['status'] == 'unknown' for r in result['snapshots']['stale']['current_view_measurements'].values()))
        self.assertTrue(any(r['status'] == 'unknown' for r in result['snapshots']['resumed']['current_view_measurements'].values()))

    def test_export_has_no_key_policy_database_or_raw_host_paths(self):
        self.run_case()
        key = (self.directory / 'intake/local-hmac.key').read_bytes()
        policy = json.loads((self.directory / 'intake/policy.json').read_text())
        combined = b'\n'.join(p.read_bytes() for p in self.export.iterdir())
        for forbidden in (key, key.hex().encode(), hashlib.sha256(key).hexdigest().encode(),
                          policy['collector_policy_sha256'].encode(), b'/private/no-export',
                          b'authentication_key_sha256', b'local-hmac.key'):
            self.assertNotIn(forbidden, combined)
        self.assertFalse(any(p.suffix in ('.sqlite3', '.key') for p in self.export.iterdir()))
        self.assertEqual((self.directory / 'intake/local-hmac.key').stat().st_mode & 0o777, 0o600)
        self.assertEqual((self.directory / 'intake').stat().st_mode & 0o777, 0o700)

    def test_valid_negative_reports_are_accepted_but_cannot_claim_transition(self):
        self.trial.unknown_all = True
        result = self.run_case()
        self.assertEqual(result['outcome'], 'PARTIAL')
        self.assertTrue(result['checks']['two_authenticated_local_receipts'])
        self.assertEqual(result['checks']['fresh_stale_fresh_views'], [])
        self.assertFalse(result['checks']['boot_baseline_established'])

    def test_missing_natural_rollover_is_explicitly_partial(self):
        self.trial.rollovers = 0
        result = self.run_case()
        self.assertEqual(result['outcome'], 'PARTIAL')
        self.assertFalse(result['checks']['natural_rollover_observed'])

    def test_interrupted_collection_closes_without_retry_or_error_leak(self):
        for failure in (InterruptedError('secret-do-not-export'), RuntimeError('secret-do-not-export')):
            with self.subTest(failure=type(failure).__name__):
                self.directory = self.root / uuid.uuid4().hex
                self.export = self.root / uuid.uuid4().hex
                self.trial = FakeTrial(self.clock)
                self.trial.fail_number = 1; self.trial.failure = failure
                result = self.run_case()
                self.assertEqual(result['outcome'], 'FAIL')
                self.assertEqual(self.trial.calls, [1]); self.assertEqual(self.trial.closed, 1)
                self.assertFalse(result['snapshots']['final']['observation_enabled'])
                self.assertNotIn('secret-do-not-export', json.dumps(result))

    def test_changed_binding_rejected_before_intake_and_second_run_not_started(self):
        self.trial.drift_number = 1
        result = self.run_case()
        self.assertEqual(result['outcome'], 'FAIL')
        self.assertEqual(result['snapshots']['final']['report_count'], 0)
        self.assertEqual(self.trial.calls, [1]); self.assertEqual(self.trial.closed, 1)

    def test_stale_collected_result_is_retained_rejected_without_backdating(self):
        self.trial.receipt_delay = 181
        result = self.run_case()
        self.assertEqual(result['outcome'], 'FAIL')
        self.assertFalse(result['receipts'][0]['accepted'])
        self.assertEqual(self.trial.calls, [1])
        self.assertTrue((self.directory / 'intake/receipt-fresh.json').exists())

    def test_lease_headroom_stops_wait_and_still_closes(self):
        self.trial.target_delay = 1750
        result = self.run_case()
        self.assertEqual(result['outcome'], 'FAIL')
        self.assertEqual(self.trial.calls, [])
        self.assertEqual(self.trial.closed, 1)
        self.assertLess(self.clock.now(), self.trial.lease['expires_at'])

    def test_cleanup_unknown_is_not_a_success(self):
        self.trial.close_unknown = True
        result = self.run_case()
        self.assertEqual(result['outcome'], 'PARTIAL')
        self.assertFalse(result['checks']['remote_collection_disabled'])
        self.assertTrue(result['checks']['local_intake_disabled'])

    def test_cli_without_explicit_finite_scope_does_not_create_or_contact_anything(self):
        parent = self.root / 'not-created'
        with mock.patch('sys.argv', ['walkthrough', '--private-parent', str(parent)]), \
                mock.patch('sys.stderr', io.StringIO()), \
                mock.patch.object(walkthrough.trial, 'prepare') as prepare:
            with self.assertRaises(SystemExit) as failure:
                walkthrough.main()
        self.assertEqual(failure.exception.code, 2)
        self.assertFalse(parent.exists()); prepare.assert_not_called()

    def test_old_directory_cannot_be_resumed(self):
        self.run_case()
        with self.assertRaisesRegex(ValueError, 'new_absolute_private_run_required'):
            self.run_case()
        self.assertEqual(self.trial.prepared, 1)

    def test_final_status_failure_retains_fixed_result_after_remote_cleanup(self):
        original = ObservationStore.status
        def fail_final(store, *args, **kwargs):
            if store.marker.exists():
                raise ValueError('private-value-do-not-export')
            return original(store, *args, **kwargs)
        with mock.patch.object(ObservationStore, 'status', fail_final):
            result = self.run_case()
        self.assertEqual(self.trial.closed, 1)
        self.assertEqual(result['failure_class'], 'FinalExportFailed')
        self.assertEqual(result['outcome'], 'FAIL')
        self.assertTrue((self.export / 'EXECUTION-RESULT.json').exists())
        self.assertNotIn('private-value-do-not-export', json.dumps(result))

    def test_local_disable_write_failure_does_not_skip_remote_cleanup(self):
        original = walkthrough.write_json
        def fail_marker(path, value):
            if path == self.directory / 'intake/OBSERVATION_DISABLED':
                raise OSError('synthetic write failure')
            return original(path, value)
        with mock.patch.object(walkthrough, 'write_json', fail_marker):
            result = self.run_case()
        self.assertEqual(self.trial.closed, 1)
        self.assertEqual(result['outcome'], 'FAIL')
        self.assertFalse(result['checks']['local_intake_disabled'])


if __name__ == '__main__':
    unittest.main()
