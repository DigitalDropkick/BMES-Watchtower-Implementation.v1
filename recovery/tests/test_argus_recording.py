import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from recovery import argus_recording as a


def clip(path, size=10, *, indexed=False, birth=None, created=900):
    path.write_bytes(b'x' * size)
    st = path.stat()
    return {'path': path, 'size': size, 'inode': (st.st_dev, st.st_ino),
            'mtime_ns': st.st_mtime_ns, 'indexed': indexed,
            'indexed_bytes': size if indexed else 0, 'birth_at': birth,
            'created': created if indexed else None, 'duration': 100 if indexed else None}


class ArgusGrowthTests(unittest.TestCase):
    def test_disabled_does_not_touch_host(self):
        with patch.object(a, 'instance', side_effect=AssertionError), patch.object(a.socket, 'gethostname', side_effect=AssertionError):
            self.assertEqual(a.collect({'mode': 'disabled'}), {'disabled': True, 'system': 'argus-ser5'})

    def test_same_unindexed_inode_grows_then_index_finalizes_without_duplicate(self):
        before = {'video.mp4': {'size': 100, 'inode': (1, 2), 'indexed_bytes': 0, 'birth_at': None}}
        after = {'video.mp4': {'size': 150, 'inode': (1, 2), 'indexed_bytes': 150, 'birth_at': None}}
        self.assertEqual(a.measured_growth(before, after, 1000, 1035), (50, 0, None))

    def test_natural_rollover_counts_new_unindexed_bytes_once(self):
        old = {'size': 100, 'inode': (1, 2), 'indexed_bytes': 0, 'birth_at': None}
        after = {'old': {**old, 'size': 120, 'indexed_bytes': 120},
                 'new': {'size': 40, 'inode': (1, 3), 'indexed_bytes': 0, 'birth_at': 1010}}
        self.assertEqual(a.measured_growth({'old': old}, after, 1000, 1035), (60, 1, None))

    def test_renamed_old_file_is_not_new_recording_growth(self):
        after = {'old-file-new-name': {'size': 500, 'inode': (1, 9), 'indexed_bytes': 500, 'birth_at': 900}}
        self.assertEqual(a.measured_growth({}, after, 1000, 1035)[2], 'unmeasured_new_index_entry')

    def test_missing_birth_time_and_truncation_remain_unknown(self):
        item = {'size': 100, 'inode': (1, 2), 'indexed_bytes': 0, 'birth_at': None}
        self.assertEqual(a.measured_growth({}, {'new': item}, 1000, 1035)[2], 'file_birth_time_unavailable')
        self.assertEqual(a.measured_growth({'same': item}, {'same': {**item, 'size': 2}}, 1000, 1035)[2], 'file_replaced_or_truncated')

    def test_snapshot_includes_unindexed_encoded_file_without_exporting_capture_time(self):
        with tempfile.TemporaryDirectory() as temporary:
            media = Path(temporary)
            base = media / 'video' / 'fixed'
            base.mkdir(parents=True)
            first = base / '16_2026-10-30_14-00-00_123.mp4'
            first.write_bytes(b'x' * 10)
            camera = {'id': 16, 'media': str(media), 'directory': 'fixed'}
            with patch.object(a, 'read_index', return_value={}):
                before = a.snapshot(media, camera, birth=Mock(side_effect=AssertionError))
                first.write_bytes(b'x' * 20)
                second = base / '16_2026-10-30_14-15-00_456.mp4'
                second.write_bytes(b'x' * 5)
                after = a.snapshot(media, camera, birth=lambda _: 1010, prior=before)
            self.assertIsNone(before[first.name]['created'])
            self.assertIsNone(after[second.name]['created'])
            self.assertEqual(a.measured_growth(before, after, 1000, 1035), (15, 1, None))

    def test_snapshot_rejects_cross_view_filename_and_symlink(self):
        with tempfile.TemporaryDirectory() as temporary:
            media = Path(temporary); base = media / 'video' / 'fixed'; base.mkdir(parents=True)
            foreign = base / '15_2026-10-30_14-00-00_123.mp4'; foreign.write_bytes(b'bad')
            with patch.object(a, 'read_index', return_value={}):
                with self.assertRaisesRegex(ValueError, 'ambiguous_recording_association'):
                    a.snapshot(media, {'id': 16, 'media': str(media), 'directory': 'fixed'})


