"""Fixtures model the actual finite collector contract; no live host calls."""
import copy
import datetime as dt
import unittest

from recovery.isolated_observation import adapt_collector
from recovery.boot_inventory import advance, digest
from recovery.tests.test_boot_inventory import BOOT, envelope, policy, opaque


def stamp(value):
    return dt.datetime.fromtimestamp(value, dt.timezone.utc).isoformat()


def collector_fixture(end=1000):
    p = policy()
    original = envelope(p, end=end, count=5, double_view=True)['report']
    instance = {'boot_id': original['boot_id'], 'boot_started_at': BOOT,
                'recorder_pid': 111, 'recorder_start_ticks': 222}
    p.update(collector_policy_sha256=opaque('collector-policy'),
             operational_binding_sha256=opaque('actual-deployment'), collector_instance=instance)
    groups, view_digests, views, slot = {}, {}, [], 11
    for device in original['devices']:
        slots = []
        for view in device['views']:
            slots.append(slot); view_digests[str(slot)] = view['view_id']
            views.append({'id': slot, 'growth_bytes': 123456, 'growth_measured': True,
                          'growth_started_at': stamp(BOOT + end - 35), 'growth_observed_at': stamp(BOOT + end - 1),
                          'recording_now': True, 'warnings': {'timestamp': 1, 'truncated_container': 0,
                                                            'corrupt_video': 0, 'missing_parameter_set': 0, 'other': 0},
                          'sample': {'recording_started_at': stamp(BOOT + 1), 'sample_offset_seconds': 1,
                                     'checked_at': stamp(BOOT + end - 10), 'decoded_frames': 10,
                                     'zero_buffer': True, 'container': 'encoded_mp4' if slot == 16 else 'raw_mkv',
                                     'closed_fd_verified': slot == 16}})
            slot += 1
        groups[device['device_id']] = slots
    report = {'schema_version': 1, 'system': 'argus-ser5', 'scope': 'isolated_local_observation',
              'evidence_kind': 'real-recording-measurement', 'policy_sha256': p['collector_policy_sha256'],
              'operational_binding_sha256': p['operational_binding_sha256'], 'instance': instance,
              'configuration_unchanged': True, 'window_still_active': True,
              'measurement_started_at': stamp(BOOT + end - 35), 'observed_at': stamp(BOOT + end),
              'inventory': {'inventory_sha256': p['inventory_sha256'], 'storage_sha256': p['storage_sha256'],
                            'storage': original['storage'], 'device_groups': groups, 'view_digests': view_digests,
                            'selected_views': list(range(11, 17)),
                            'recording_modes': {str(i): 0 for i in range(11, 17)},
                            'schedule_enabled': {str(i): False for i in range(11, 17)},
                            'global_schedule_entry_count': 0}, 'views': views,
              'boot_inventory_qualified': False}
    p['inventory_sha256'] = digest({'groups': groups, 'views': view_digests})
    report['inventory']['inventory_sha256'] = p['inventory_sha256']
    return p, report


