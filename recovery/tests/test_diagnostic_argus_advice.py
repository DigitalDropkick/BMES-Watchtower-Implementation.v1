"""Argus diagnostic results cannot inherit an unreviewed Sentry repair action."""
import unittest
import uuid

from recovery.diagnostic_contract import identity, prompt, validate_result


def example(system='argus-ser5', fault='recording_unknown'):
    job = {'id': str(uuid.uuid4()), 'incident': str(uuid.uuid4()),
           'run_id': str(uuid.uuid4()), 'session_key': 'agent:bmes-diagnostic:subagent:bmes-recovery-diagnostics',
           'system': system, 'kind': 'diagnose', 'component': 'recording', 'fault': fault,
           'deadline': 1060., 'snapshot': {'ref': 'receiver', 'digest': 'a' * 64,
                                        'observed_at': 1000., 'health': 'unknown', 'camera_count': 6}}
    result = {'schema': 1, **identity(job), 'classification': 'inconclusive',
              'proposed_action': None,
              'evidence': [{k: job['snapshot'][k] for k in ('ref', 'digest', 'observed_at')}]}
    return job, result


class ArgusAdviceTests(unittest.TestCase):
    def test_argus_null_action_remains_valid_for_each_diagnostic_classification(self):
        job, result = example()
        for classification in ('recording_fault', 'evidence_gap', 'no_fault_observed', 'inconclusive'):
            with self.subTest(classification=classification):
                validate_result(job, {**result, 'classification': classification})

    def test_argus_rejects_sentry_actions_even_for_matching_fault_name(self):
        for fault in ('recording_unknown', 'manual_recording_stopped'):
            job, result = example(fault=fault)
            for action in ('start_camera1_recording', 'restart_recorder', 'start_camera11_recording'):
                with self.subTest(fault=fault, action=action), self.assertRaisesRegex(ValueError, 'invalid proposed action'):
                    validate_result(job, {**result, 'proposed_action': action})

    def test_argus_prompt_requires_null_and_offers_no_sentry_action(self):
        job, _ = example(fault='manual_recording_stopped')
        text = prompt(job)
        self.assertIn('proposed_action must be null', text)
        self.assertNotIn('start_camera1_recording', text)
        self.assertNotIn('restart_recorder', text)

    def test_sentry_existing_action_contract_is_preserved(self):
        job, result = example(system='sentry-ser5', fault='manual_recording_stopped')
        validate_result(job, {**result, 'proposed_action': 'start_camera1_recording'})
        self.assertIn('start_camera1_recording or null', prompt(job))
        with self.assertRaises(ValueError):
            validate_result(job, {**result, 'proposed_action': 'restart_recorder'})


if __name__ == '__main__':
    unittest.main()
