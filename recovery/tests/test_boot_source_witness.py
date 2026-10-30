"""Synthetic source witnesses plus one finite local loopback TCP parser check."""
import copy
import hashlib
import json
import os
from pathlib import Path
import socket
import subprocess
import unittest
from unittest.mock import Mock, patch

from recovery import boot_source_witness as witness
from recovery import boot_inventory_capture as capture
from recovery.tests.test_boot_inventory_capture import policy as roster_policy
from recovery.tests.test_boot_inventory import BOOT, BOOT_ID, opaque


def objects():
    return {'Version': 7190, 'schedule': {'entries': []}, 'cameras': [
        {'id': i, 'settings': {'active': True, 'usedbytes': 123, 'schedule': False,
            'onvifident': 'http://private-user:private-password@192.168.8.2/onvif',
            'videosourcestring': 'rtsp://private-user:private-password@192.168.8.2:554/' + str(i)},
         'recorder': {'recording': True, 'maxrecordtime': 900}, 'newrecordingcount': 2,
         'detector': {'recordmode': 6}} for i in (12, 13)]}


def snapshots():
    configured = witness.configuration(objects())
    instance = {'boot_id': BOOT_ID, 'boot_started_at': BOOT, 'recorder_pid': 42,
                'recorder_start_ticks': 1200, 'recorder_started_at': BOOT + 12}
    first = {'configuration': configured, 'instance': instance, 'started_at': BOOT + 20,
             'observed_at': BOOT + 21, 'status': {i: {'connected': True, 'connecting': False} for i in (12, 13)},
             'sources': {'192.168.8.2': {'on_link': True, 'mac': '02:00:00:00:00:02',
                         'sockets': {(12, 'abc', ('192.168.8.1', 3000), ('192.168.8.2', 554)): 1000}}}}
    last = copy.deepcopy(first)
    last.update(started_at=BOOT + 31, observed_at=BOOT + 32)
    last['sources']['192.168.8.2']['sockets'] = {key: 5000 for key in first['sources']['192.168.8.2']['sockets']}
    return first, last


def approved(before):
    return {**witness.DEFAULT_POLICY, 'mode': 'observe', 'policy_status': 'APPROVED', 'approval': True,
            'configuration_sha256': before['configuration']['sha256'], 'machine_sha256': '1' * 64,
            'helper_sha256': hashlib.sha256(Path(witness.__file__).read_bytes()).hexdigest(),
            'issued_at': BOOT + 19, 'expires_at': BOOT + 90}


