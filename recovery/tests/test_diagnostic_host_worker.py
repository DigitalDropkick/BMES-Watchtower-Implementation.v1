"""Synthetic host-isolation tests through the actual diagnostic worker and smoke."""
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
import uuid
from unittest.mock import Mock, patch

from recovery.diagnostic_contract import canonical, identity, validate_job
from recovery.diagnostic_hosts import host_profile
from recovery.diagnostic_smoke import job_for, run as smoke
from recovery.diagnostic_worker import execute, main as worker_main


class HostWorkerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.state = Path(self.temp.name)/'state'
        self.now = 1000.
        self.config = self.configuration('argus-ser5')
        self.checked = self.binding(self.config)
        self.check = Mock(return_value=self.checked)
        self.job = job_for(self.config, self.now)
        self.records = []

    def configuration(self, system):
        host = host_profile(system)
        config = json.loads(Path('recovery/config/diagnostic-smoke-disabled.json').read_bytes())
        config.update(system=system, package_root=host['package_root'], gateway_config=host['gateway_config'],
                      mode='pilot', approval=True, tool_free_session_approved=True, smoke_approved=True,
                      smoke_approval_expires=1200., connection_test_approved=True, deployment=str(uuid.uuid4()),
                      controller_policy='synthetic-host-policy', session_id=str(uuid.uuid4()),
                      binding_file='/synthetic/binding.json', binding_sha256='a'*64)
        return config

    @staticmethod
    def binding(config):
        return dict(valid=True, system=config['system'], session_id=config['session_id'],
                    binding_sha256=config['binding_sha256'])

    def transport(self, argv, raw, timeout, emit):
        envelope = json.loads(raw)
        job = envelope['job']
        self.assertEqual(envelope['config']['system'], job['system'])
        self.assertTrue(argv[1].endswith('/openclaw_bound_gateway.mjs'))
        self.assertEqual(timeout, 60)
        emit(canonical({'type': 'accepted', **identity(job)}))
        emit(canonical({'type': 'result', 'result': dict(
            schema=1, **identity(job), classification='connection_test', proposed_action=None,
            evidence=[{k: job['snapshot'][k] for k in ('ref', 'digest', 'observed_at')}])}))
        return 0

    def call(self, transport=None):
        return execute(self.job, self.config, self.state, self.records.append,
                       transport or self.transport, lambda: self.now, binding_check=self.check)

    def test_argus_job_is_explicit_and_cannot_claim_recording(self):
        self.assertEqual(self.job['system'], 'argus-ser5')
        self.assertEqual(self.job['snapshot']['camera_count'], 0)
        self.assertEqual(self.job['snapshot']['health'], 'unknown')
        validate_job(self.job, self.config, self.now)
        self.assertEqual(self.call(), 'success')

    def test_cross_host_job_or_missing_configuration_identity_never_creates_state(self):
        transport = Mock()
        self.job['system'] = 'sentry-ser5'
        self.assertEqual(self.call(transport), 'unknown')
        self.assertFalse(self.state.exists())
        self.config.pop('system')
        self.assertEqual(self.call(transport), 'blocked')
        transport.assert_not_called()

    def test_wrong_or_unstated_binding_host_is_blocked_before_reservation(self):
        for system in ('sentry-ser5', 'ranger-ser5', None):
            with self.subTest(system=system):
                checked = dict(self.checked)
                if system is None:
                    checked.pop('system')
                else:
                    checked['system'] = system
                self.check.return_value = checked
                transport = Mock()
                self.assertEqual(self.call(transport), 'blocked')
                self.assertFalse(self.state.exists())
                transport.assert_not_called()

    def test_argus_cannot_use_sentry_paths_legacy_runtime_or_maintenance_exception(self):
        sentry = host_profile('sentry-ser5')
        for key, value in [('package_root', sentry['package_root']),
                           ('gateway_config', sentry['gateway_config']),
                           ('package_version', '2026.9.3'), ('owner_maintenance', True),
                           ('controlled_pilot', True)]:
            with self.subTest(key=key):
                original = self.config
                self.config = {**original, key: value}
                transport = Mock()
                self.assertEqual(self.call(transport), 'blocked')
                self.assertFalse(self.state.exists())
                transport.assert_not_called()
                self.config = original

    def test_completed_ledger_cannot_grant_another_host_an_allowance(self):
        transport = Mock(side_effect=self.transport)
        self.assertEqual(self.call(transport), 'success')
        before = (self.state/'diagnostics.sqlite3').read_bytes()
        self.config = self.configuration('sentry-ser5')
        self.check.return_value = self.binding(self.config)
        self.job = job_for(self.config, self.now)
        self.assertEqual(self.call(transport), 'blocked')
        self.assertEqual(transport.call_count, 1)
        self.assertEqual((self.state/'diagnostics.sqlite3').read_bytes(), before)

    def test_unknown_execution_is_not_repeated_after_restart(self):
        transport = Mock(side_effect=TimeoutError())
        self.assertEqual(self.call(transport), 'unknown')
        self.assertEqual(self.call(transport), 'unknown')
        self.job = job_for(self.config, self.now)
        self.assertEqual(self.call(transport), 'blocked')
        self.assertEqual(transport.call_count, 1)

    def test_new_smoke_constructs_argus_job_without_legacy_helper(self):
        def actual_worker(job, config, state, emit, clock):
            return execute(job, config, state, emit, self.transport, clock, binding_check=self.check)
        with patch('recovery.connection_test.job_for', side_effect=AssertionError('legacy helper called')):
            result = smoke(self.config, self.state, worker=actual_worker, clock=lambda: self.now)
        self.assertEqual(result['status'], 'success')
        self.assertFalse(result['recording_or_repair_proven'])
        reservation = json.loads((self.state/'SMOKE-RESERVATION.json').read_bytes())
        self.assertEqual(reservation['job']['system'], 'argus-ser5')
        self.assertTrue((self.state/'DISABLED').exists())
        (self.state/'DISABLED').unlink()
        worker = Mock()
        self.assertEqual(smoke(self.config, self.state, worker=worker, clock=lambda: self.now)['status'],
                         'already-reserved')
        worker.assert_not_called()

    def test_disabled_argus_reads_no_credentials_or_input_and_creates_no_state(self):
        self.config['mode'] = 'disabled'
        transport = Mock()
        self.assertEqual(self.call(transport), 'disabled')
        self.check.assert_not_called()
        transport.assert_not_called()
        config_file = Path(self.temp.name)/'config.json'
        config_file.write_text(json.dumps(self.config))
        incoming = Mock()
        incoming.buffer.read.side_effect = AssertionError('disabled worker read stdin')
        with patch('sys.argv', ['worker', '--config', str(config_file), '--state', str(self.state)]), \
             patch('sys.stdin', incoming), \
             patch('recovery.diagnostic_binding.check_file', side_effect=AssertionError('credential inspection')), \
             contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(worker_main(), 0)
        self.assertTrue(json.loads(output.getvalue())['disabled'])
        self.assertFalse(self.state.exists())
        worker = Mock()
        self.assertEqual(smoke(self.config, self.state, worker=worker)['status'], 'disabled')
        worker.assert_not_called()

    def test_enabled_argus_handshake_cannot_advertise_a_legacy_runtime(self):
        self.config['package_version'] = '2026.9.3'
        config_file = Path(self.temp.name)/'config.json'
        config_file.write_text(json.dumps(self.config))
        incoming = io.TextIOWrapper(io.BytesIO(b'{"type":"handshake","protocol":"bmes-diagnostic-v1"}'))
        with patch('sys.argv', ['worker', '--config', str(config_file), '--state', str(self.state)]), \
             patch('sys.stdin', incoming), contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(worker_main(), 1)
        self.assertEqual(output.getvalue(), '')
        self.assertFalse(self.state.exists())


if __name__ == '__main__':
    unittest.main()
