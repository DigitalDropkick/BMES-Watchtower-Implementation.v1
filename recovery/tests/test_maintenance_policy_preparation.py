"""Synthetic preparation only: no live writes, lease activation or reporting."""
import copy
import unittest
import uuid

from recovery.deploy.maintenance_policy import prepare_normal_policy
from recovery.normal_transport import lifecycle_module


class MaintenancePolicyPreparationTests(unittest.TestCase):
    def setUp(self):
        self.commit = 'b' * 40
        root = '/opt/ddk-watchtower/repair-candidates/' + self.commit
        self.old = {'other_system': {'enabled': True, 'human_confirmations': 2},
                    'normal_recording': {'mode': 'disabled', 'runtime_source': root,
                                         'deployment_id': 'closed-observation',
                                         'observation_window': '/synthetic/closed/WINDOW.json',
                                         'owner_only_window': {'approved': False}}}
        self.new = dict(mode='observe', policy_status='APPROVED', system_id='sentry-ser5',
                        measurement_version=3, owner_maintenance=True, candidate_commit=self.commit,
                        maintenance_window=root + '/maintenance/MAINTENANCE.json',
                        disable_file=root + '/maintenance/OBSERVATION_DISABLED',
                        report_fresh_seconds=180, media_age_seconds=1200, camera_ids=[1, 2, 3, 4],
                        deployment_id=str(uuid.uuid4()), cycle_id=str(uuid.uuid4()),
                        inventory_version='synthetic-refreshed', disk_identity_digest='a' * 64,
                        owner_authorization_sha256='c' * 64)

    def test_actual_runtime_source_path_schema_is_accepted_without_invented_commit_field(self):
        result = prepare_normal_policy(self.old, self.new, self.commit)
        self.assertEqual(result['normal_recording']['runtime_source'], self.old['normal_recording']['runtime_source'])
        self.assertNotIn('runtime_source_commit', result['normal_recording'])

    def test_closed_lifecycle_is_not_carried_into_new_policy(self):
        result = prepare_normal_policy(self.old, self.new, self.commit)['normal_recording']
        self.assertNotIn('observation_window', result)
        self.assertNotIn('owner_only_window', result)
        self.assertEqual(lifecycle_module(result).__name__, 'recovery.maintenance')

    def test_preparation_preserves_inputs_and_other_systems(self):
        before = copy.deepcopy((self.old, self.new))
        result = prepare_normal_policy(self.old, self.new, self.commit)
        self.assertEqual((self.old, self.new), before)
        self.assertEqual(result['other_system'], self.old['other_system'])
        result['other_system']['enabled'] = False
        self.assertTrue(self.old['other_system']['enabled'])

    def test_installed_source_drift_or_active_mode_is_rejected(self):
        for key, value in [('runtime_source', '/wrong/source'), ('mode', 'observe')]:
            old = copy.deepcopy(self.old); old['normal_recording'][key] = value
            with self.assertRaises(ValueError):prepare_normal_policy(old, self.new, self.commit)

    def test_foreign_or_incomplete_scope_and_old_lifecycle_are_rejected(self):
        for key, value in [('system_id', 'ranger-ser5'), ('camera_ids', [1, 2, 3]),
                           ('camera_ids', [True, 2, 3, 4]), ('owner_maintenance', False),
                           ('observation_window', '/old/WINDOW.json'), ('report_secret_file', '/private'),
                           ('runtime_source_commit', self.commit), ('report_fresh_seconds', 181),
                           ('cycle_id', 'unknown'), ('disk_identity_digest', None),
                           ('maintenance_window', '/wrong/MAINTENANCE.json')]:
            with self.subTest(key=key, value=value), self.assertRaises((ValueError, TypeError)):
                prepare_normal_policy(self.old, {**self.new, key: value}, self.commit)

    def test_prior_deployment_cannot_be_reused(self):
        old = copy.deepcopy(self.old); old['normal_recording']['deployment_id'] = self.new['deployment_id']
        with self.assertRaises(ValueError):prepare_normal_policy(old, self.new, self.commit)