class BootSourceWitnessTests(unittest.TestCase):
    def test_retained_actual_metadata_shape_preserves_all_configured_slots(self):
        fixture = json.loads((Path(__file__).parent / 'fixtures/argus-boot-roster-shape-20261030.json').read_text())
        configured = witness.configuration(fixture['objects'])
        self.assertEqual(sorted(configured['views']), [4, 5, 6, 7, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20])
        self.assertEqual(sum(v['enabled'] for v in configured['views'].values()), 11)
        self.assertTrue(all(v['_address'] is None for v in configured['views'].values()))
        self.assertTrue(all(v['recording_policy'] != 'continuous' for v in configured['views'].values()))

    def test_opaque_output_and_canonical_dual_view_mapping(self):
        first, last = snapshots()
        result = witness.public_presence(first, last)
        self.assertEqual(len(result['witnesses']), 2)
        self.assertEqual(len({v['device_id'] for v in result['witnesses']}), 1)
        self.assertEqual(result['witnesses'][0]['device_id'], witness.digest({
            'system': 'argus-ser5', 'neighbor_mac': '02:00:00:00:00:02'}))
        self.assertEqual(len({v['stream_id'] for v in result['witnesses']}), 2)
        raw = json.dumps(result)
        for private in ('192.168.8.', '02:00:00:', 'private-password', 'private-user', 'rtsp:', 'sockets'):
            self.assertNotIn(private, raw)
        self.assertEqual(result['measurement_started_at'], first['started_at'])
        self.assertEqual(result['observed_at'], last['observed_at'])

    def test_output_matches_real_boot_roster_adapter_without_recording_claim(self):
        first, last = snapshots()
        current = witness.public_presence(first, last)
        p = roster_policy(1)
        report = {key: p[key] for key in capture.BINDINGS}
        report.update(schema_version=1, contract=capture.CONTRACT, configuration_unchanged=True,
                      boot_identity_verified=True, sequence=1,
                      storage={'mount_verified': True, 'free_percent': 75, 'available_bytes': 75, 'total_bytes': 100})
        for key in ('boot_id', 'boot_started_at', 'recorder_instance_sha256', 'measurement_started_at',
                    'observed_at', 'configured_views', 'witnesses'):
            report[key] = current[key]
        envelope = {'report': report, 'receipt': {'authenticated': True, 'source': 'trusted_collector',
            'collector_sha256': p['collector_sha256'], 'report_sha256': witness.digest(report), 'received_at': BOOT + 33}}
        result = capture.advance_capture(p, None, envelope, BOOT + 34)
        self.assertEqual(len(result['state']['boot_inventory']), 1)
        self.assertEqual(result['status'], 'unknown')
        self.assertFalse(result['baseline_established'])
        self.assertTrue(all(v['status'] == 'unknown' for v in result['current_view_measurements'].values()))

    def test_static_view_hash_ignores_only_existing_mutable_counter_fields(self):
        initial = objects()
        expected = witness.configuration(initial)
        modified = copy.deepcopy(initial)
        modified['cameras'][0]['newrecordingcount'] += 1
        modified['cameras'][0]['settings']['usedbytes'] += 1
        modified['cameras'][0]['recorder']['recording'] = False
        self.assertEqual(witness.configuration(modified), expected)
        modified['cameras'][0]['detector']['recordmode'] = 0
        self.assertNotEqual(witness.configuration(modified)['sha256'], expected['sha256'])
        modified = copy.deepcopy(initial); modified['schedule']['entries'].append({'enabled': True})
        self.assertNotEqual(witness.configuration(modified)['sha256'], expected['sha256'])
        self.assertEqual(witness.configuration(modified)['views'][12]['recording_policy'], 'other')

    def test_verified_7190_empty_schedule_is_inert_for_either_boolean_flag(self):
        for enabled in (False, True):
            data = objects()
            data['cameras'][0]['settings']['schedule'] = enabled
            self.assertEqual(witness.configuration(data)['views'][12]['recording_policy'], 'continuous')
        for schedule in (None, {}, {'entries': None}, {'entries': 'empty'}):
            data = objects(); data['schedule'] = schedule
            self.assertEqual(witness.configuration(data)['views'][12]['recording_policy'], 'unknown')
        for enabled in (None, 0, 'false'):
            data = objects(); data['cameras'][0]['settings']['schedule'] = enabled
            self.assertEqual(witness.configuration(data)['views'][12]['recording_policy'], 'unknown')
        data = objects(); data['schedule']['entries'] = [{'enabled': False}]
        self.assertEqual(witness.configuration(data)['views'][12]['recording_policy'], 'other')

    def test_unresolved_sources_stay_configured_but_unknown(self):
        data = objects()
        data['cameras'][0]['settings']['videosourcestring'] = 'rtsp://192.168.8.3/main'
        data['cameras'][1]['settings']['videosourcestring'] = 'rtsp://127.0.0.1/main'
        current = witness.configuration(data)
        self.assertEqual(len(current['views']), 2)
        self.assertTrue(all(v['_address'] is None for v in current['views'].values()))

    def test_cache_or_connected_flags_without_flow_are_not_presence(self):
        for edit in (lambda s: s['sources']['192.168.8.2'].update(sockets={}),
                     lambda s: s['sources']['192.168.8.2'].update(on_link=False),
                     lambda s: s['sources']['192.168.8.2'].update(mac=None),
                     lambda s: s['sources']['192.168.8.2'].update(mac='02:00:00:00:00:04'),
                     lambda s: s['sources']['192.168.8.2'].update(sockets={key: 1000 for key in s['sources']['192.168.8.2']['sockets']})):
            first, last = snapshots(); edit(last)
            result = witness.public_presence(first, last)
            self.assertEqual(result['witnesses'], [])
            self.assertEqual(len(result['unknowns']), 2)
            self.assertEqual(len(result['configured_views']), 2)

    def test_socket_replacement_counter_reset_and_missing_counter_remain_unknown(self):
        for counter in (5000, 999, None):
            first, last = snapshots()
            keys = list(last['sources']['192.168.8.2']['sockets'])
            if counter == 5000:
                keys = [(99, 'different-cookie', ('192.168.8.1', 3000), ('192.168.8.2', 554))]
            last['sources']['192.168.8.2']['sockets'] = {key: counter for key in keys}
            self.assertEqual(witness.public_presence(first, last)['witnesses'], [])

    def test_each_view_needs_actual_flags_at_both_bounds(self):
        for snapshot_index in (0, 1):
            for key, value in [('connected', False), ('connecting', True), ('connected', None), ('connected', 1)]:
                pair = snapshots(); pair[snapshot_index]['status'][12][key] = value
                result = witness.public_presence(*pair)
                self.assertEqual([v['slot'] for v in result['witnesses']], [13])
                self.assertEqual(result['unknowns'][0]['slot'], 12)

    def test_boot_recorder_configuration_or_time_drift_rejects_whole_witness(self):
        for edit in (lambda s: s['instance'].update(recorder_pid=43),
                     lambda s: s['instance'].update(boot_id='different'),
                     lambda s: s['configuration'].update(sha256='0' * 64),
                     lambda s: s.update(observed_at=BOOT + 100),
                     lambda s: s.update(started_at=BOOT + 19)):
            first, last = snapshots(); edit(last)
            with self.assertRaises(ValueError):
                witness.public_presence(first, last)

    def test_disabled_policy_performs_no_read_or_wait(self):
        reader, sleep = Mock(), Mock()
        with self.assertRaisesRegex(ValueError, 'passive_policy_inactive'):
            witness.collect_presence(witness.DEFAULT_POLICY, reader=reader, sleep=sleep)
        reader.snapshot.assert_not_called(); sleep.assert_not_called()

    def test_actual_orchestration_exactly_two_reads_one_finite_wait(self):
        first, last = snapshots()
        reader, sleep = Mock(), Mock()
        reader.snapshot.side_effect = [first, last]
        result = witness.collect_presence(approved(first), reader=reader, sleep=sleep,
                    clock=lambda: BOOT + 32, monotonic=Mock(side_effect=[1, 11, 12, 13]))
        self.assertEqual(reader.snapshot.call_count, 2)
        sleep.assert_called_once_with(10)
        self.assertEqual(len(result['witnesses']), 2)
        self.assertEqual(result['elapsed_seconds'], 12)

    def test_early_expiry_or_source_drift_never_collects(self):
        first, _ = snapshots()
        for change in ({'expires_at': BOOT + 20}, {'helper_sha256': '0' * 64}, {'maximum_seconds': 1000}):
            p = {**approved(first), **change}; reader = Mock()
            with self.assertRaises(ValueError):
                witness.collect_presence(p, reader=reader, clock=lambda: BOOT + 32)
            reader.snapshot.assert_not_called()

    def test_deadline_during_capture_returns_no_witness_and_does_not_retry(self):
        first, last = snapshots()
        reader = Mock(); reader.snapshot.side_effect = [first, last]
        with self.assertRaisesRegex(ValueError, 'passive_deadline_exhausted'):
            witness.collect_presence(approved(first), reader=reader, sleep=lambda _: None,
                clock=Mock(side_effect=[BOOT + 20, BOOT + 21, BOOT + 100]), monotonic=lambda: 1)
        self.assertEqual(reader.snapshot.call_count, 1)

    def test_fixed_ss_schema_and_missing_counter(self):
        fixture = ('0 0 192.168.8.1:3000 192.168.8.2:554 ino:12 sk:abc cgroup:/system.slice/AgentDVR.service\n'
                   '\t cubic bytes_received:1000 segs_in:10\n'
                   '0 0 192.168.8.1:3001 192.168.8.2:554 ino:13 sk:abd\n\t cubic segs_in:1\n')
        rows = witness.parse_tcp_info(fixture)
        self.assertEqual(rows[0]['received_bytes'], 1000)
        self.assertIsNone(rows[1]['received_bytes'])
        for invalid in (fixture.replace('ino:12', 'missing'), fixture.replace('sk:abc', 'missing'),
                        fixture.replace('bytes_received:1000', 'bytes_received:1000 bytes_received:2000'),
                        fixture.replace('192.168.8.2:554', 'hostname:554')):
            with self.assertRaises(ValueError):
                witness.parse_tcp_info(invalid)

    def test_local_real_tcp_counter_parser_without_external_connection(self):
        with socket.socket() as listener, socket.socket() as client:
            listener.bind(('127.0.0.1', 0)); listener.listen(1)
            client.connect(listener.getsockname())
            server, _ = listener.accept()
            with server:
                server.sendall(b'x' * 4096)
                received = b''
                while len(received) < 4096:
                    received += client.recv(4096)
                inode = int(os.readlink(f'/proc/{os.getpid()}/fd/{client.fileno()}')[8:-1])
                result = subprocess.run(['/usr/bin/ss', '-tinHe4', 'state', 'established'],
                                        capture_output=True, text=True, timeout=3, check=True)
                found = [row for row in witness.parse_tcp_info(result.stdout) if row['inode'] == inode]
                self.assertEqual(len(found), 1)
                self.assertGreaterEqual(found[0]['received_bytes'], 4096)

    def test_actual_reader_rejects_non_argus_account_before_any_command(self):
        with patch.object(witness.os, 'geteuid', return_value=1000), patch.object(witness.subprocess, 'run') as command:
            with self.assertRaisesRegex(ValueError, 'wrong_actual_host_or_account'):
                witness.ActualReader(approved(snapshots()[0]))
            command.assert_not_called()

    def actual_snapshot_fixture(self, *, owned_after=True, route_gateway=False, neighbor_state='STALE'):
        runtime = object.__new__(witness.ActualReader)
        runtime.end = float('inf')
        initial = snapshots()[0]['instance']
        runtime.instance = Mock(return_value=initial)
        runtime.owned_sockets = Mock(side_effect=[{12}, {12} if owned_after else set()])
        reply = {'objectList': [{'typeID': 2, 'id': i, 'data': {'connected': True, 'connecting': False}}
                                for i in (12, 13)]}
        response = Mock(); response.read.return_value = json.dumps(reply).encode()
        runtime.opener = Mock(); runtime.opener.open.return_value.__enter__ = Mock(return_value=response)
        runtime.opener.open.return_value.__exit__ = Mock(return_value=False)
        requests = []
        def command(argv):
            requests.append(argv)
            if argv[:2] == ['/usr/bin/ss', '-tinHe4']:
                return ('0 0 192.168.8.1:3000 192.168.8.2:554 ino:12 sk:abc\n'
                        '\t cubic bytes_received:1000\n')
            if argv[:4] == ['/usr/sbin/ip', '-j', 'route', 'get']:
                route = {'dst': '192.168.8.2', 'dev': 'eth0', 'prefsrc': '192.168.8.1'}
                if route_gateway:
                    route['gateway'] = '192.168.8.254'
                return json.dumps([route])
            self.assertEqual(argv, ['/usr/sbin/ip', '-j', 'neigh', 'show', 'to', '192.168.8.2', 'dev', 'eth0'])
            # Actual iproute2 omits `dev` when the CLI already filters it.
            return json.dumps([{'dst': '192.168.8.2', 'lladdr': '02:00:00:00:00:02', 'state': [neighbor_state]}])
        runtime.command = Mock(side_effect=command)
        return runtime, requests

    def test_actual_snapshot_uses_fixed_getobjects_and_filtered_neighbor_shape(self):
        runtime, requests = self.actual_snapshot_fixture()
        with patch.object(witness, 'bounded_read', return_value=json.dumps(objects()).encode()), \
             patch.object(witness.time, 'time', side_effect=[BOOT + 20, BOOT + 21]):
            current = runtime.snapshot()
        self.assertEqual(current['sources']['192.168.8.2']['mac'], '02:00:00:00:00:02')
        self.assertEqual(len(current['sources']['192.168.8.2']['sockets']), 1)
        self.assertEqual(runtime.owned_sockets.call_count, 2)
        self.assertEqual(runtime.instance.call_count, 2)
        runtime.opener.open.assert_called_once_with('http://127.0.0.1:8090/command/getObjects', timeout=3)
        self.assertEqual(len(requests), 3)

    def test_snapshot_rejects_unowned_socket_gateway_and_failed_neighbor(self):
        for kwargs, field in [({'owned_after': False}, 'sockets'), ({'route_gateway': True}, 'mac'),
                              ({'neighbor_state': 'FAILED'}, 'mac')]:
            runtime, _ = self.actual_snapshot_fixture(**kwargs)
            with patch.object(witness, 'bounded_read', return_value=json.dumps(objects()).encode()):
                current = runtime.snapshot()
            self.assertFalse(current['sources']['192.168.8.2'][field])

    def test_snapshot_final_read_catches_configuration_change_during_identity_check(self):
        runtime, _ = self.actual_snapshot_fixture()
        before = objects(); after = copy.deepcopy(before)
        after['cameras'][0]['settings']['active'] = False
        with patch.object(witness, 'bounded_read', side_effect=[json.dumps(before).encode(), json.dumps(after).encode()]):
            with self.assertRaisesRegex(ValueError, 'snapshot_identity_or_configuration_drift'):
                runtime.snapshot()

    def test_snapshot_process_start_change_rejects_even_same_pid(self):
        runtime, _ = self.actual_snapshot_fixture()
        first = snapshots()[0]['instance']; last = {**first, 'recorder_start_ticks': 1300}
        runtime.instance.side_effect = [first, last]
        with patch.object(witness, 'bounded_read', return_value=json.dumps(objects()).encode()):
            with self.assertRaisesRegex(ValueError, 'snapshot_identity_or_configuration_drift'):
                runtime.snapshot()


if __name__ == '__main__':
    unittest.main()