class ArgusObservationAdapterTests(unittest.TestCase):
    def test_current_samples_do_not_create_missing_boot_capture_or_continuous_mode(self):
        p, report = collector_fixture()
        adapted = adapt_collector(report, p, 1)
        self.assertEqual(len(adapted['devices']), 5)
        self.assertEqual(sum(len(d['views']) for d in adapted['devices']), 6)
        self.assertTrue(all(v['recording_policy'] == 'other' for d in adapted['devices'] for v in d['views']))
        result = advance(p, None, {'report': adapted, 'receipt': {'authenticated': True, 'source': 'trusted_collector',
                         'collector_sha256': p['collector_sha256'], 'report_sha256': digest(adapted),
                         'received_at': BOOT + 1001}}, BOOT + 1001)
        self.assertEqual(result['reason'], 'no_authenticated_boot_capture')
        self.assertTrue(all(s['status'] == 'sampled_recording' for s in result['current_view_measurements'].values()))
        self.assertTrue(all(s['continuous_policy_verified'] is False for s in result['current_view_measurements'].values()))

    def test_real_media_time_comes_from_recording_not_recent_inspection(self):
        p, report = collector_fixture()
        adapted = adapt_collector(report, p, 1)
        self.assertTrue(all(v['media_observed_at'] == BOOT + 2 for d in adapted['devices'] for v in d['views']))
        self.assertTrue(all(v['warning_counts']['timestamp'] == 1 for d in adapted['devices'] for v in d['views']))

    def test_constant_mode_with_verified_empty_schedule_accepts_either_boolean_flag(self):
        p, report = collector_fixture()
        report['inventory']['recording_modes'] = {str(i): 6 for i in range(11, 17)}
        for enabled in (False, True):
            with self.subTest(enabled=enabled):
                report['inventory']['schedule_enabled'] = {str(i): enabled for i in range(11, 17)}
                adapted = adapt_collector(report, p, 1)
                self.assertTrue(all(v['recording_policy'] == 'continuous' for d in adapted['devices'] for v in d['views']))
                report['inventory']['global_schedule_entry_count'] = 1
                self.assertTrue(all(v['recording_policy'] == 'other' for d in adapt_collector(report, p, 2)['devices'] for v in d['views']))
                report['inventory']['global_schedule_entry_count'] = 0

    def test_missing_or_malformed_schedule_and_mode_metadata_remain_unknown(self):
        p, report = collector_fixture()
        report['inventory']['recording_modes'] = {str(i): 6 for i in range(11, 17)}
        changes = [lambda inv: inv.pop('global_schedule_entry_count'),
                   lambda inv: inv.pop('recording_modes'),
                   lambda inv: inv.pop('schedule_enabled')]
        changes += [lambda inv, n=n: inv.update(global_schedule_entry_count=n)
                    for n in (None, False, True, 0.0, '0', -1, [], {})]
        changes += [lambda inv, flag=flag: inv.update(schedule_enabled={str(i): flag for i in range(11, 17)})
                    for flag in (None, 0, 1, 'false', [], {})]
        changes += [lambda inv, mode=mode: inv.update(recording_modes={str(i): mode for i in range(11, 17)})
                    for mode in (None, False, True, 6.0, '6')]
        changes += [lambda inv, key=key: inv.update({key: []})
                    for key in ('recording_modes', 'schedule_enabled')]
        for number, change in enumerate(changes):
            with self.subTest(case=number):
                candidate = copy.deepcopy(report); change(candidate['inventory'])
                adapted = adapt_collector(candidate, p, 1)
                self.assertTrue(all(v['recording_policy'] == 'unknown' for d in adapted['devices'] for v in d['views']))

    def test_empty_enabled_schedule_does_not_create_recording_or_boot_proof(self):
        p, report = collector_fixture()
        report['inventory']['recording_modes'] = {str(i): 6 for i in range(11, 17)}
        report['inventory']['schedule_enabled'] = {str(i): True for i in range(11, 17)}
        for row in report['views']:
            row.update(growth_bytes=0, sample=None, recording_now=False)
        original = copy.deepcopy(report)
        adapted = adapt_collector(report, p, 1)
        self.assertEqual(report, original)
        self.assertTrue(all(v['recording_policy'] == 'continuous' for d in adapted['devices'] for v in d['views']))
        result = advance(p, None, {'report': adapted, 'receipt': {'authenticated': True, 'source': 'trusted_collector',
            'collector_sha256': p['collector_sha256'], 'report_sha256': digest(adapted), 'received_at': BOOT + 1001}}, BOOT + 1001)
        self.assertFalse(result['baseline_established'])
        self.assertEqual(result['status'], 'unknown')
        self.assertTrue(all(v['status'] == 'unknown' for v in result['current_view_measurements'].values()))

    def test_unknown_growth_and_missing_mp4_remain_unknown_without_dropping_view(self):
        p, report = collector_fixture()
        report['views'][-1].update(growth_measured=False, growth_bytes=None, sample=None)
        adapted = adapt_collector(report, p, 1)
        self.assertFalse(adapted['inventory_complete'])
        view = next(v for d in adapted['devices'] for v in d['views'] if v['view_id'] == report['inventory']['view_digests']['16'])
        self.assertIsNone(view['decode_verified']); self.assertFalse(view['identity_observed'])
        self.assertEqual(sum(len(d['views']) for d in adapted['devices']), 6)

    def test_current_recorder_flag_unknown_is_not_promoted_by_adapter(self):
        p, report = collector_fixture()
        report['views'][0]['recording_now'] = None
        adapted = adapt_collector(report, p, 1)
        view = next(v for d in adapted['devices'] for v in d['views'] if v['view_id'] == report['inventory']['view_digests']['11'])
        self.assertIsNone(view['recording_now'])
        result = advance(p, None, {'report': adapted, 'receipt': {'authenticated': True, 'source': 'trusted_collector',
                         'collector_sha256': p['collector_sha256'], 'report_sha256': digest(adapted),
                         'received_at': BOOT + 1001}}, BOOT + 1001)
        self.assertEqual(result['current_view_measurements'][view['view_id']]['status'], 'unknown')

    def test_sei_diagnostics_are_preserved_without_weakening_warning_gate(self):
        p, report = collector_fixture()
        report['views'][0]['diagnostic_categories'] = {'sei_truncated': 7, 'repeated_diagnostic_lines': 3}
        adapted = adapt_collector(report, p, 1)
        result = advance(p, None, {'report': adapted, 'receipt': {'authenticated': True, 'source': 'trusted_collector',
                         'collector_sha256': p['collector_sha256'], 'report_sha256': digest(adapted),
                         'received_at': BOOT + 1001}}, BOOT + 1001)
        sample = result['current_view_measurements'][report['inventory']['view_digests']['11']]
        self.assertEqual(sample['status'], 'unknown')
        self.assertEqual(sample['diagnostic_categories']['sei_truncated'], 7)

    def test_source_witness_forms_inventory_independently_of_buffered_recording(self):
        p, report = collector_fixture(end=40)
        def source_only(value):
            for row in value['views']:
                row.update(source_observed=True, growth_measured=True, growth_bytes=0,
                           sample=None, recording_now=False)
        source_only(report)
        first = adapt_collector(report, p, 1)
        self.assertTrue(first['inventory_complete'])
        envelope = lambda r, received: {'report': r, 'receipt': {'authenticated': True, 'source': 'trusted_collector',
            'collector_sha256': p['collector_sha256'], 'report_sha256': digest(r), 'received_at': received}}
        captured = advance(p, None, envelope(first, BOOT + 41), BOOT + 41)
        _, later = collector_fixture(end=345); source_only(later)
        second = adapt_collector(later, p, 2)
        qualified_inventory = advance(p, captured['state'], envelope(second, BOOT + 346), BOOT + 346)
        self.assertTrue(qualified_inventory['baseline_established'])
        self.assertEqual(qualified_inventory['status'], 'unknown')
        self.assertTrue(all(v['status'] == 'unknown' for v in qualified_inventory['current_view_measurements'].values()))
        self.assertTrue(all(v['source_observed'] for v in qualified_inventory['current_view_measurements'].values()))

    def test_absent_false_or_nonboolean_witness_cannot_invent_source_presence(self):
        p, report = collector_fixture()
        report['views'][0].update(growth_bytes=0)
        for witness in ('absent', False):
            value = copy.deepcopy(report)
            if witness != 'absent': value['views'][0]['source_observed'] = witness
            self.assertFalse(adapt_collector(value, p, 1)['inventory_complete'])
        for witness in ('true', 1, None):
            value = copy.deepcopy(report); value['views'][0]['source_observed'] = witness
            with self.assertRaisesRegex(ValueError, 'not_boolean'): adapt_collector(value, p, 1)

    def test_policy_storage_boot_operational_or_source_drift_rejected(self):
        p, report = collector_fixture()
        changes = [lambda r: r.update(system='sentry-ser5'), lambda r: r.update(policy_sha256='f' * 64),
                   lambda r: r.update(operational_binding_sha256='f' * 64), lambda r: r.update(configuration_unchanged=False),
                   lambda r: r.update(window_still_active=False), lambda r: r['instance'].update(recorder_pid=112),
                   lambda r: r['inventory'].update(storage_sha256='f' * 64)]
        for change in changes:
            candidate = copy.deepcopy(report); change(candidate)
            with self.assertRaises(ValueError): adapt_collector(candidate, p, 1)

    def test_short_growth_unfinalized_mp4_and_future_playback_rejected(self):
        p, report = collector_fixture()
        changes = [lambda r: r['views'][0].update(growth_started_at=stamp(BOOT + 990)),
                   lambda r: r['views'][-1]['sample'].update(closed_fd_verified=False),
                   lambda r: r['views'][0]['sample'].update(recording_started_at=stamp(BOOT + 1001))]
        for change in changes:
            candidate = copy.deepcopy(report); change(candidate)
            with self.assertRaises(ValueError): adapt_collector(candidate, p, 1)

    def test_equal_count_duplicate_or_moved_mapping_cannot_pass_adapter(self):
        p, report = collector_fixture()
        duplicate = copy.deepcopy(report); duplicate['views'][1]['id'] = duplicate['views'][0]['id']
        with self.assertRaises(ValueError): adapt_collector(duplicate, p, 1)
        duplicate = copy.deepcopy(report)
        first, second = list(duplicate['inventory']['device_groups'])[:2]
        duplicate['inventory']['device_groups'][first] = duplicate['inventory']['device_groups'][second]
        with self.assertRaises(ValueError): adapt_collector(duplicate, p, 1)


if __name__ == '__main__':
    unittest.main()