class ArgusBindingTests(unittest.TestCase):
    def test_global_schedule_change_invalidates_inventory_without_camera_change(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary); folder = root / 'Media/XML'; folder.mkdir(parents=True)
            encoders = {11: 'Raw Live', 12: 'Raw Record', 13: 'Raw Live', 14: 'Raw Live', 15: 'Raw Live', 16: 'Encode'}
            host_ids = {11: 1, 12: 2, 13: 2, 14: 3, 15: 4, 16: 5}
            cameras = [{'id': n, 'settings': {'active': True, 'schedule': True,
                         'onvifident': f'http://192.0.2.{host_ids[n]}/device'},
                        'recorder': {'buffer': 0, 'maxrecordtime': 900, 'recording': True},
                        'detector': {'recordmode': 0}, 'gpuNew': {'encoderMethod': encoders[n]}}
                       for n in a.VIEW_IDS]
            paths = [{'id': n, 'media': str(root), 'directory': str(n), 'active': True} for n in a.VIEW_IDS]
            neighbors = [{'dst': f'192.0.2.{n}', 'lladdr': f'00:00:00:00:00:{n:02d}'} for n in range(1, 6)]
            storage = {'identity': {'uuid': 'one-volume'}, 'free_percent': 50, 'available_bytes': 50, 'total_bytes': 100}
            objects = {'cameras': cameras, 'schedule': {'entries': []}}
            (folder / 'objects.json').write_text(json.dumps(objects))
            with patch.object(a, 'inventory', return_value=(paths, 8090)), \
                 patch.object(a, 'run_metadata', return_value=SimpleNamespace(stdout=json.dumps(neighbors))), \
                 patch.object(a, 'disk', return_value=storage):
                first = a.inventory_snapshot(root)
                objects['cameras'][0]['detector']['recordmode'] = 6
                (folder / 'objects.json').write_text(json.dumps(objects))
                constant = a.inventory_snapshot(root)
                self.assertNotEqual(first['inventory_sha256'], constant['inventory_sha256'])
                objects['cameras'][0]['detector']['recordmode'] = 2
                (folder / 'objects.json').write_text(json.dumps(objects))
                with self.assertRaisesRegex(ValueError, 'recording_mode_not_supported'):
                    a.inventory_snapshot(root)
                objects['cameras'][0]['detector']['recordmode'] = 0
                objects['schedule']['entries'].append({'command': 'synthetic-schedule-change'})
                (folder / 'objects.json').write_text(json.dumps(objects))
                second = a.inventory_snapshot(root)
                self.assertNotEqual(first['inventory_sha256'], second['inventory_sha256'])
                self.assertEqual(first['device_groups'], second['device_groups'])
                paths[-1]['media'] = str(root / 'other-volume')
                with self.assertRaisesRegex(ValueError, 'multiple_recording_volumes_not_approved'):
                    a.inventory_snapshot(root)

    def test_expired_policy_is_not_a_new_window(self):
        policy = json.loads((Path(__file__).parents[1] / 'config/argus-observation-disabled.json').read_text())
        policy.update(mode='observe', approval=True, policy_status='APPROVED', expires_at=1999)
        with self.assertRaisesRegex(ValueError, 'observation_expired_or_unbounded'):
            a.validate_policy(policy, 2000)


