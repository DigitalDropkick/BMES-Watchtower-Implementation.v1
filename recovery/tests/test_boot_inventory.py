"""Synthetic trusted-ingress fixtures; not live boot/recording evidence."""
import copy
import hashlib
import json
import unittest
import uuid

from recovery.boot_inventory import DEFAULT_POLICY, advance, digest, evaluate


BOOT = 1_800_000_000
BOOT_ID = '4af3da16-411d-44ec-beb4-eb8fdde3ebfd'


def opaque(name):
    return hashlib.sha256(name.encode()).hexdigest()


def policy(min_devices=4):
    p = {**DEFAULT_POLICY, 'mode': 'observe', 'policy_status': 'APPROVED', 'approval': True,
         'min_devices': min_devices, 'observation_deployment_id': 'e87d14e8-a89d-40d8-b917-bc682495987e',
         'operational_state_changed_at': '2026-09-22T19:54:17.271969+00:00'}
    p.update({key: opaque(key) for key in ('collector_sha256', 'host_sha256', 'storage_sha256', 'inventory_sha256')})
    return p


def envelope(p, end=40, sequence=1, count=4, double_view=False, boot=BOOT, boot_id=BOOT_ID):
    r = {key: p[key] for key in ('system', 'collector_sha256', 'host_sha256', 'storage_sha256', 'inventory_sha256', 'observation_deployment_id', 'operational_state', 'operational_state_changed_at')}
    r.update(schema_version=1, evidence_kind='real-recording-measurement', boot_identity_verified=True,
             device_mapping_verified=True, inventory_complete=True, boot_id=boot_id, boot_started_at=boot,
             measurement_started_at=boot + end - 35, observed_at=boot + end, sequence=sequence,
             storage={'mount_verified': True, 'free_percent': 75, 'available_bytes': 750000, 'total_bytes': 1000000},
             devices=[{'device_id': opaque('physical-' + str(i)), 'views': [
                 {'view_id': opaque('view-' + str(i) + '-' + str(j)), 'identity_observed': True,
                  'recording_policy': 'continuous', 'growth_measured': True,
                  'recording_now': True,
                  'growth_bytes': 123456, 'decode_verified': True, 'decoded_frames': 12,
                  'media_observed_at': boot + end - 1}
                 for j in range(2 if double_view and i == 0 else 1)]} for i in range(count)])
    return {'report': r, 'receipt': {'authenticated': True, 'source': 'trusted_collector',
            'collector_sha256': p['collector_sha256'], 'report_sha256': digest(r), 'received_at': boot + end + 1}}


def signed_change(e, fn):
    e = copy.deepcopy(e); fn(e['report']); e['receipt']['report_sha256'] = digest(e['report'])
    return e


def qualify(p=None, count=4, double_view=False):
    p = p or policy()
    first = advance(p, None, envelope(p, count=count, double_view=double_view), BOOT + 42)
    second = advance(p, first['state'], envelope(p, end=345, sequence=2, count=count, double_view=double_view), BOOT + 347)
    return p, first, second


