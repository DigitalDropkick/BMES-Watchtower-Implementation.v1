"""Synthetic finite baseline collection, using actual growth and schema logic."""
import copy
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import Mock, patch

from recovery import argus_baseline_recording as collector
from recovery import boot_inventory as core
from recovery.staged import argus_normal_guard as normal
from recovery.tests.test_boot_inventory import BOOT, opaque, policy as core_policy, envelope, signed_change
from recovery.tests.test_boot_inventory_capture import roster


def setup(count=4, dual=False, normal_receiver=False):
    p = ({**normal.DEFAULT_POLICY, **core_policy(), 'disable_file': '/synthetic-argus-not-present/OBSERVATION_DISABLED'}
         if normal_receiver else core_policy())
    manifest = collector.sources()
    p['collector_sha256'] = core.digest(manifest)
    def passive(r):
        for device in r['devices']:
            for view in device['views']:
                view.update(source_observed=True, growth_bytes=None, growth_measured=None,
                            decoded_frames=None, decode_verified=None, recording_now=None, media_observed_at=None)
    first = core.advance(p, None, signed_change(envelope(p, count=count, double_view=dual), passive), BOOT + 42)
    frozen = core.advance(p, first['state'], signed_change(envelope(p, end=345, sequence=2, count=count, double_view=dual), passive), BOOT + 347)['state']
    instance = {'boot_id': frozen['boot_id'], 'boot_started_at': BOOT, 'recorder_pid': 42,
                'recorder_start_ticks': 1200, 'recorder_started_at': BOOT + 12}
    views, cameras = {}, {}
    for number, view in enumerate(v for vs in frozen['baseline'].values() for v in vs):
        slot = 31 + number  # Deliberately not11–16; encoded is deliberately not16.
        views[slot] = {'view_id': view, 'enabled': True, 'prebuffer': 0, 'segment_seconds': 900,
                       'encoder': 'Encode' if number == 0 else 'Raw Live', 'recording_policy': 'continuous'}
        cameras[slot] = {'id': slot, 'media': '/synthetic-private/media', 'directory': str(slot)}
    # An enabled historical camera not in the frozen cohort must not be admitted.
    views[99] = {'view_id': opaque('unused-legacy'), 'enabled': True, 'prebuffer': 0, 'segment_seconds': 900,
                 'encoder': 'Raw Live', 'recording_policy': 'continuous'}
    cameras[99] = {'id': 99, 'media': '/synthetic-private/media', 'directory': '99'}
    meta = {'instance': instance, 'configuration_sha256': p['inventory_sha256'], 'storage_sha256': p['storage_sha256'],
            'host_sha256': p['host_sha256'], 'recorder_config_sha256': opaque('config'),
            'storage': {'mount_verified': True, 'free_percent': 75, 'available_bytes': 75, 'total_bytes': 100},
            'views': views, 'cameras': cameras}
    cp = {**collector.DEFAULT_POLICY, 'mode': 'observe', 'policy_status': 'APPROVED', 'approval': True,
          'evaluator_policy': p, 'source_sha256': manifest, 'machine_sha256': opaque('machine'),
          'recorder_instance_sha256': core.digest(instance),
          'recorder_config_sha256': meta['recorder_config_sha256'], 'issued_at': BOOT + 346,
          'expires_at': BOOT + 600, 'disable_file': '/run/bmes-argus-baseline-' + 'a' * 32 + '/OBSERVATION_DISABLED'}
    return cp, frozen, meta


class Host:
    def __init__(self, meta):
        self.meta = copy.deepcopy(meta)
        self.time = BOOT + 347
        self.snapshots = []
        self.samples = []
        self.missing = set()
        self.zero_growth = set()
        self.bad_decode = set()
        self.stopped = set()
        self.metadata_count = 0
        self.final_mutation = None

    def metadata(self, expected):
        self.metadata_count += 1
        if self.metadata_count == 2 and self.final_mutation:
            self.final_mutation(self.meta)
        return copy.deepcopy(self.meta)

    def clock(self):
        return self.time

    def sleep(self, seconds):
        self.time += seconds

    def snapshot(self, camera, budget, prior=None):
        slot = camera['id']; self.snapshots.append((slot, prior is not None))
        if slot in self.missing:
            raise PermissionError('private-path-must-not-leak')
        format_ = self.meta['views'][slot]['encoder']
        amount = 100 if prior is None or slot in self.zero_growth else 150
        return {'same': {'size': amount, 'inode': (1, slot), 'indexed_bytes': amount,
            'indexed': True, 'birth_at': None, 'created': BOOT + 300, 'duration': 30,
            'path': Path('/private/clip.mp4' if format_ == 'Encode' else '/private/clip.mkv')}}

    def status(self):
        return {slot: slot not in self.stopped for slot in self.meta['cameras']}

    def sample(self, clip, format_, pid, budget, warnings, diagnostics, clock):
        self.samples.append((format_, clip['path'].suffix))
        if len(self.samples) in self.bad_decode:
            warnings['other'] += 1; diagnostics['sei_truncated'] += 1
            raise ValueError('sample_unverified')
        return {'container': format_, 'zero_buffer': True, 'closed_fd_verified': format_ == 'encoded_mp4',
                'recording_started_at': collector.recording.stamp(BOOT + 300),
                'sample_offset_seconds': 10, 'decoded_frames': 20,
                'checked_at': collector.recording.stamp(clock())}