class ArgusPlaybackTests(unittest.TestCase):
    def test_decoder_is_unprivileged_and_cannot_use_network_protocols(self):
        run = Mock(return_value=SimpleNamespace(returncode=0, stdout='', stderr=''))
        warnings = a.warning_categories('')
        runner = a.decoder_runner(a.Budget(monotonic=lambda: 0), warnings, run)
        runner(['/usr/bin/ffprobe', '-protocol_whitelist', 'file,pipe', '/private/video'], timeout=8)
        kwargs = run.call_args.kwargs
        self.assertEqual((kwargs['user'], kwargs['group'], kwargs['extra_groups']), (1000, 1000, []))
        self.assertEqual(kwargs['env'], {'PATH': '/usr/bin:/bin', 'LANG': 'C', 'LC_ALL': 'C'})
        with self.assertRaisesRegex(ValueError, 'decoder_protocol_policy'):
            runner(['/usr/bin/ffprobe', '/private/video'], timeout=8)

    def test_sei_diagnostics_remain_counted_as_unsafe_other_warnings(self):
        run = Mock(return_value=SimpleNamespace(returncode=0, stdout='', stderr=(
            '[h264 @ 0xab] SEI type 5 size 8 truncated at 2\n'
            '    Last message repeated 3 times\n')))
        warnings = a.warning_categories('')
        detail = {'sei_truncated': 0, 'repeated_diagnostic_lines': 0}
        runner = a.decoder_runner(a.Budget(monotonic=lambda: 0), warnings, run, diagnostics=detail)
        runner(['/usr/bin/ffprobe', '-protocol_whitelist', 'file,pipe', '/private/video'], timeout=8)
        self.assertEqual(detail, {'sei_truncated': 1, 'repeated_diagnostic_lines': 1})
        self.assertEqual(warnings['other'], 2)

    def test_open_or_unindexed_encoded_recording_never_runs_decoder(self):
        with tempfile.TemporaryDirectory() as temporary:
            value = clip(Path(temporary) / 'clip.mp4', indexed=True)
            runner = Mock(side_effect=AssertionError)
            with self.assertRaisesRegex(ValueError, 'recording_still_open'):
                a.sample_mp4(value, 123, runner, writers=lambda _: {value['inode']})
            with self.assertRaisesRegex(ValueError, 'encoded_recording_not_finalized'):
                a.sample_mp4({**value, 'indexed': False}, 123, runner, writers=lambda _: set())

    def test_closed_mp4_playback_keeps_actual_recording_timestamp(self):
        with tempfile.TemporaryDirectory() as temporary:
            value = clip(Path(temporary) / 'clip.mp4', indexed=True, created=900)
            runner = Mock(side_effect=[
                SimpleNamespace(returncode=0, stdout=json.dumps({'format': {'duration': '100', 'start_time': '0'}}), stderr=''),
                SimpleNamespace(returncode=0, stdout=json.dumps({'packets': [{'pts_time': '95', 'flags': 'K_'}]}), stderr=''),
                SimpleNamespace(returncode=0, stdout='frame=25\n', stderr='')])
            sample = a.sample_mp4(value, 123, runner, writers=lambda _: set())
            self.assertEqual(sample['recording_started_at'], a.stamp(900))
            self.assertEqual(sample['container'], 'encoded_mp4')
            self.assertEqual(sample['sample_offset_seconds'], 95)
            self.assertEqual(sample['duration_seconds'], 100)
            # Inspection of tail frames preserves the original segment boundary.
            self.assertEqual(a.dt.datetime.fromisoformat(sample['recording_started_at']).timestamp(), 900)
            self.assertTrue(sample['closed_fd_verified'])
            self.assertEqual(sample['decoded_frames'], 25)

    def test_changed_writer_or_corrupt_decode_cannot_pass(self):
        with tempfile.TemporaryDirectory() as temporary:
            value = clip(Path(temporary) / 'clip.mp4', indexed=True)
            result = [SimpleNamespace(returncode=0, stdout=json.dumps({'format': {'duration': '100', 'start_time': '0'}}), stderr=''),
                      SimpleNamespace(returncode=0, stdout=json.dumps({'packets': [{'pts_time': '95', 'flags': 'K_'}]}), stderr=''),
                      SimpleNamespace(returncode=0, stdout='frame=25\n', stderr='corrupt video')]
            with self.assertRaisesRegex(ValueError, 'encoded_video_decode_failed'):
                a.sample_mp4(value, 123, Mock(side_effect=result), writers=lambda _: set())
            result[-1] = SimpleNamespace(returncode=0, stdout='frame=25\n', stderr='')
            with self.assertRaisesRegex(ValueError, 'encoded_recording_changed'):
                a.sample_mp4(value, 123, Mock(side_effect=result), writers=Mock(side_effect=[set(), {value['inode']}]))

    def test_encoded_tail_requires_a_real_keyframe_near_the_end(self):
        with tempfile.TemporaryDirectory() as temporary:
            value = clip(Path(temporary) / 'clip.mp4', indexed=True)
            runner = Mock(side_effect=[
                SimpleNamespace(returncode=0, stdout=json.dumps({'format': {'duration': '100', 'start_time': '0'}}), stderr=''),
                SimpleNamespace(returncode=0, stdout=json.dumps({'packets': [{'pts_time': '0', 'flags': 'K_'}]}), stderr='')])
            with self.assertRaisesRegex(ValueError, 'encoded_keyframe_unavailable'):
                a.sample_mp4(value, 123, runner, writers=lambda _: set())
            self.assertEqual(runner.call_count, 2)


