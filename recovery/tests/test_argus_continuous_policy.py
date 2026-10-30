"""Synthetic external HTTP/filesystem; executes the real policy transaction."""
import copy
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

from recovery.argus_continuous_policy import (
    AGENT_SHA256, CORELOGIC_SHA256, MACHINE_SHA256, UNIT, VIEWS, Refused, ActualHost, NoRedirect,
    OBJECTS, CONFIG,
    camera_map, decode, digest, execute, make_plan, modes, status_map, read_boot_id,
)


def fixture():
    cameras = [{'id': i, 'detector': {'recordmode': 0, 'enabled': True},
                'settings': {'active': True, 'usedbytes': 200, 'source': 'PRIVATE'},
                'recorder': {'recording': True, 'maxrecordtime': 900}}
               for i in (*VIEWS, 18)]
    return {'binding': {'hostname': 'bmesecurity-SER', 'machine_sha256': MACHINE_SHA256,
                        'agent_sha256': AGENT_SHA256, 'unit': UNIT, 'recorder_uid': 0,
                        'corelogic_sha256': CORELOGIC_SHA256,
                        'pid': 12409, 'start_ticks': '100', 'boot_id': 'boot-one',
                        'helper_sha256': '1'*64},
            'objects': {'Version': 7190, 'cameras': cameras, 'microphones': [], 'schedule': []},
            'config': {'Version': 7190, 'unrelated': 'PRIVATE'},
            'objects_raw_sha256': '2'*64, 'config_sha256': '3'*64,
            'status': {str(i): {'online': True, 'connected': True, 'connecting': False,
                               'recording': True, 'recordMode': 0} for i in VIEWS}}


class MemoryJournal:
    def __init__(self):
        self.records = []
        self.files = {}

    def claim(self, phase, value):
        name = phase+'.claim.json'
        if name in self.files:
            raise Refused('phase_already_consumed')
        self.files[name] = value

    def append(self, event):
        self.records.append(copy.deepcopy(event))

    def events(self):
        return copy.deepcopy(self.records)

    def write_once(self, name, value):
        if name in self.files:
            raise FileExistsError()
        self.files[name] = copy.deepcopy(value)


class Host:
    def __init__(self):
        self.current = fixture()
        self.clock = 1000.0
        self.calls = []
        self.save_at = None
        self.persist = True
        self.on_request = None
        self.on_snapshot = None
        self.journal = None

    def now(self):
        return self.clock

    def monotonic(self):
        return self.clock

    def pause(self, duration):
        self.clock += duration

    def snapshot(self):
        if self.on_snapshot:
            self.on_snapshot(self)
        if self.save_at is not None and self.clock >= self.save_at and self.persist:
            for i, c in camera_map(self.current['objects']).items():
                if i in VIEWS:
                    c['detector']['recordmode'] = self.current['status'][str(i)]['recordMode']
            self.current['objects_raw_sha256'] = digest(self.current['objects'])
            self.save_at = None
        return copy.deepcopy(self.current)

    def request(self, command, view):
        # This assertion catches transmission before the durable UNKNOWN entry.
        assert self.journal.records[-1]['outcome'] == 'unknown_before_request'
        assert self.journal.records[-1]['command'] == command
        assert self.journal.records[-1]['view_id'] == view
        self.calls.append((command, view))
        if self.on_request:
            response = self.on_request(self, command, view)
            if response is not None:
                return response
        if command == 'switchOn':
            self.save_at = self.clock + 5
        else:
            self.current['status'][str(view)]['recordMode'] = 6 if command == 'recordConstant' else 0
        return {'status': 'ok'}


