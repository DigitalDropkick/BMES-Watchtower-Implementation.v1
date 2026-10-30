"""Synthetic passive-roster contracts; no physical camera or live boot proof."""
import copy
import json
import unittest

from recovery import boot_inventory as core
from recovery import boot_inventory_capture as capture
from recovery.tests.test_boot_inventory import BOOT, BOOT_ID, opaque, policy as base_policy


def policy(min_devices=4):
    return {**capture.DEFAULT_POLICY, **base_policy(min_devices)}


def roster(p, *, end=40, sequence=1, count=4, dual=False, boot=BOOT, boot_id=BOOT_ID):
    report = {key: p[key] for key in capture.BINDINGS}
    report.update(schema_version=1, contract=capture.CONTRACT, configuration_unchanged=True,
                  boot_identity_verified=True, boot_id=boot_id, boot_started_at=boot,
                  sequence=sequence, recorder_instance_sha256=opaque('recorder-instance'),
                  measurement_started_at=boot + end - 35, observed_at=boot + end,
                  storage={'mount_verified': True, 'free_percent': 75,
                           'available_bytes': 750000, 'total_bytes': 1000000},
                  configured_views=[], witnesses=[])
    for device in range(count):
        for view in range(2 if dual and device == 0 else 1):
            descriptor = {'slot': 11 + len(report['configured_views']), 'enabled': True,
                          'device_id': opaque('physical-' + str(device)),
                          'view_id': opaque('view-' + str(device) + '-' + str(view)),
                          'source_address_id': opaque('address-' + str(device)),
                          'stream_id': opaque('stream-' + str(device) + '-' + str(view)),
                          'recording_policy': 'continuous'}
            report['configured_views'].append(descriptor)
            report['witnesses'].append({key: descriptor[key] for key in
                                       ('slot', 'device_id', 'view_id', 'source_address_id', 'stream_id')})
            report['witnesses'][-1].update(
                recorder_instance_sha256=report['recorder_instance_sha256'],
                socket_owner_verified=True, on_link_identity_verified=True,
                connected_at_start=True, connected_at_end=True,
                connecting_at_start=False, connecting_at_end=False,
                received_bytes_start=1000, received_bytes_end=2500,
                socket_byte_scope='physical_source_address',
                started_at=report['measurement_started_at'], observed_at=report['observed_at'])
    # Legacy enabled entries are explicitly unadmitted, not silently removed or
    # mistaken for required physical devices from a different deployment.
    for slot, enabled in [(4, True), (7, True), (18, True), (20, False)]:
        report['configured_views'].append({'slot': slot, 'enabled': enabled, 'device_id': None,
            'view_id': opaque('legacy-' + str(slot)), 'source_address_id': None,
            'stream_id': None, 'recording_policy': 'unknown'})
    return resign({'report': report, 'receipt': {
        'authenticated': True, 'source': 'trusted_collector', 'collector_sha256': p['collector_sha256'],
        'received_at': boot + end + 1}})


def resign(envelope):
    envelope['receipt']['report_sha256'] = core.digest(envelope['report'])
    return envelope


def changed(envelope, change):
    copied = copy.deepcopy(envelope)
    change(copied['report'])
    return resign(copied)


def form(p=None, **kwargs):
    p = p or policy()
    first = capture.advance_capture(p, None, roster(p, **kwargs), BOOT + 42)
    later = capture.advance_capture(p, first['state'], roster(p, end=345, sequence=2, **kwargs), BOOT + 347)
    return p, first, later


