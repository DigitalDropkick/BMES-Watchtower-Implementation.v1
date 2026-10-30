import contextlib
import copy
import io
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from recovery.deploy import argus_preservation_audit as audit


class PreservationAuditTests(unittest.TestCase):
    def test_modes_only_normalized_and_private_fields_not_printed(self):
        objects = {'cameras': [{'id': i, 'detector': {'recordmode': 6},
            'settings': {'active': True, 'source': 'synthetic-secret', 'usedbytes': 10},
            'recorder': {'buffer': 0, 'maxrecordtime': 900},
            'gpuNew': {'encoderMethod': 'Raw Live'}} for i in audit.VIEWS]}
        projected, constant_hash = audit.recording_projection(objects)
        self.assertNotIn('synthetic-secret', json.dumps(projected))
        detect = copy.deepcopy(objects)
        for camera in detect['cameras']:
            camera['detector']['recordmode'] = 0
        self.assertEqual(constant_hash, audit.recording_projection(detect)[1])
        detect['cameras'][0]['settings']['usedbytes'] += 1
        self.assertNotEqual(constant_hash, audit.recording_projection(detect)[1])

    def test_missing_or_duplicate_camera_rejected(self):
        for cameras in [[], [{'id': i} for i in audit.VIEWS] + [{'id': 11}]]:
            with self.assertRaises(ValueError):
                audit.recording_projection({'cameras': cameras})

    def test_database_read_only_projection_excludes_private_fields(self):
        db = sqlite3.connect(':memory:')
        db.executescript('''
            CREATE TABLE operational_state(scope,state,changed_at,private_note);
            CREATE TABLE blue_field_reports(system_id,payload);
            CREATE TABLE blue_setup_cycles(system_name,private_note);
            CREATE TABLE blue_readiness_checks(system_name,private_note);
            CREATE TABLE blue_confirmations(system_name,private_note);
            INSERT INTO operational_state VALUES('blue_moon:argus-ser5','DEPLOYED','now','synthetic-secret');
            INSERT INTO blue_confirmations VALUES('argus-ser5','synthetic-secret');
        ''')
        result = audit.database_projection(db)
        self.assertNotIn('synthetic-secret', json.dumps(result))
        self.assertEqual(result['argus-ser5']['normal_report_count'], 0)
        self.assertEqual(result['argus-ser5']['human_and_cycle_hashes']['blue_confirmations']['rows'], 1)
        with self.assertRaises(sqlite3.OperationalError):
            db.execute("INSERT INTO blue_field_reports VALUES('argus-ser5','forbidden')")
        self.assertEqual(db.execute('SELECT count(*) FROM blue_field_reports').fetchone()[0], 0)

    def test_file_read_bounded_and_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); target = root / 'file'; target.write_bytes(b'abc')
            self.assertEqual(audit.read(target, 3), b'abc')
            with self.assertRaises(ValueError):
                audit.read(target, 2)
            (root / 'link').symlink_to(target)
            with self.assertRaises(ValueError):
                audit.read(root / 'link')

    def test_actual_failure_message_is_redacted(self):
        output = io.StringIO()
        with patch('sys.argv', ['audit', '--role', 'argus']), patch.object(audit.os, 'geteuid', return_value=0), \
             patch.object(audit.signal, 'alarm'), patch.object(audit.signal, 'signal'), \
             patch.object(audit, 'argus', side_effect=ValueError('synthetic-secret')), contextlib.redirect_stdout(output):
            exit_code = audit.main()
        self.assertNotIn('synthetic-secret', output.getvalue())
        self.assertEqual(json.loads(output.getvalue())['outcome'], 'audit_incomplete')
        self.assertEqual(exit_code, 1)

    def test_failed_comparison_returns_nonzero_with_evidence(self):
        output = io.StringIO()
        value = {'checks': {'preserved': False}, 'observation': 'retained'}
        with patch('sys.argv', ['audit', '--role', 'argus']), patch.object(audit.os, 'geteuid', return_value=0), \
             patch.object(audit.signal, 'alarm'), patch.object(audit.signal, 'signal'), \
             patch.object(audit, 'argus', return_value=value), contextlib.redirect_stdout(output):
            self.assertEqual(audit.main(), 2)
        self.assertEqual(json.loads(output.getvalue())['result'], value)

    def test_matching_comparison_returns_zero(self):
        with patch('sys.argv', ['audit', '--role', 'argus']), patch.object(audit.os, 'geteuid', return_value=0), \
             patch.object(audit.signal, 'alarm'), patch.object(audit.signal, 'signal'), \
             patch.object(audit, 'argus', return_value={'checks': {'preserved': True}}), \
             contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(audit.main(), 0)

    def test_finite_collection_units_listed_without_unrelated_units(self):
        listed = 'bmes-rp-abc.service loaded active running private description\nforeign.service loaded active running private description\n'
        with patch.object(audit, 'run', return_value=listed):
            value = audit.units()
        self.assertEqual(value['loaded'], [['bmes-rp-abc.service', 'loaded', 'active', 'running']])
        self.assertNotIn('private', json.dumps(value))
        self.assertNotIn('foreign', json.dumps(value))


if __name__ == '__main__':
    unittest.main()