class PolicyTests(unittest.TestCase):
    def setUp(self):
        self.host = Host()
        self.journal = MemoryJournal()
        self.host.journal = self.journal
        self.plan = make_plan(self.host.snapshot(), 'a'*64, self.host.now())

    def run_apply(self):
        return execute(self.host, self.journal, self.plan, digest(self.plan))

    def test_exact_six_modes_and_one_guarded_save_without_other_setting_changes(self):
        original = copy.deepcopy(self.host.current['objects'])
        result = self.run_apply()
        self.assertEqual(result['outcome'], 'policy_setting_verified')
        self.assertEqual(self.host.calls, [('recordConstant', i) for i in VIEWS]+[('switchOn', 11)])
        for c in original['cameras']:
            if c['id'] in VIEWS:
                c['detector']['recordmode'] = 6
        self.assertEqual(self.host.current['objects'], original)
        self.assertEqual(result['elapsed_seconds'], 5)
        self.assertFalse(result['post_change_growth_or_decode_proven'])
        self.assertEqual(result['verified_changed_settings'], [
            {'view_id': i, 'field': 'detector.recordmode', 'before': 0, 'after': 6} for i in VIEWS])
        self.assertTrue(result['all_other_object_fields_unchanged'])

    def test_duplicate_claim_never_repeats_even_if_modes_return_to_original(self):
        self.run_apply()
        self.host.current = fixture()
        with self.assertRaisesRegex(Refused, 'already_consumed'):
            self.run_apply()
        self.assertEqual(len(self.host.calls), 7)

    def test_wrong_host_boot_pid_source_and_config_are_rejected(self):
        for field, value in [('hostname', 'sentry'), ('boot_id', 'newboot'),
                             ('pid', 12410), ('helper_sha256', 'f'*64),
                             ('agent_sha256', 'f'*64), ('corelogic_sha256', 'f'*64),
                             ('start_ticks', '200')]:
            with self.subTest(field=field):
                self.host.current = fixture()
                self.host.current['binding'][field] = value
                with self.assertRaises(Refused):
                    self.run_apply()
                self.assertEqual(self.host.calls, [])
        self.host.current = fixture()
        self.host.current['config_sha256'] = 'f'*64
        with self.assertRaisesRegex(Refused, 'config_drift'):
            self.run_apply()

    def test_invalid_scope_cannot_target_other_views(self):
        for field, value in [('view_ids', [1,2,3,4]), ('system', 'sentry-ser5'),
                             ('maximum_seconds', 900), ('persistence_seconds', 15)]:
            plan = copy.deepcopy(self.plan)
            plan[field] = value
            with self.subTest(field=field), self.assertRaisesRegex(Refused, 'scope'):
                execute(self.host, self.journal, plan, digest(plan))
        self.assertEqual(self.host.calls, [])

    def test_plan_expiry_and_wrong_approval_do_not_claim(self):
        self.host.clock += 600
        with self.assertRaisesRegex(Refused, 'expired'):
            self.run_apply()
        self.host.clock -= 600
        with self.assertRaisesRegex(Refused, 'approval_hash'):
            execute(self.host, self.journal, self.plan, 'b'*64)
        self.assertEqual(self.journal.files, {})

    def test_expiry_during_apply_blocks_every_subsequent_request(self):
        self.host.clock += 599
        self.host.on_request = lambda host, *_: setattr(host, 'clock', host.clock+2)
        result = self.run_apply()
        self.assertEqual(result['reason'], 'plan_expired')
        self.assertEqual(self.host.calls, [('recordConstant', 11)])

    def test_wall_clock_step_back_cannot_extend_start_time_expiry_budget(self):
        self.host.clock += 599
        current_wall = self.host.clock
        self.host.now = lambda: current_wall
        self.host.on_request = lambda host, *_: setattr(host, 'clock', host.clock+2)
        result = self.run_apply()
        self.assertEqual(result['reason'], 'transaction_deadline_expired')
        self.assertEqual(self.host.calls, [('recordConstant', 11)])

    def test_unhealthy_runtime_rejected_before_first_request(self):
        for field, value in [('connected', False), ('connecting', True),
                             ('recording', False), ('online', False)]:
            self.host.current = fixture()
            self.host.current['status']['12'][field] = value
            with self.subTest(field=field), self.assertRaisesRegex(Refused, 'not_healthy'):
                self.run_apply()
        self.assertEqual(self.host.calls, [])

    def test_mid_sequence_disconnect_aborts_without_save_or_next_view(self):
        def request(host, command, view):
            host.current['status']['13']['connecting'] = True
        self.host.on_request = request
        result = self.run_apply()
        self.assertEqual(result['reason'], 'runtime_view_not_healthy')
        self.assertEqual(self.host.calls, [('recordConstant', 11)])

    def test_lost_reply_preserves_unknown_and_never_retries(self):
        def request(host, command, view):
            host.current['status'][str(view)]['recordMode'] = 6
            raise TimeoutError('PRIVATE provider details must never escape')
        self.host.on_request = request
        result = self.run_apply()
        self.assertEqual(result['outcome'], 'incomplete_or_unknown')
        self.assertEqual(result['reason'], 'unexpected_local_failure')
        self.assertEqual(len(self.host.calls), 1)
        self.assertEqual(self.journal.records[-1]['outcome'], 'unknown_before_request')
        self.assertNotIn('PRIVATE', str(self.journal.files))

    def test_negative_reply_is_recorded_without_repeating(self):
        self.host.on_request = lambda *_: {'status': 'error', 'message': 'PRIVATE'}
        result = self.run_apply()
        self.assertEqual(result['reason'], 'request_not_accepted')
        self.assertEqual(self.journal.records[-1]['outcome'], 'rejected_reply')
        self.assertEqual(len(self.host.calls), 1)
        self.assertNotIn('PRIVATE', str(self.journal.records))

    def test_false_success_does_not_advance(self):
        self.host.on_request = lambda *_: {'status': 'ok'}
        result = self.run_apply()
        self.assertEqual(result['reason'], 'unexpected_live_mode')
        self.assertEqual(len(self.host.calls), 1)

    def test_natural_counter_change_is_not_silently_ignored(self):
        def request(host, *_):
            camera_map(host.current['objects'])[18]['settings']['usedbytes'] += 1
        self.host.on_request = request
        result = self.run_apply()
        self.assertEqual(result['reason'], 'static_objects_drift_including_counters')
        self.assertEqual(len(self.host.calls), 1)
        self.assertEqual(self.journal.records[-1]['known_counter_changes'], [
            {'object_type': 'cameras', 'object_id': 18, 'field': 'settings.usedbytes',
             'before': 200, 'after': 201}])

    def test_setting_change_on_another_camera_is_rejected(self):
        def request(host, *_):
            camera_map(host.current['objects'])[18]['recorder']['maxrecordtime'] = 15
        self.host.on_request = request
        self.assertEqual(self.run_apply()['reason'], 'static_objects_drift_including_counters')
        self.assertEqual(len(self.host.calls), 1)

    def test_own_delayed_save_is_allowed_but_missing_persistence_is_incomplete(self):
        self.host.persist = False
        result = self.run_apply()
        self.assertEqual(result['reason'], 'persistence_not_verified')
        self.assertLessEqual(result['elapsed_seconds'], 10)
        self.assertEqual(len(self.host.calls), 7)
        self.assertEqual(modes(self.host.current['objects']), {str(i): 0 for i in VIEWS})

    def test_guard_is_rechecked_immediately_before_single_switch_on(self):
        def read(host):
            if len(host.calls) == 6:
                host.current['status']['11']['connecting'] = True
        self.host.on_snapshot = read
        result = self.run_apply()
        self.assertEqual(result['reason'], 'runtime_view_not_healthy')
        self.assertEqual(len(self.host.calls), 6)
        self.assertNotIn(('switchOn', 11), self.host.calls)

    def test_fixed_deadline_cannot_be_extended_by_slow_progress(self):
        def request(host, *_):
            host.clock += 61
        self.host.on_request = request
        result = self.run_apply()
        self.assertEqual(result['reason'], 'transaction_deadline_expired')
        self.assertEqual(len(self.host.calls), 1)

    def test_full_rollback_is_separate_and_preserves_original_flags(self):
        self.run_apply()
        before = len(self.host.calls)
        result = execute(self.host, self.journal, self.plan, digest(self.plan), rollback=True)
        self.assertEqual(result['outcome'], 'policy_setting_verified')
        self.assertEqual(self.host.calls[before:], [('recordOnDetectOn', i) for i in VIEWS]+[('switchOn', 11)])
        self.assertEqual(self.host.current['objects'], fixture()['objects'])
        with self.assertRaisesRegex(Refused, 'already_consumed'):
            execute(self.host, self.journal, self.plan, digest(self.plan), rollback=True)

    def test_partial_unknown_rollback_changes_only_observed_changed_attempted_view(self):
        def lost(host, command, view):
            host.current['status'][str(view)]['recordMode'] = 6
            raise TimeoutError()
        self.host.on_request = lost
        self.run_apply()
        self.host.on_request = None
        result = execute(self.host, self.journal, self.plan, digest(self.plan), rollback=True)
        self.assertEqual(result['changed_view_ids'], [11])
        self.assertEqual(self.host.calls, [('recordConstant', 11), ('recordOnDetectOn', 11), ('switchOn', 11)])
        # The original lost reply remains explicitly unknown in its own ledger.
        prior_requests = [e for e in self.journal.records
                          if e.get('phase') == 'apply' and e.get('command') == 'recordConstant']
        self.assertEqual([e['outcome'] for e in prior_requests], ['unknown_before_request'])

    def test_rollback_rejects_unattempted_mode_change(self):
        self.journal.records.append({'phase': 'apply', 'command': 'recordConstant',
                                     'view_id': 11, 'outcome': 'unknown_before_request'})
        self.host.current['status']['12']['recordMode'] = 6
        with self.assertRaisesRegex(Refused, 'scope_drift'):
            execute(self.host, self.journal, self.plan, digest(self.plan), rollback=True)
        self.assertEqual(self.host.calls, [])

    def test_original_detector_disabled_cannot_use_detect_inverse(self):
        camera_map(self.host.current['objects'])[13]['detector']['enabled'] = False
        with self.assertRaisesRegex(Refused, 'precondition'):
            make_plan(self.host.snapshot(), 'a'*64, self.host.now())

    def test_unknown_request_that_did_not_change_mode_requires_no_rollback_mutation(self):
        self.host.on_request = Mock(side_effect=TimeoutError())
        self.run_apply()
        self.host.on_request = None
        result = execute(self.host, self.journal, self.plan, digest(self.plan), rollback=True)
        self.assertTrue(result['no_mutation_needed'])
        self.assertEqual(self.host.calls, [('recordConstant', 11)])

    def test_actual_transport_only_fixed_local_routes_and_bounded_reply(self):
        host = ActualHost.__new__(ActualHost)
        host.http = Mock(return_value={'status': 'ok'})
        for command, view in [('recordConstant', 11), ('recordOnDetectOn', 16), ('switchOn', 11)]:
            host.request(command, view)
            host.http.assert_called_with(f'/command/{command}?ot=2&oid={view}')
        for command, view in [('recordStop', 11), ('switchOn', 12), ('recordConstant', 0),
                             ('recordConstant', 4), ('recordConstant', 11.0),
                             ('recordConstant&cmd=restart', 11)]:
            with self.assertRaisesRegex(Refused, 'unsupported_request'):
                host.request(command, view)
        with self.assertRaisesRegex(Refused, 'redirect_rejected'):
            NoRedirect().redirect_request(None, None, None, None, None, 'https://external.invalid/')

    def test_actual_http_reply_byte_bound_and_endpoint(self):
        host = ActualHost.__new__(ActualHost)
        host.remaining = lambda: 2
        response = Mock(status=200)
        response.geturl.return_value = 'http://127.0.0.1:8090/command/getObjects'
        response.read.return_value = b' ' * (8 * 1024 * 1024 + 1)
        context = Mock()
        context.__enter__ = Mock(return_value=response)
        context.__exit__ = Mock(return_value=False)
        host.opener = Mock()
        host.opener.open.return_value = context
        with self.assertRaisesRegex(Refused, 'too_large'):
            host.http('/command/getObjects')
        host.opener.open.assert_called_once_with('http://127.0.0.1:8090/command/getObjects', timeout=2)
        response.read.assert_called_once_with(8 * 1024 * 1024 + 1)

    def test_actual_snapshot_window_refuses_file_changes_during_status_lookup(self):
        for changed, expected_error in [(OBJECTS, 'objects_changed'), (CONFIG, 'config_changed')]:
            with self.subTest(file=changed):
                content = {OBJECTS: b'{"before":"objects"}', CONFIG: b'{"before":"config"}'}
                host = ActualHost.__new__(ActualHost)
                def http(_):
                    content[changed] = b'{"after":"PRIVATE"}'
                    return {'objectList': [{'id': i, 'typeID': 2, 'data': {}} for i in VIEWS]}
                host.http = http
                with patch('recovery.argus_continuous_policy.bounded_file', side_effect=lambda path: content[path]):
                    with self.assertRaisesRegex(Refused, expected_error):
                        host.guarded_configuration()

    def test_actual_snapshot_window_reads_both_files_twice_when_stable(self):
        content = {OBJECTS: b'{"before":"objects"}', CONFIG: b'{"before":"config"}'}
        host = ActualHost.__new__(ActualHost)
        host.http = Mock(return_value={'objectList': [{'id': i, 'typeID': 2, 'data': {}} for i in VIEWS]})
        with patch('recovery.argus_continuous_policy.bounded_file', side_effect=lambda path: content[path]) as reader:
            objects, config, status = host.guarded_configuration()
        self.assertEqual((objects, config), (content[OBJECTS], content[CONFIG]))
        self.assertEqual(len(status), 6)
        self.assertEqual([args.args[0] for args in reader.call_args_list], [OBJECTS, CONFIG, OBJECTS, CONFIG])
        host.http.assert_called_once_with('/command/getObjects')

    def test_final_configuration_reads_follow_the_last_identity_check(self):
        content = {OBJECTS: b'original', CONFIG: b'original'}
        host = ActualHost.__new__(ActualHost)
        host.http = Mock(return_value={'objectList': [{'id': i, 'typeID': 2, 'data': {}} for i in VIEWS]})
        def late_identity_check():
            content[CONFIG] = b'concurrent-edit'
        with patch('recovery.argus_continuous_policy.bounded_file', side_effect=lambda path: content[path]):
            with self.assertRaisesRegex(Refused, 'config_changed'):
                host.guarded_configuration(late_identity_check)

    def test_strict_json_and_camera_identity(self):
        with self.assertRaisesRegex(Refused, 'duplicate_json'):
            decode(b'{"status":"ok","status":"error"}')
        reply = {'objectList': [{'id': i, 'typeID': 2, 'data': {}} for i in VIEWS]}
        reply['objectList'].append({'id': 12, 'typeID': 1, 'data': {}})
        self.assertEqual(len(status_map(reply)), 6)
        reply['objectList'].append({'id': 12, 'typeID': 2, 'data': {}})
        with self.assertRaisesRegex(Refused, 'ambiguous'):
            status_map(reply)

    @unittest.skipUnless(Path('/proc/sys/kernel/random/boot_id').is_file(), 'Linux procfs required')
    def test_boot_identity_reader_uses_actual_procfs_path(self):
        # This is a real local read, not a simulated regular file or fake UUID.
        with Path('/proc/sys/kernel/random/boot_id').open('rb') as stream:
            expected = stream.read(64).decode('ascii').strip()
        self.assertEqual(read_boot_id(), expected)

    def test_boot_identity_read_is_small_and_validated(self):
        value = b'228551b1-c4b5-4af5-bbf8-cc156d160c21\n'
        with patch('recovery.argus_continuous_policy.bounded_file', return_value=value) as reader:
            self.assertEqual(read_boot_id(), value.decode().strip())
        reader.assert_called_once_with(Path('/proc/sys/kernel/random/boot_id'), 64)
        for invalid in (b'not-a-uuid', b'228551B1-C4B5-4AF5-BBF8-CC156D160C21', b'\xff'):
            with self.subTest(raw=invalid), patch('recovery.argus_continuous_policy.bounded_file', return_value=invalid):
                with self.assertRaisesRegex(Refused, 'invalid_boot_identity'):
                    read_boot_id()


if __name__ == '__main__':
    unittest.main()
