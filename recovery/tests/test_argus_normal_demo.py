"""Actual local HTTP and saved demo checks; all reports and clocks synthetic."""
import json
from pathlib import Path
import socket
import sqlite3
import tempfile
import types
import unittest
from unittest.mock import patch

from recovery import argus_normal_demo as demo


class NormalDemoTests(unittest.TestCase):
    def test_full_walkthrough_actual_local_http_and_durable_artifacts(self):
        connections = []
        original = socket.create_connection
        def local_only(address, *args, **kwargs):
            self.assertEqual(address[0], '127.0.0.1')
            self.assertNotEqual(address[1], 8792)
            connections.append(address)
            return original(address, *args, **kwargs)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / 'demo'
            with patch.object(socket, 'create_connection', side_effect=local_only):
                result = demo.run(root)
            self.assertEqual(result['outcome'], 'PASS')
            self.assertEqual(len(connections), 10)
            events = {e['name']: e for e in result['events']}
            self.assertEqual([events[name]['field_state'] for name in ('fresh','stale','fresh-again','missing','invalid','disabled')],
                             ['healthy','report_stale','healthy','unknown','unknown','unknown'])
            self.assertFalse(events['before-gate']['baseline_established'])
            self.assertEqual(events['five-minute-gate']['expected_devices'], 5)
            self.assertEqual(events['five-minute-gate']['expected_views'], 6)
            self.assertTrue(result['human_and_operational_records_unchanged'])
            self.assertTrue(all(result['cleanup'][key] for key in ('listener_closed','synthetic_key_removed','observation_disabled')))
            self.assertFalse((root / 'synthetic-auth').exists())
            self.assertEqual(json.loads((root / 'result.json').read_text())['outcome'], 'PASS')
            self.assertNotIn('synthetic-demo-only-public-fixture', (root / 'result.json').read_text())
            self.assertIn('Synthetic cameras and simulated time.', (root / 'index.html').read_text())
            with sqlite3.connect(root / 'normal-demo.sqlite3') as db:
                self.assertEqual(db.execute('SELECT count(*) FROM blue_field_reports').fetchone()[0], 6)
                self.assertEqual(db.execute('SELECT count(*) FROM argus_normal_reports').fetchone()[0], 6)
                self.assertEqual(db.execute('SELECT status FROM blue_readiness_checks').fetchone()[0], 'PENDING')
            self.assertEqual((root / 'normal-demo.sqlite3').stat().st_mode & 0o777, 0o600)
            demo.cleanup(root)
            self.assertFalse(root.exists())

    def test_failure_after_listener_start_closes_and_retains_explicit_failure(self):
        def fail(instance):
            instance.open()
            raise ValueError('synthetic-unexpected-failure')
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / 'failed'
            with patch.object(demo.Demo, 'walkthrough', fail):
                with self.assertRaisesRegex(RuntimeError, 'demo_failed_see_retained_result'):
                    demo.run(root)
            result = json.loads((root / 'result.json').read_text())
            self.assertEqual(result['outcome'], 'FAIL')
            self.assertEqual(result['failure_type'], 'ValueError')
            self.assertTrue(result['cleanup']['listener_closed'])
            self.assertTrue(result['cleanup']['synthetic_key_removed'])
            self.assertTrue((root / 'OBSERVATION_DISABLED').exists())

    def test_existing_artifact_and_unexpected_cleanup_files_are_preserved(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            with self.assertRaisesRegex(ValueError, 'demo_output_must_be_new'):
                demo.run(root)
            (root / 'DEMO-ONLY').write_text(demo.MARKER + '\n')
            private = root / 'unrelated.txt'; private.write_text('preserve-me')
            with self.assertRaisesRegex(ValueError, 'unexpected_file_preserved_no_cleanup'):
                demo.cleanup(root)
            self.assertEqual(private.read_text(), 'preserve-me')

    def test_viewer_embeds_data_without_script_termination(self):
        html = demo.render({'note': '</script><script>untrusted</script>'})
        self.assertNotIn('</script><script>untrusted', html)
        self.assertIn('\\u003c/script>', html)
        self.assertIn('Cleanup is not fully verified.', html)
        self.assertIn("r.outcome==='PASS'?", html)

    def test_archive_revision_is_explicit_and_cannot_override_a_checkout(self):
        with patch.object(demo.subprocess, 'run', return_value=types.SimpleNamespace(returncode=128, stdout='')):
            self.assertEqual(demo.source_revision('a' * 40),
                             {'source_commit': 'a' * 40, 'source_revision_origin': 'declared_archive'})
            self.assertIsNone(demo.source_revision()['source_commit'])
        with patch.object(demo.subprocess, 'run', return_value=types.SimpleNamespace(returncode=0, stdout='b' * 40)):
            with self.assertRaisesRegex(ValueError, 'declared_source_commit_disagrees'):
                demo.source_revision('a' * 40)


if __name__ == '__main__':
    unittest.main()