class BootInventoryTests(unittest.TestCase):
    def test_default_inactive_produces_no_boot_state(self):
        result = advance(DEFAULT_POLICY, None, {}, BOOT)
        self.assertEqual(result['status'], 'unknown'); self.assertIsNone(result['state'])
        self.assertEqual(result['reason'], 'policy_inactive')
        self.assertEqual(DEFAULT_POLICY['min_devices'], 4)
        self.assertEqual(DEFAULT_POLICY['policy_status'], 'PROPOSED')

    def test_first_checkin_plus_exact_five_minute_gate_survives_restart(self):
        p, first, qualified = qualify()
        self.assertEqual(first['reason'], 'five_minute_checkin_gate')
        self.assertEqual(first['state']['qualification_due_at'], BOOT + 341)
        restored = json.loads(json.dumps(first['state']))
        early = advance(p, restored, envelope(p, end=340, sequence=2), BOOT + 342)
        self.assertEqual(early['status'], 'unknown')
        self.assertEqual(early['state']['qualification_due_at'], BOOT + 341)
        after = advance(p, early['state'], envelope(p, end=380, sequence=3), BOOT + 382)
        self.assertEqual(after['status'], 'qualified_sampled')
        self.assertEqual(after['state']['first_checkin_at'], BOOT + 41)
        self.assertEqual(qualified['status'], 'qualified_sampled')
        self.assertIsNone(restored['baseline'])

    def test_five_devices_and_one_two_view_camera_are_not_six_physical_devices(self):
        _, first, second = qualify(count=5, double_view=True)
        self.assertEqual(second['status'], 'qualified_sampled')
        self.assertEqual(len(second['state']['baseline']), 5)
        self.assertEqual(sum(map(len, second['state']['baseline'].values())), 6)
        self.assertEqual(first['state']['boot_inventory'], second['state']['baseline'])

    def test_a_second_dual_view_device_is_outside_the_confirmed_inventory(self):
        p = policy()
        original = envelope(p, count=5, double_view=True)
        def add_view(report):
            view = dict(report['devices'][1]['views'][0], view_id=opaque('unapproved-second-view'))
            report['devices'][1]['views'].append(view)
        e = signed_change(original, add_view)
        result = advance(p, None, e, BOOT + 42)
        self.assertEqual(result['status'], 'unknown')
        self.assertEqual(result['reason'], 'unsupported_multi_view_inventory')

    def test_dropout_never_reduces_frozen_baseline_and_fresh_full_set_recovers(self):
        p, _, ready = qualify()
        prior = copy.deepcopy(ready['state'])
        lost = advance(p, prior, envelope(p, end=400, sequence=3, count=3), BOOT + 402)
        self.assertEqual(lost['status'], 'unknown')
        self.assertEqual(len(lost['differences']['missing_devices']), 1)
        self.assertEqual(lost['state']['baseline'], ready['state']['baseline'])
        self.assertEqual(prior, ready['state'])
        restored = advance(p, lost['state'], envelope(p, end=450, sequence=4), BOOT + 452)
        self.assertEqual(restored['status'], 'qualified_sampled')
        self.assertEqual(restored['state']['baseline_established_at'], ready['state']['baseline_established_at'])

    def test_equal_counts_with_replaced_physical_device_or_view_do_not_match(self):
        p, _, ready = qualify()
        changes = [lambda r: r['devices'][0].update(device_id=opaque('replacement')),
                   lambda r: r['devices'][0]['views'][0].update(view_id=opaque('replacement-view'))]
        for change in changes:
            e = signed_change(envelope(p, end=400, sequence=3), change)
            result = advance(p, ready['state'], e, BOOT + 402)
            self.assertEqual(result['status'], 'unknown')
            self.assertEqual(result['reason'], 'device_or_view_set_changed')
            self.assertEqual(result['state']['baseline'], ready['state']['baseline'])
            self.assertTrue(result['differences']['missing_devices'] or result['differences']['changed_views'])

    def test_a_view_moved_between_devices_fails_even_with_same_global_view_set(self):
        p, _, ready = qualify()
        def swap(r):
            r['devices'][0]['views'], r['devices'][1]['views'] = r['devices'][1]['views'], r['devices'][0]['views']
        result = advance(p, ready['state'], signed_change(envelope(p, end=400, sequence=3), swap), BOOT + 402)
        self.assertEqual(result['reason'], 'device_or_view_set_changed')
        self.assertEqual(len(result['differences']['changed_views']), 2)

    def test_missing_second_view_stays_unknown_without_shrinking_physical_baseline(self):
        p, _, ready = qualify(count=5, double_view=True)
        result = advance(p, ready['state'], envelope(p, end=400, sequence=3, count=5), BOOT + 402)
        self.assertEqual(result['reason'], 'device_or_view_set_changed')
        self.assertEqual(len(result['state']['baseline']), 5)
        self.assertEqual(len(result['differences']['changed_views']), 1)

    def test_stale_confidence_withdrawal_and_fresh_resumption_are_agent_independent(self):
        p, _, ready = qualify()
        stale = evaluate(p, ready['state'], BOOT + 526)
        self.assertEqual(stale['status'], 'unknown')
        self.assertEqual(stale['reason'], 'evidence_expired_or_future')
        self.assertEqual(evaluate(p, ready['state'], BOOT + 525)['status'], 'qualified_sampled')
        fresh = advance(p, ready['state'], envelope(p, end=600, sequence=3), BOOT + 602)
        self.assertEqual(fresh['status'], 'qualified_sampled')
        self.assertEqual(fresh['state']['qualification_due_at'], BOOT + 341)

    def test_missing_actual_boot_capture_cannot_be_manufactured_from_later_healthy_reports(self):
        p = policy()
        late = advance(p, None, envelope(p, end=500), BOOT + 502)
        later = advance(p, late['state'], envelope(p, end=850, sequence=2), BOOT + 852)
        self.assertEqual(later['status'], 'unknown')
        self.assertEqual(later['reason'], 'no_authenticated_boot_capture')
        self.assertIsNone(later['state']['boot_inventory'])
        self.assertIsNone(later['state']['baseline'])

    def test_incomplete_early_checkin_does_not_reset_first_checkin_when_boot_capture_arrives(self):
        p = policy()
        bad = signed_change(envelope(p), lambda r: r['devices'][0]['views'][0].update(decode_verified=False))
        first = advance(p, None, bad, BOOT + 42)
        self.assertIsNotNone(first['state']['boot_inventory'])
        good = advance(p, first['state'], envelope(p, end=100, sequence=2), BOOT + 102)
        self.assertIsNotNone(good['state']['boot_inventory'])
        self.assertEqual(good['state']['qualification_due_at'], BOOT + 341)

    def test_boot_inventory_forms_without_waiting_for_mp4_completion(self):
        p = policy()
        def no_completed_video(report):
            for device in report['devices']:
                for view in device['views']:
                    view.update(decode_verified=None, decoded_frames=None, media_observed_at=None)
        first = advance(p, None, signed_change(envelope(p), no_completed_video), BOOT + 42)
        after_gate = advance(p, first['state'], signed_change(envelope(p, end=345, sequence=2), no_completed_video), BOOT + 347)
        self.assertTrue(after_gate['baseline_established'])
        self.assertEqual(after_gate['inventory_status'], 'frozen')
        self.assertEqual(after_gate['status'], 'unknown')
        self.assertEqual(after_gate['reason'], 'incomplete_recording_evidence')
        playable = advance(p, after_gate['state'], envelope(p, end=940, sequence=3), BOOT + 942)
        self.assertEqual(playable['status'], 'qualified_sampled')
        self.assertEqual(playable['state']['baseline'], after_gate['state']['baseline'])

    def test_completed_mp4_sample_may_precede_growth_but_is_never_recovery_proof(self):
        p, _, ready = qualify()
        report = signed_change(envelope(p, end=940, sequence=3),
                               lambda r: r['devices'][0]['views'][0].update(media_observed_at=BOOT + 890))
        current = advance(p, ready['state'], report, BOOT + 942)
        self.assertEqual(current['status'], 'qualified_sampled')
        self.assertIn('no continuity, recovery', current['claim'])
        stale_media = signed_change(envelope(p, end=1500, sequence=4),
                                   lambda r: r['devices'][0]['views'][0].update(media_observed_at=BOOT + 250))
        self.assertEqual(advance(p, current['state'], stale_media, BOOT + 1502)['status'], 'unknown')

    def test_detection_mode_or_unobserved_identity_does_not_assert_continuous_baseline(self):
        p, _, ready = qualify()
        mode = signed_change(envelope(p, end=400, sequence=3),
                             lambda r: r['devices'][0]['views'][0].update(recording_policy='other'))
        result = advance(p, ready['state'], mode, BOOT + 402)
        self.assertEqual(result['status'], 'unknown')
        self.assertTrue(result['baseline_established'])
        missing = signed_change(envelope(p),
                                lambda r: r['devices'][0]['views'][0].update(identity_observed=False))
        self.assertIsNone(advance(p, None, missing, BOOT + 42)['state']['boot_inventory'])

    def test_actual_operational_timestamp_and_observation_identity_are_not_human_cycle(self):
        p = policy()
        self.assertNotIn('cycle_id', p)
        synthetic_cycle = {**p, 'cycle_id': str(uuid.uuid4())}
        self.assertEqual(advance(synthetic_cycle, None, envelope(p), BOOT + 42)['reason'],
                         'human_cycle_must_not_be_synthesized')
        wrong = signed_change(envelope(p), lambda r: r.update(operational_state='SETUP'))
        self.assertEqual(advance(p, None, wrong, BOOT + 42)['reason'], 'report_binding_mismatch')

    def test_warning_counts_are_preserved_and_media_age_expires_independently(self):
        p, _, ready = qualify()
        report = signed_change(envelope(p, end=1500, sequence=3),
                               lambda r: r['devices'][0]['views'][0].update(
                                   media_observed_at=BOOT + 302, warning_counts={'timestamp': 2, 'corrupt_video': 0}))
        current = advance(p, ready['state'], report, BOOT + 1501)
        self.assertEqual(current['status'], 'qualified_sampled')
        sample = current['current_view_measurements'][opaque('view-0-0')]
        self.assertEqual(sample['warning_counts']['timestamp'], 2)
        expired = evaluate(p, current['state'], BOOT + 1503)
        self.assertEqual(expired['reason'], 'playable_media_expired')
        self.assertFalse(expired['current_view_measurements'][opaque('view-0-0')]['playable_and_fresh'])
        self.assertTrue(sample['playable_and_fresh'])  # Retained receipt is unchanged.

    def test_missing_media_does_not_replace_missing_boot_reason_with_expiry(self):
        p = policy()
        report = signed_change(envelope(p, end=400), lambda r: r['devices'][0]['views'][0].update(
            media_observed_at=None, decoded_frames=None, decode_verified=None))
        accepted = advance(p, None, report, BOOT + 402)
        self.assertEqual(accepted['reason'], 'no_authenticated_boot_capture')
        current = evaluate(p, accepted['state'], BOOT + 403)
        self.assertEqual(current['reason'], 'no_authenticated_boot_capture')
        self.assertFalse(current['baseline_established'])
        self.assertEqual(current['current_view_measurements'][opaque('view-0-0')]['status'], 'unknown')
        self.assertEqual(current['current_view_measurements'][opaque('view-1-0')]['status'], 'sampled_recording')
        expired = evaluate(p, accepted['state'], BOOT + 581)
        self.assertEqual(expired['reason'], 'evidence_expired_or_future')
        self.assertTrue(all(s['status'] == 'unknown' for s in expired['current_view_measurements'].values()))

    def test_missing_media_preserves_recording_incomplete_reason_after_baseline(self):
        p, _, ready = qualify()
        report = signed_change(envelope(p, end=400, sequence=3), lambda r: r['devices'][0]['views'][0].update(
            media_observed_at=None, decoded_frames=None, decode_verified=None))
        accepted = advance(p, ready['state'], report, BOOT + 402)
        current = evaluate(p, accepted['state'], BOOT + 403)
        self.assertEqual(current['reason'], 'incomplete_recording_evidence')
        self.assertTrue(current['baseline_established'])
        self.assertEqual(current['status'], 'unknown')

    def test_missing_media_in_retained_qualified_state_never_remains_healthy(self):
        p, _, ready = qualify()
        state = copy.deepcopy(ready['state'])
        state['last_samples'][opaque('view-0-0')]['media_observed_at'] = None
        current = evaluate(p, state, BOOT + 348)
        self.assertEqual(current['reason'], 'incomplete_recording_evidence')
        self.assertEqual(current['status'], 'unknown')
        self.assertFalse(current['current_view_measurements'][opaque('view-0-0')]['playable_and_fresh'])

    def test_unknown_or_low_storage_and_decode_warnings_do_not_prove_recording_health(self):
        p, _, ready = qualify()
        changes = [lambda r: r.update(storage={'mount_verified': False, 'free_percent': None,
                                              'available_bytes': None, 'total_bytes': None}),
                   lambda r: r.update(storage={'mount_verified': True, 'free_percent': 1,
                                              'available_bytes': 10000, 'total_bytes': 1000000}),
                   lambda r: r['devices'][0]['views'][0].update(warning_counts={'corrupt_video': 1})]
        for change in changes:
            result = advance(p, ready['state'], signed_change(envelope(p, end=400, sequence=3), change), BOOT + 402)
            self.assertEqual(result['status'], 'unknown')
            self.assertTrue(result['baseline_established'])

    def test_future_sample_and_corrupted_durable_samples_fail_closed(self):
        p, _, ready = qualify()
        future = signed_change(envelope(p, end=400, sequence=3),
                               lambda r: r['devices'][0]['views'][0].update(media_observed_at=BOOT + 401))
        self.assertEqual(advance(p, ready['state'], future, BOOT + 402)['reason'], 'future_or_invalid_media_time')
        corrupt = copy.deepcopy(ready['state']); corrupt['last_samples'] = ['not-a-map']
        self.assertEqual(evaluate(p, corrupt, BOOT + 347)['reason'], 'invalid_durable_samples')

    def test_old_playable_media_zero_growth_and_missing_measurements_do_not_qualify(self):
        p, _, ready = qualify()
        for change in [{'growth_bytes': 0}, {'growth_measured': False}, {'decoded_frames': 0}, {'recording_now': None},
                       {'decode_verified': None}, {'media_observed_at': BOOT - 1}]:
            e = signed_change(envelope(p, end=400, sequence=3), lambda r: r['devices'][0]['views'][0].update(change))
            result = advance(p, ready['state'], e, BOOT + 402)
            self.assertEqual(result['status'], 'unknown')
            self.assertEqual(result['reason'], 'incomplete_recording_evidence')

    def test_duplicate_out_of_order_future_stale_and_unauthenticated_reports_are_unknown(self):
        p, _, ready = qualify()
        duplicate = envelope(p, end=345, sequence=2)
        order = envelope(p, end=340, sequence=3)
        future = envelope(p, end=500, sequence=3)
        stale = envelope(p, end=100, sequence=3)
        untrusted = envelope(p, end=400, sequence=3); untrusted['receipt']['authenticated'] = False
        unsigned = envelope(p, end=400, sequence=3); unsigned['report']['devices'] = []
        for e, now in [(duplicate, BOOT + 347), (order, BOOT + 347), (future, BOOT + 450),
                       (stale, BOOT + 500), (untrusted, BOOT + 402), (unsigned, BOOT + 402)]:
            result = advance(p, ready['state'], e, now)
            self.assertEqual(result['status'], 'unknown')
            self.assertEqual(result['state']['baseline'], ready['state']['baseline'])
            self.assertEqual(result['state']['qualification_due_at'], BOOT + 341)
            self.assertEqual(evaluate(p, result['state'], now)['status'], 'unknown')

    def test_bindings_boot_timestamp_and_durable_policy_drift_fail_closed(self):
        p, _, ready = qualify()
        for key, value in [('system', 'sentry-ser5'), ('collector_sha256', opaque('wrong')),
                           ('host_sha256', opaque('wrong')), ('storage_sha256', opaque('wrong')),
                           ('inventory_sha256', opaque('wrong')), ('observation_deployment_id', str(uuid.uuid4())),
                           ('boot_started_at', BOOT - 1)]:
            e = signed_change(envelope(p, end=400, sequence=3), lambda r: r.update({key: value}))
            self.assertEqual(advance(p, ready['state'], e, BOOT + 402)['status'], 'unknown')
        changed = {**p, 'report_fresh_seconds': 120}
        self.assertEqual(evaluate(changed, ready['state'], BOOT + 350)['reason'], 'state_or_policy_drift')
        corrupt = copy.deepcopy(ready['state']); corrupt['first_checkin_at'] += 300
        self.assertEqual(evaluate(p, corrupt, BOOT + 350)['reason'], 'invalid_immutable_boot_gate')

    def test_new_boot_requires_new_qualification_and_prior_boot_cannot_replay(self):
        p, _, ready = qualify()
        new_boot, new_id = BOOT + 1000, str(uuid.uuid4())
        new = advance(p, ready['state'], envelope(p, boot=new_boot, boot_id=new_id), new_boot + 42)
        self.assertEqual(new['status'], 'unknown'); self.assertIsNone(new['state']['baseline'])
        self.assertEqual(new['previous_boot_state'], ready['state'])
        self.assertEqual(new['state']['qualification_due_at'], new_boot + 341)
        replay = advance(p, new['state'], envelope(p, end=1100, sequence=3), BOOT + 1102)
        self.assertEqual(replay['reason'], 'old_boot_replayed')
        self.assertEqual(replay['state']['boot_id'], new_id)

    def test_device_minimum_is_explicit_policy_and_maximum_cannot_be_increased(self):
        p = policy(min_devices=1)
        self.assertEqual(qualify(p, count=1)[2]['status'], 'qualified_sampled')
        p = policy()
        six = advance(p, None, envelope(p, count=6), BOOT + 42)
        self.assertEqual(six['status'], 'unknown')
        self.assertEqual(six['reason'], 'unsupported_device_count')
        p['max_devices'] = 6
        self.assertEqual(advance(p, None, {}, BOOT)['reason'], 'unresolved_device_policy')

    def test_duplicate_device_or_view_mapping_cannot_masquerade_as_full_inventory(self):
        p = policy()
        changes = [lambda r: r['devices'][1].update(device_id=r['devices'][0]['device_id']),
                   lambda r: r['devices'][1]['views'][0].update(view_id=r['devices'][0]['views'][0]['view_id'])]
        for change in changes:
            result = advance(p, None, signed_change(envelope(p), change), BOOT + 42)
            self.assertEqual(result['status'], 'unknown'); self.assertIsNone(result['state'])

    def test_malformed_policy_state_and_boolean_schema_stay_unknown(self):
        p = policy()
        for state in ([], ['bad'], 'bad', {'schema_version': True}):
            self.assertEqual(advance(p, state, envelope(p), BOOT + 42)['status'], 'unknown')
            self.assertEqual(evaluate(p, state, BOOT + 42)['status'], 'unknown')
        self.assertEqual(advance(None, None, {}, BOOT)['status'], 'unknown')
        self.assertEqual(evaluate(None, None, BOOT)['status'], 'unknown')
        boolean = signed_change(envelope(p), lambda r: r.update(schema_version=True))
        self.assertEqual(advance(p, None, boolean, BOOT + 42)['status'], 'unknown')


if __name__ == '__main__':
    unittest.main()