def collect(cp, state, host):
    return collector.collect_baseline(cp, state, 3, host=host, clock=host.clock, monotonic=host.clock, sleep=host.sleep)


class BaselineRecordingTests(unittest.TestCase):
    def test_disabled_does_not_touch_state_host_files_or_clock(self):
        with patch.object(collector, 'ActualHost', side_effect=AssertionError), \
             patch.object(collector, 'sources', side_effect=AssertionError):
            result = collector.collect_baseline(collector.DEFAULT_POLICY, None, None, clock=Mock(side_effect=AssertionError))
        self.assertEqual(result, {'disabled': True, 'report_ready': False})

    def test_four_device_frozen_cohort_uses_actual_formats_and_omits_no_expected_view(self):
        cp, state, meta = setup()
        host = Host(meta); result = collect(cp, state, host)
        self.assertTrue(result['report_ready'])
        self.assertEqual(len(result['evidence']['devices']), 4)
        self.assertEqual(sum(len(d['views']) for d in result['evidence']['devices']), 4)
        self.assertEqual(result['evidence']['sequence'], 3)
        self.assertNotIn(99, [slot for slot, _ in host.snapshots])
        self.assertEqual(host.samples[0], ('encoded_mp4', '.mp4'))
        self.assertTrue(all(format_ == 'raw_mkv' for format_, _ in host.samples[1:]))
        self.assertEqual(state['last_sequence'], 2)
        e = result['evidence']
        verified = core.advance(cp['evaluator_policy'], state, {'report': e, 'receipt': {
            'authenticated': True, 'source': 'trusted_collector', 'collector_sha256': e['collector_sha256'],
            'report_sha256': core.digest(e), 'received_at': host.clock() + 1}}, host.clock() + 1)
        self.assertEqual(verified['status'], 'qualified_sampled')
        self.assertIn('no intake', result['claim'])

    def test_five_devices_six_views_preserve_dual_identity(self):
        cp, state, meta = setup(5, True)
        result = collect(cp, state, Host(meta))
        self.assertEqual([len(d['views']) for d in result['evidence']['devices']].count(2), 1)
        self.assertEqual(len(result['evidence']['devices']), 5)

    def test_four_physical_devices_can_have_five_views_without_count_relaxation(self):
        cp, state, meta = setup(4, True)
        result = collect(cp, state, Host(meta))
        self.assertEqual(len(result['evidence']['devices']), 4)
        self.assertEqual(sum(len(d['views']) for d in result['evidence']['devices']), 5)
        self.assertEqual(cp['evaluator_policy']['min_devices'], 4)

    def test_missing_recordings_remain_expected_unknown_not_removed(self):
        cp, state, meta = setup()
        host = Host(meta); host.missing.add(32)
        result = collect(cp, state, host)
        rows = {v['view_id']: v for d in result['evidence']['devices'] for v in d['views']}
        missing = rows[meta['views'][32]['view_id']]
        self.assertEqual(len(rows), 4)
        self.assertIsNone(missing['growth_bytes']); self.assertIsNone(missing['decoded_frames'])
        self.assertTrue(missing['identity_observed']); self.assertTrue(result['evidence']['inventory_complete'])
        self.assertNotIn('source_observed', missing)
        self.assertEqual(result['baseline_sha256'], core.digest(state['baseline']))
        self.assertNotIn('private-path-must-not-leak', str(result))

    def test_zero_growth_false_recording_and_decoder_warning_remain_truthful(self):
        cp, state, meta = setup()
        host = Host(meta); host.zero_growth.add(32); host.stopped.add(33); host.bad_decode.add(4)
        result = collect(cp, state, host)
        rows = {v['view_id']: v for d in result['evidence']['devices'] for v in d['views']}
        self.assertEqual(rows[meta['views'][32]['view_id']]['growth_bytes'], 0)
        self.assertTrue(rows[meta['views'][32]['view_id']]['identity_observed'])
        self.assertFalse(rows[meta['views'][33]['view_id']]['recording_now'])
        warning = rows[meta['views'][34]['view_id']]
        self.assertIsNone(warning['decode_verified'])
        self.assertEqual(warning['diagnostic_categories']['sei_truncated'], 1)
        self.assertEqual(warning['warning_counts']['other'], 1)

    def test_defensive_missing_definition_or_unsupported_format_keeps_unknown_row(self):
        for change in ('missing', 'format', 'buffer'):
            cp, state, meta = setup()
            if change == 'missing':
                meta['views'].pop(32)
            elif change == 'format':
                meta['views'][32]['encoder'] = 'Unverified Format'
            else:
                meta['views'][32]['prebuffer'] = 5
            result = collect(cp, state, Host(meta))
            rows = [v for d in result['evidence']['devices'] for v in d['views']]
            self.assertEqual(len(rows), 4)
            self.assertEqual(sum(v['growth_bytes'] is None for v in rows), 1)
            self.assertEqual(sum(v['identity_observed'] is False for v in rows), change == 'missing')

    def test_real_producer_to_normal_guard_distinguishes_confirmed_stop_from_missing_measurement(self):
        for failure, expected_field in [('confirmed-stop', 'field_degraded'), ('missing-growth', 'unknown'),
                                         ('all-missing-growth', 'unknown'), ('missing-definition', 'unknown')]:
            with self.subTest(failure=failure), sqlite3.connect(':memory:') as db:
                cp, _, meta = setup(normal_receiver=True)
                p = cp['evaluator_policy']; wrapper_policy = {normal.SECTION: p}
                db.execute('CREATE TABLE operational_state(scope TEXT,state TEXT,changed_at TEXT)')
                db.execute('INSERT INTO operational_state VALUES (?,?,?)',
                           ('blue_moon:argus-ser5', 'DEPLOYED', p['operational_state_changed_at']))
                normal.initialize(db); db.commit()
                def send(kind, evidence, now):
                    payload = {'system_id': normal.SYSTEM, 'contract': normal.CONTRACT, 'kind': kind,
                        'observed_at': normal.stamp(evidence['observed_at']),
                        'recorder_instance_sha256': cp['recorder_instance_sha256'], 'evidence': evidence}
                    db.execute('BEGIN IMMEDIATE')
                    result = normal.ingest_authenticated(db, payload, wrapper_policy, normal.stamp(now),
                        raw_body=json.dumps(payload, sort_keys=True).encode())
                    db.commit(); self.assertTrue(result['accepted']); return result
                for end, sequence in [(40, 1), (345, 2)]:
                    evidence = roster(p, end=end, sequence=sequence)['report']
                    evidence['recorder_instance_sha256'] = cp['recorder_instance_sha256']
                    for witness in evidence['witnesses']:
                        witness['recorder_instance_sha256'] = cp['recorder_instance_sha256']
                    send('boot_roster', evidence, BOOT + end + 1)
                state = json.loads(normal._row(db)['state_json'])
                before = copy.deepcopy(state['baseline'])
                if failure == 'missing-definition':
                    meta['views'].pop(31)
                host = Host(meta); host.stopped.add(31)
                if failure == 'confirmed-stop':
                    host.zero_growth.add(31)
                elif failure == 'missing-growth':
                    host.missing.add(31)
                elif failure == 'all-missing-growth':
                    host.missing.update([31, 32, 33, 34])
                produced = collect(cp, state, host)
                accepted = send('recording', produced['evidence'], host.clock() + 1)
                self.assertEqual(normal.guard(db, normal.SYSTEM, wrapper_policy, host.clock() + 1)[0], expected_field)
                self.assertEqual(json.loads(normal._row(db)['state_json'])['baseline'], before)
                self.assertEqual(sum(len(d['views']) for d in produced['evidence']['devices']), 4)
                if failure == 'confirmed-stop':
                    self.assertEqual(accepted['reason'], 'incomplete_recording_evidence')
                self.assertEqual(db.execute('SELECT count(*) FROM argus_normal_reports').fetchone()[0], 3)
                after = json.loads(normal._row(db)['state_json'])
                with self.assertRaisesRegex(ValueError, 'fresh_exact_passive_roster_required'):
                    collector.validate_policy(cp, after, 4, host.clock() + 1)

    def test_recording_state_cannot_replace_fresh_passive_roster(self):
        cp, state, meta = setup()
        for edit in (lambda s: s.update(last_reason='fresh_exact_boot_inventory'),
                     lambda s: next(iter(s['last_samples'].values())).update(source_observed=False),
                     lambda s: next(iter(s['last_samples'].values())).update(growth_bytes=100)):
            modified = copy.deepcopy(state); edit(modified)
            host = Host(meta)
            with self.assertRaisesRegex(ValueError, 'fresh_exact_passive_roster_required'):
                collect(cp, modified, host)
            self.assertEqual(host.metadata_count, 0)

    def test_new_roster_arrival_or_missing_view_blocks_collection_without_rebaselining(self):
        cp, state, meta = setup()
        for extra in (False, True):
            modified = copy.deepcopy(state)
            if extra:
                modified['last_samples'][opaque('new-arrival')] = copy.deepcopy(next(iter(modified['last_samples'].values())))
            else:
                modified['last_samples'].pop(next(iter(modified['last_samples'])))
            with self.assertRaisesRegex(ValueError, 'fresh_exact_passive_roster_required'):
                collect(cp, modified, Host(meta))
            self.assertEqual(modified['baseline'], state['baseline'])

    def test_wrong_sequence_source_and_stale_roster_fail_before_host_reads(self):
        cp, state, meta = setup()
        for sequence in (2, 4, True):
            host = Host(meta)
            with self.assertRaisesRegex(ValueError, 'shared_next_sequence_required'):
                collector.collect_baseline(cp, state, sequence, host=host, clock=host.clock)
            self.assertEqual(host.metadata_count, 0)
        wrong = copy.deepcopy(cp); wrong['source_sha256']['argus_recording'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'source_drift'):
            collect(wrong, state, Host(meta))
        late = Host(meta); late.time += 180
        with self.assertRaisesRegex(ValueError, 'passive_roster_expired'):
            collect(cp, state, late)

    def test_shared_source_manifest_allows_only_verified_known_superset(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            original = Path(collector.__file__).parent
            for name in collector.SOURCE_MODULES:
                (root / (name + '.py')).write_bytes((original / (name + '.py')).read_bytes())
            (root / 'argus_startup_supervisor.py').write_text('# synthetic additional reviewed module\n')
            with patch.object(collector, '__file__', str(root / 'argus_baseline_recording.py')):
                manifest = collector.sources(('argus_startup_supervisor',))
                collector.verify_sources(manifest)
                bad = dict(manifest); bad['argus_startup_supervisor'] = '0' * 64
                with self.assertRaisesRegex(ValueError, 'source_drift'):
                    collector.verify_sources(bad)
                with self.assertRaisesRegex(ValueError, 'source_drift'):
                    collector.verify_sources({**manifest, '../../etc/shadow': '0' * 64})

    def test_boot_storage_configuration_process_and_config_drift_stop_intake(self):
        mutations = [lambda m: m.update(storage_sha256='0' * 64),
                     lambda m: m.update(configuration_sha256='0' * 64),
                     lambda m: m['instance'].update(boot_id='different'),
                     lambda m: m['instance'].update(recorder_start_ticks=1300),
                     lambda m: m.update(recorder_config_sha256='0' * 64)]
        for mutation in mutations:
            cp, state, meta = setup()
            host = Host(meta); host.final_mutation = mutation
            with self.assertRaises(ValueError):
                collect(cp, state, host)

    def test_deadline_is_not_extended_to_finish_collection(self):
        cp, state, meta = setup(); cp['expires_at'] = BOOT + 370
        host = Host(meta)
        with self.assertRaisesRegex(ValueError, 'baseline_window_headroom_insufficient'):
            collect(cp, state, host)
        self.assertEqual(cp['expires_at'], BOOT + 370)
        self.assertEqual(host.metadata_count, 0)

    def test_old_playable_media_cannot_be_relabelled_fresh_by_new_growth(self):
        cp, state, meta = setup()
        host = Host(meta)
        original = host.sample
        def old(*args):
            value = original(*args)
            value['recording_started_at'] = collector.recording.stamp(BOOT - 1300)
            return value
        host.sample = old
        result = collect(cp, state, host)
        self.assertTrue(all(v['growth_bytes'] > 0 and v['decoded_frames'] is None
                            for d in result['evidence']['devices'] for v in d['views']))

    def test_cancel_or_resource_overrun_does_not_emit_a_late_report(self):
        cp, state, meta = setup()
        host = Host(meta)
        with patch.object(Path, 'exists', side_effect=[False, True]):
            with self.assertRaisesRegex(ValueError, 'baseline_window_or_roster_expired'):
                collect(cp, state, host)
        host = Host(meta)
        host.sleep = lambda _: setattr(host, 'time', host.time + 80)
        with self.assertRaisesRegex(ValueError, 'baseline_window_or_roster_expired'):
            collect(cp, state, host)

    def test_carried_passive_identity_cannot_outlive_180_second_age_during_collection(self):
        cp, state, meta = setup()
        host = Host(meta); host.time = BOOT + 500  #155s after accepted passive observation.
        with self.assertRaisesRegex(ValueError, 'baseline_window_or_roster_expired'):
            collect(cp, state, host)  #Ends at190s; no ready report is returned.

    def test_actual_sample_dispatches_by_metadata_format_not_camera_slot(self):
        actual = object.__new__(collector.ActualHost)
        budget = collector.recording.Budget(monotonic=lambda: 0)
        warnings, diagnostics = {}, {}
        for format_, suffix in [('raw_mkv', '.mkv'), ('encoded_mp4', '.mp4')]:
            raw = Mock(return_value={'container': 'raw_mkv'})
            encoded = Mock(return_value={'container': 'encoded_mp4'})
            clip = {'path': Path('/synthetic/private' + suffix)}
            with patch.object(collector.recording, 'raw_sample', raw), patch.object(collector.recording, 'sample_mp4', encoded):
                value = actual.sample(clip, format_, 42, budget, warnings, diagnostics, lambda: BOOT)
            self.assertEqual(value['container'], format_)
            self.assertEqual(raw.call_count, format_ == 'raw_mkv')
            self.assertEqual(encoded.call_count, format_ == 'encoded_mp4')
        with self.assertRaisesRegex(ValueError, 'sample_format_mismatch'):
            actual.sample({'path': Path('/private/old.mp4')}, 'raw_mkv', 42, budget, warnings, diagnostics, lambda: BOOT)

    def test_actual_metadata_storage_mapping_is_bracketed_against_config_changes(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary); (root / 'Media/XML').mkdir(parents=True)
            objects = {'Version': 7190, 'schedule': {'entries': []}, 'cameras': [{
                'id': 31, 'directory': '31', 'settings': {'active': True, 'schedule': True, 'directoryIndex': 1,
                    'onvifident': 'http://192.0.2.2/onvif'},
                'detector': {'recordmode': 6}, 'recorder': {'buffer': 0, 'maxrecordtime': 900, 'recording': True},
                'gpuNew': {'encoderMethod': 'Encode'}}]}
            config = {'ServerPort': 8090, 'MediaDirectories': [{'ID': 1, 'Entry': str(root / 'recordings')}]}
            (root / 'Media/XML/objects.json').write_text(json.dumps(objects))
            config_path = root / 'Media/XML/config.json'; config_path.write_text(json.dumps(config))
            expected = {collector.presence.configuration(objects)['views'][31]['view_id']}
            actual = object.__new__(collector.ActualHost)
            instance = setup()[2]['instance']
            actual.reader = Mock(); actual.reader.instance.return_value = instance; actual.reader.end = float('inf')
            disk = {'identity': {'uuid': 'synthetic-volume'}, 'free_percent': 75, 'available_bytes': 75, 'total_bytes': 100}
            with patch.object(collector.recording, 'ROOT', root), patch.object(collector.recording, 'disk', return_value=disk) as probe:
                result = actual.metadata(expected)
                self.assertEqual(result['views'][31]['encoder'], 'Encode')
                self.assertEqual(result['views'][31]['recording_policy'], 'continuous')
                self.assertEqual(probe.call_count, 1)
                calls = 0
                def identity():
                    nonlocal calls
                    calls += 1
                    if calls == 2:
                        config['ServerPort'] = 8091; config_path.write_text(json.dumps(config))
                    return instance
                actual.reader.instance.side_effect = identity
                with self.assertRaisesRegex(ValueError, 'baseline_metadata_changed_during_read'):
                    actual.metadata(expected)


if __name__ == '__main__':
    unittest.main()