class BootInventoryCaptureTests(unittest.TestCase):
    def test_default_is_disabled_with_explicit_proposed_minimum(self):
        self.assertEqual(capture.DEFAULT_POLICY['mode'], 'disabled')
        self.assertEqual(capture.DEFAULT_POLICY['policy_status'], 'PROPOSED')
        self.assertEqual(capture.DEFAULT_POLICY['min_devices'], 4)
        self.assertFalse(capture.advance_capture(capture.DEFAULT_POLICY, None, {}, BOOT)['baseline_established'])
        p = policy(1)
        self.assertTrue(form(p, count=1)[2]['baseline_established'])

    def test_observed_cohort_retains_unused_enabled_slots_without_admitting_them(self):
        p, first, later = form()
        c = later['classification']
        self.assertEqual(c['candidate_slots'], [11, 12, 13, 14])
        self.assertEqual(c['enabled_slots'], [4, 7, 11, 12, 13, 14, 18])
        self.assertEqual(c['configured_slots'], [4, 7, 11, 12, 13, 14, 18, 20])
        self.assertEqual(c['unadmitted_slots'], [
            {'slot': 4, 'reason': 'presence_not_witnessed'},
            {'slot': 7, 'reason': 'presence_not_witnessed'},
            {'slot': 18, 'reason': 'presence_not_witnessed'},
            {'slot': 20, 'reason': 'configured_disabled'}])
        self.assertTrue(later['baseline_established'])
        self.assertIsNone(first['classification']['expected_device_views'])
        self.assertEqual(c['expected_device_views'], later['state']['baseline'])
        self.assertIn('already absent or failed before boot', c['coverage_limit'])

    def test_presence_gate_does_not_assert_recording_or_continuous_policy(self):
        p = policy()
        first = capture.advance_capture(p, None, changed(roster(p), lambda r:
            r['configured_views'][0].update(recording_policy='other')), BOOT + 42)
        second = capture.advance_capture(p, first['state'], changed(roster(p, end=345, sequence=2), lambda r:
            r['configured_views'][0].update(recording_policy='other')), BOOT + 347)
        self.assertTrue(second['baseline_established'])
        self.assertEqual(second['status'], 'unknown')
        self.assertEqual(second['reason'], 'incomplete_recording_evidence')
        self.assertTrue(all(v['status'] == 'unknown' and v['source_observed'] is True
                            and v['growth_bytes'] is None and v['decoded_frames'] is None
                            for v in second['current_view_measurements'].values()))
        self.assertTrue(all(v['recording_now'] is None for v in second['current_view_measurements'].values()))

    def test_five_physical_devices_and_six_views_freeze_exactly(self):
        _, first, later = form(count=5, dual=True)
        self.assertEqual(len(later['state']['baseline']), 5)
        self.assertEqual(sum(map(len, later['state']['baseline'].values())), 6)
        self.assertEqual(first['state']['boot_inventory'], later['state']['baseline'])

    def test_gate_survives_serialization_and_cannot_be_reset_by_replay(self):
        p, first, later = form()
        state = json.loads(json.dumps(first['state']))
        replay = capture.advance_capture(p, state, roster(p), BOOT + 80)
        self.assertEqual(replay['reason'], 'replayed_or_out_of_order_report')
        self.assertEqual(replay['state']['qualification_due_at'], BOOT + 341)
        early = capture.advance_capture(p, state, roster(p, end=340, sequence=2), BOOT + 342)
        self.assertFalse(early['baseline_established'])
        self.assertTrue(later['baseline_established'])

    def test_late_current_observation_never_invents_boot_capture(self):
        p = policy()
        first = capture.advance_capture(p, None, roster(p, end=500), BOOT + 502)
        next_ = capture.advance_capture(p, first['state'], roster(p, end=850, sequence=2), BOOT + 852)
        self.assertFalse(next_['baseline_established'])
        self.assertEqual(next_['reason'], 'no_authenticated_boot_capture')
        self.assertFalse(first['classification']['initial_capture_within_boot_window'])

    def test_incomplete_first_checkin_does_not_renew_clock_when_early_roster_arrives(self):
        p = policy()
        incomplete = changed(roster(p), lambda r: r.update(witnesses=[]))
        first = capture.advance_capture(p, None, incomplete, BOOT + 42)
        later = capture.advance_capture(p, first['state'], roster(p, end=100, sequence=2), BOOT + 102)
        self.assertIsNone(first['state']['boot_inventory'])
        self.assertIsNotNone(later['state']['boot_inventory'])
        self.assertEqual(later['state']['qualification_due_at'], BOOT + 341)

    def test_dropouts_and_arrivals_never_shrink_or_grow_frozen_baseline(self):
        p, _, ready = form()
        for count in (3, 5):
            with self.subTest(count=count):
                current = capture.advance_capture(p, ready['state'], roster(p, end=400, sequence=3, count=count), BOOT + 402)
                self.assertEqual(current['status'], 'unknown')
                self.assertEqual(current['reason'], 'device_or_view_set_changed')
                self.assertEqual(current['state']['baseline'], ready['state']['baseline'])
                self.assertTrue(current['differences']['missing_devices'] or current['differences']['extra_devices'])

    def test_same_count_replacement_device_or_view_does_not_match(self):
        p, _, ready = form()
        for key in ('device_id', 'view_id'):
            def replace(report):
                report['configured_views'][0][key] = opaque('replacement')
                report['witnesses'][0][key] = opaque('replacement')
            result = capture.advance_capture(p, ready['state'], changed(roster(p, end=400, sequence=3), replace), BOOT + 402)
            self.assertEqual(result['reason'], 'device_or_view_set_changed')
            self.assertEqual(result['state']['baseline'], ready['state']['baseline'])

    def test_new_boot_requires_new_gate_and_retains_prior_audit(self):
        p, _, ready = form(count=5, dual=True)
        new_id = 'bc5207b0-8b51-45c6-b1b6-b554d91bb647'
        newer = roster(p, boot=BOOT + 1000, boot_id=new_id, count=4)
        result = capture.advance_capture(p, ready['state'], newer, BOOT + 1042)
        self.assertFalse(result['baseline_established'])
        self.assertEqual(result['state']['qualification_due_at'], BOOT + 1341)
        self.assertEqual(result['previous_boot_state'], ready['state'])
        old = capture.advance_capture(p, result['state'], roster(p, end=1200, sequence=3), BOOT + 1202)
        self.assertEqual(old['reason'], 'old_boot_replayed')

    def test_duplicate_address_different_device_and_duplicate_stream_are_rejected(self):
        p = policy()
        def address_conflict(r):
            r['configured_views'][1]['source_address_id'] = r['configured_views'][0]['source_address_id']
            r['witnesses'][1]['source_address_id'] = r['witnesses'][0]['source_address_id']
        with self.assertRaisesRegex(ValueError, 'duplicate_address_with_conflicting_device_identity'):
            capture.project(p, changed(roster(p), address_conflict), BOOT + 42)
        def stream_duplicate(r):
            r['configured_views'][1]['stream_id'] = r['configured_views'][0]['stream_id']
            r['witnesses'][1]['stream_id'] = r['witnesses'][0]['stream_id']
        with self.assertRaisesRegex(ValueError, 'duplicate_stream_is_not_an_extra_view'):
            capture.project(p, changed(roster(p, count=5, dual=True), stream_duplicate), BOOT + 42)

    def test_ambiguous_device_addresses_are_rejected_not_double_counted(self):
        p = policy()
        def ambiguous(r):
            r['configured_views'][1]['device_id'] = r['configured_views'][0]['device_id']
            r['witnesses'][1]['device_id'] = r['witnesses'][0]['device_id']
        with self.assertRaisesRegex(ValueError, 'one_device_with_ambiguous_addresses'):
            capture.project(p, changed(roster(p), ambiguous), BOOT + 42)

    def test_each_passive_presence_term_is_required(self):
        p = policy()
        changes = [(key, False) for key in ('socket_owner_verified', 'on_link_identity_verified',
                   'connected_at_start', 'connected_at_end')]
        changes += [(key, True) for key in ('connecting_at_start', 'connecting_at_end')]
        changes += [('received_bytes_end', 1000)]
        for key, value in changes:
            with self.subTest(key=key):
                e = changed(roster(p), lambda r: r['witnesses'][0].update({key: value}))
                projected = capture.project(p, e, BOOT + 42)
                self.assertEqual(projected['classification']['candidate_physical_devices'], 3)
                self.assertNotIn(11, projected['classification']['candidate_slots'])
                self.assertFalse(projected['observation_envelope']['report']['inventory_complete'])

    def test_enabled_but_unwitnessed_and_witnessed_but_disabled_are_distinct(self):
        p = policy()
        e = changed(roster(p), lambda r: r['configured_views'][0].update(enabled=False))
        result = capture.project(p, e, BOOT + 42)['classification']
        self.assertIn(11, result['observed_slots'])
        self.assertNotIn(11, result['enabled_slots'])
        self.assertNotIn(11, result['candidate_slots'])
        self.assertIn({'slot': 11, 'reason': 'configured_disabled'}, result['unadmitted_slots'])

    def test_unauthenticated_tampered_stale_future_and_drift_are_rejected(self):
        p, _, ready = form()
        e = roster(p, end=400, sequence=3)
        mutations = [lambda v: v['receipt'].update(authenticated=False),
                     lambda v: v['receipt'].update(report_sha256='0' * 64),
                     lambda v: v['receipt'].update(collector_sha256='0' * 64),
                     lambda v: v['receipt'].update(received_at=BOOT + 403)]
        for mutation in mutations:
            modified = copy.deepcopy(e); mutation(modified)
            result = capture.advance_capture(p, ready['state'], modified, BOOT + 402)
            self.assertEqual(result['reason'], 'boot_roster_rejected')
            self.assertEqual(result['state']['baseline'], ready['state']['baseline'])
        self.assertEqual(capture.advance_capture(p, ready['state'], e, BOOT + 581)['reason'], 'boot_roster_rejected')
        for key in capture.BINDINGS:
            result = capture.advance_capture(p, ready['state'], changed(e, lambda r: r.update({key: 'wrong'})), BOOT + 402)
            self.assertEqual(result['reason'], 'boot_roster_rejected')

    def test_malformed_witnesses_do_not_modify_caller_or_drop_frozen_devices(self):
        p, _, ready = form()
        saved = copy.deepcopy(ready['state'])
        edits = [lambda r: r['witnesses'].append(copy.deepcopy(r['witnesses'][0])),
                 lambda r: r['witnesses'][0].update(recorder_instance_sha256='0' * 64),
                 lambda r: r['witnesses'][0].update(connected_at_start=1),
                 lambda r: r['witnesses'][0].update(received_bytes_end=999),
                 lambda r: r['witnesses'][0].update(started_at=BOOT),
                 lambda r: r['witnesses'][0].update(started_at=BOOT + 399.5),
                 lambda r: r.update(unexpected_field='not-admitted'),
                 lambda r: r.update(configuration_unchanged=False)]
        for edit in edits:
            result = capture.advance_capture(p, ready['state'], changed(roster(p, end=400, sequence=3), edit), BOOT + 402)
            self.assertEqual(result['reason'], 'boot_roster_rejected')
            self.assertEqual(result['state']['baseline'], saved['baseline'])
        self.assertEqual(ready['state'], saved)


if __name__ == '__main__':
    unittest.main()