class ArgusCollectionTests(unittest.TestCase):
    def run_collection(self, *, missing_sample=False, changed_instance=False, stopped=False, status_error=False,
                       old_sample=False, snapshot_delay=0):
        timer = SimpleNamespace(now=2000.)
        clock = lambda: timer.now
        def sleep(seconds): timer.now += seconds
        identity = {'boot_id': 'boot', 'boot_started_at': 1000, 'recorder_pid': 12, 'recorder_start_ticks': 10}
        private = {'inventory_sha256': 'a' * 64, 'storage_sha256': 'b' * 64,
                   '_cameras': [{'id': n} for n in a.VIEW_IDS], 'selected_views': a.VIEW_IDS}
        policy = {'system': a.SYSTEM, 'mode': 'observe', 'approval': True, 'policy_status': 'APPROVED',
                  'view_ids': a.VIEW_IDS, 'device_view_groups': a.GROUPS, 'interval_seconds': 35,
                  'internal_seconds': 75, 'external_seconds': 90, 'media_age_seconds': 1200,
                  'expires_at': 2100, 'disable_file': '/home/bmesecurity/test/OBSERVATION_DISABLED',
                  'inventory_sha256': 'a' * 64, 'storage_sha256': 'b' * 64,
                  'operational_binding_sha256': 'c' * 64, 'instance': identity}
        def snapshot(root, camera, **kwargs):
            timer.now += snapshot_delay
            amount = 100 if kwargs.get('prior') is None or stopped else 200
            return {'video': {'size': amount, 'inode': (1, camera['id']), 'indexed_bytes': amount,
                              'birth_at': None, 'indexed': True, 'created': 1900}}
        sample = None if missing_sample else {'recording_started_at': a.stamp(200 if old_sample else 1900), 'decoded_frames': 20}
        with patch.object(a, 'instance', side_effect=[identity, {**identity, 'recorder_pid': 13} if changed_instance else identity]), \
             patch.object(a, 'inventory_snapshot', return_value=private), patch.object(a, 'snapshot', side_effect=snapshot), \
             patch.object(a, 'raw_sample', return_value=sample), patch.object(a, 'sample_mp4', return_value=sample), \
             patch.object(a, 'recording_status', side_effect=OSError if status_error else None,
                          return_value={n: not stopped for n in a.VIEW_IDS}), \
             patch.object(a.socket, 'gethostname', return_value='bmesecurity-SER'), patch.object(a.os, 'geteuid', return_value=0), \
             patch.object(a.pwd, 'getpwnam', return_value=SimpleNamespace(pw_uid=1000, pw_gid=1000, pw_dir='/home/bmesecurity')):
            return a.collect(policy, clock=clock, monotonic=clock, sleep=sleep)

    def test_all_six_samples_do_not_invent_boot_baseline(self):
        result = self.run_collection()
        self.assertEqual([row['confidence'] for row in result['views']], ['sampled_recording'] * 6)
        self.assertFalse(result['boot_inventory_qualified'])
        self.assertEqual(result['elapsed_seconds'], 35)
        self.assertNotIn('_cameras', result['inventory'])

    def test_missing_playback_or_current_status_remains_unknown(self):
        for options in ({'missing_sample': True}, {'status_error': True}):
            result = self.run_collection(**options)
            self.assertEqual([row['confidence'] for row in result['views']], ['unknown'] * 6)
            self.assertTrue(all(row['growth_bytes'] == 100 for row in result['views']))

    def test_detect_mode_no_growth_is_observation_not_fault(self):
        result = self.run_collection(stopped=True)
        self.assertEqual([row['confidence'] for row in result['views']], ['unknown'] * 6)
        self.assertTrue(all(row['growth_reason'] == 'no_growth_observed' for row in result['views']))

    def test_fresh_byte_growth_and_new_inspection_of_old_media_is_unknown(self):
        result = self.run_collection(old_sample=True)
        self.assertTrue(all(row['growth_bytes'] == 100 and row['sample'] is not None
                            and row['confidence'] == 'unknown' for row in result['views']))

    def test_declared_interval_begins_before_snapshot_reads(self):
        result = self.run_collection(snapshot_delay=.25)
        self.assertEqual(result['views'][0]['growth_started_at'], a.stamp(2000))
        self.assertGreaterEqual(a.dt.datetime.fromisoformat(result['views'][-1]['growth_observed_at']).timestamp()
                                - a.dt.datetime.fromisoformat(result['views'][-1]['growth_started_at']).timestamp(), 35)

    def test_recorder_restart_withdraws_all_confidence(self):
        result = self.run_collection(changed_instance=True)
        self.assertFalse(result['configuration_unchanged'])
        self.assertTrue(all(row['confidence'] == 'unknown' for row in result['views']))

    def test_expired_and_other_host_policy_rejected_before_host_reads(self):
        with patch.object(a, 'instance', side_effect=AssertionError):
            with self.assertRaisesRegex(ValueError, 'policy_inactive'):
                a.collect({'system': 'sentry-ser5', 'mode': 'observe', 'approval': True, 'policy_status': 'APPROVED'})


if __name__ == '__main__':
    unittest.main()
