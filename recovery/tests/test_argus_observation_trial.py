import ast
import copy
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

from recovery import argus_observation_trial as t


class FakeRemote:
    def __init__(self):
        self.calls = []
        self.state = {'scope': 'blue_moon:argus-ser5', 'system': 'argus-ser5', 'state': 'DEPLOYED',
                      'changed_at': '2026-09-22T19:54:17.271969+00:00'}
        self.fail = False
        self.caps = True

    def __call__(self, role, program, **kwargs):
        self.calls.append((role, program, kwargs))
        if role == 'watchtower':
            return dict(self.state)
        if program.startswith('LEASE='):
            return {'disabled': True, 'units': []}
        if '\nNUMBER=' not in program:
            return {'inventory': {'inventory_sha256': 'a' * 64, 'storage_sha256': 'b' * 64},
                    'instance': {'boot_id': 'test', 'boot_started_at': 1000, 'recorder_pid': 12, 'recorder_start_ticks': 30},
                    'rollover_estimates': [2500], 'observed_at': 2000, 'host_sha256': 'c' * 64}
        if self.fail:
            raise TimeoutError('synthetic_unknown_launch')
        return {'preservation_matched': True, 'final_unit': {'MainPID': '0'},
                'accounting': {'accounting_complete': True, 'caps_verified': self.caps,
                               'returncode': 0, 'command_completed': {'returncode': 0}, 'errors': []},
                'measurement': {'synthetic': True}}


class FiniteSupervisorTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name) / 'isolated'
        self.remote = FakeRemote()
        self.lease = t.prepare(self.directory, remote=self.remote, clock=lambda: 2000)

    def test_prepare_is_readonly_and_starts_one_immutable_bounded_lease(self):
        self.assertEqual(self.lease['expires_at'], 3800)
        self.assertEqual(self.lease['collector_policy']['expires_at'], 3770)
        self.assertEqual(self.lease['collector_policy_sha256'], t.digest(self.lease['collector_policy']))
        self.assertEqual([r for r, _, _ in self.remote.calls], ['watchtower', 'argus'])
        self.assertEqual(os.stat(self.directory).st_mode & 0o777, 0o700)
        with self.assertRaisesRegex(ValueError, 'new_absolute_directory_required'):
            t.prepare(self.directory, remote=self.remote, clock=lambda: 2100)
        self.assertEqual(t.load_lease(self.directory, clock=lambda: 2100)['issued_at'], 2000)

    def test_exact_generated_child_and_wrapper_compile_and_disabled_child_executes(self):
        lease = copy.deepcopy(self.lease); lease['collector_policy'] = {'mode': 'disabled'}
        code = t.sources()
        resource = (Path(t.__file__).parent / 'deploy/activation/resource_capture.py').read_text()
        program = t.collection_program(lease, 1, code, resource)
        tree = ast.parse(program)
        node = next(n for n in tree.body if isinstance(n, ast.Assign)
                    and any(isinstance(x, ast.Name) and x.id == 'child' for x in n.targets))
        child = eval(compile(ast.Expression(node.value), 'generated-child-expression', 'eval'),
                     {'BOOTSTRAP': t.bootstrap(code), 'LEASE': lease})
        actual = subprocess.run(['/usr/bin/python3', '-B', '-c', child], capture_output=True, text=True, timeout=5)
        self.assertEqual(actual.returncode, 0)
        self.assertEqual(json.loads(actual.stdout), {'disabled': True, 'system': 'argus-ser5'})
        wrapper_node = next(n for n in tree.body if isinstance(n, ast.Assign)
                            and any(isinstance(x, ast.Name) and x.id == 'wrapper' for x in n.targets))
        release = Path(self.temporary.name) / 'ack.json'; release.write_text('{}')
        wrapper = eval(compile(ast.Expression(wrapper_node.value), 'generated-wrapper-expression', 'eval'),
                       {'RESOURCE_SOURCE': resource, 'child': child, 'release': release})
        actual = subprocess.run(['/usr/bin/python3', '-B', '-c', wrapper], capture_output=True, text=True, timeout=5)
        self.assertEqual(actual.returncode, 0)
        self.assertEqual(json.loads(actual.stderr)['returncode'], 0)

    def test_receipt_saved_then_delivered_at_actual_receipt_time(self):
        received = []
        def callback(result, at):
            self.assertTrue((self.directory / 'collection-1-RESULT.json').exists())
            received.append(at)
        result = t.collect_once(self.directory, 1, remote=self.remote, clock=lambda: 2010, on_receipt=callback)
        self.assertTrue(result['preservation_matched'])
        self.assertEqual(received, [2010])
        self.assertEqual(json.loads((self.directory / 'collection-1-CLAIM.json').read_text())['outcome'], 'unknown')

    def test_unknown_remote_execution_consumes_number_and_closes(self):
        self.remote.fail = True
        with self.assertRaises(TimeoutError):
            t.collect_once(self.directory, 1, remote=self.remote, clock=lambda: 2010)
        self.assertTrue((self.directory / 'collection-1-CLAIM.json').exists())
        self.assertTrue((self.directory / 'OBSERVATION_DISABLED').exists())
        with self.assertRaisesRegex(ValueError, 'lease_closed_or_expired'):
            t.collect_once(self.directory, 1, remote=self.remote, clock=lambda: 2011)

    def test_duplicate_number_cannot_start_again_even_after_process_restart(self):
        t.collect_once(self.directory, 1, remote=self.remote, clock=lambda: 2010)
        before = sum('\nNUMBER=' in p for _, p, _ in self.remote.calls)
        with self.assertRaises(FileExistsError):
            t.collect_once(self.directory, 1, remote=self.remote, clock=lambda: 2020)
        self.assertEqual(sum('\nNUMBER=' in p for _, p, _ in self.remote.calls), before)
        self.assertTrue((self.directory / 'OBSERVATION_DISABLED').exists())

    def test_third_collection_and_state_or_source_drift_are_blocked(self):
        for variant in ('number', 'state', 'source'):
            with self.subTest(variant=variant), tempfile.TemporaryDirectory() as temporary:
                directory = Path(temporary) / 'scope'; remote = FakeRemote()
                t.prepare(directory, remote=remote, clock=lambda: 2000)
                if variant == 'state':
                    remote.state['state'] = 'TRANSIT'
                override = {'recording_evidence': 'changed'} if variant == 'source' else t.sources()
                with patch.object(t, 'sources', return_value=override), self.assertRaises(ValueError):
                    t.collect_once(directory, 3 if variant == 'number' else 1, remote=remote, clock=lambda: 2010)
                self.assertFalse(any('\nNUMBER=' in p for _, p, _ in remote.calls))
                self.assertTrue((directory / 'OBSERVATION_DISABLED').exists())

    def test_incomplete_accounting_never_reaches_intake(self):
        self.remote.caps = False; callback = Mock()
        with self.assertRaisesRegex(ValueError, 'collection_safety_or_accounting_incomplete'):
            t.collect_once(self.directory, 1, remote=self.remote, clock=lambda: 2010, on_receipt=callback)
        callback.assert_not_called()
        self.assertTrue((self.directory / 'collection-1-RESULT.json').exists())

    def test_state_drift_during_collection_preserves_evidence_but_skips_intake(self):
        callback = Mock()
        def changing(role, program, **kwargs):
            result = self.remote(role, program, **kwargs)
            if '\nNUMBER=' in program:
                self.remote.state['state'] = 'TRANSIT'
            return result
        with self.assertRaisesRegex(ValueError, 'operational_state_drift_during_collection'):
            t.collect_once(self.directory, 1, remote=changing, clock=lambda: 2010, on_receipt=callback)
        callback.assert_not_called()
        self.assertTrue((self.directory / 'collection-1-RESULT.json').exists())
        self.assertTrue((self.directory / 'OBSERVATION_DISABLED').exists())

    def test_close_does_not_need_watchtower_and_retains_unknown_remote_cleanup(self):
        def unavailable(role, program, **kwargs):
            self.assertEqual(role, 'argus')
            raise TimeoutError
        closed = t.close(self.directory, remote=unavailable, clock=lambda: 3900)
        self.assertIsNone(closed['disabled'])
        self.assertEqual(closed['finite_unit_timeout_seconds'], 90)
        self.assertTrue((self.directory / 'OBSERVATION_DISABLED').exists())

    def test_rollover_schedule_never_extends_original_deadline(self):
        self.assertEqual(t.rollover_start(self.lease, 2000), 2485)
        late = {**self.lease, 'preflight': {'rollover_estimates': [3700]}}
        self.assertEqual(t.rollover_start(late, 2000), 2000)
        with self.assertRaisesRegex(ValueError, 'lease_closed_or_expired'):
            t.load_lease(self.directory, clock=lambda: 3800)

    def test_valid_expired_lease_closes_but_corrupt_identity_does_not_guess_remote_path(self):
        with self.assertRaisesRegex(ValueError, 'lease_closed_or_expired'):
            t.collect_once(self.directory, 1, remote=self.remote, clock=lambda: 3700)
        self.assertTrue((self.directory / 'OBSERVATION_DISABLED').exists())
        self.assertFalse(any('\nNUMBER=' in program for _, program, _ in self.remote.calls))
        corrupted = copy.deepcopy(self.lease); corrupted['identifier'] = 'wrong'
        (self.directory / 'LEASE.json').write_text(json.dumps(corrupted))
        before = len(self.remote.calls)
        with self.assertRaisesRegex(ValueError, 'invalid_finite_lease'):
            t.collect_once(self.directory, 1, remote=self.remote, clock=lambda: 2010)
        self.assertEqual(len(self.remote.calls), before)


if __name__ == '__main__':
    unittest.main()
