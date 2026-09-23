import importlib.util
from pathlib import Path
import unittest
import sys

spec=importlib.util.spec_from_file_location('bridge_install',Path(__file__).resolve().parents[1]/'install.py')
installer=importlib.util.module_from_spec(spec); spec.loader.exec_module(installer)
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import rollback


class RouteTests(unittest.TestCase):
    def test_rollback_refuses_concurrent_changes_and_preserves_backup(self):
        before=b'original route'; after=b'original route plus bridge'
        record={'oldTarget':None,'oldUnit':False,'caddyBefore':installer.digest(before),'caddyAfter':installer.digest(after)}
        self.assertEqual(rollback.original_route(record,after,before),before)
        self.assertEqual(rollback.original_route(record,before,before),before)
        with self.assertRaises(RuntimeError): rollback.original_route(record,after+b' concurrent edit',before)
        with self.assertRaises(RuntimeError): rollback.original_route(record,after,b'wrong backup')
        with self.assertRaises(RuntimeError): rollback.original_route({**record,'oldTarget':'prior-release'},after,before)

    def test_installed_native_source_must_match_reviewed_syntax(self):
        source=(Path(__file__).parent/'fixtures/blue_readiness.py').read_bytes()
        self.assertTrue(installer.reviewed_native(source))
        self.assertTrue(installer.reviewed_native(b'# harmless site comment\n'+source+b'\n'))
        self.assertFalse(installer.reviewed_native(source+b'\nUNREVIEWED_BEHAVIOR = True\n'))
        self.assertFalse(installer.reviewed_native(b'not valid python !'))

    def test_only_new_path_added_and_retry_does_not_duplicate(self):
        original='watchtower.digital-dropkick.com {\n route {\n  reverse_proxy /field/report 127.0.0.1:8792\n  reverse_proxy /heartbeat/sentinel 127.0.0.1:8790\n  respond "Not found" 404\n }\n}\n'
        revised=installer.routed(original)
        self.assertEqual(revised.replace('  '+installer.ROUTE+'\n',''),original)
        self.assertEqual(installer.routed(revised),revised)

    def test_ambiguous_or_other_customer_route_is_refused(self):
        for original in ['another.example {\n respond "Not found" 404\n}',
                         'watchtower.digital-dropkick.com {}\nother.example {\n respond "Not found" 404\n}',
                         'watchtower.digital-dropkick.com {\n reverse_proxy /controls/old 127.0.0.1:7\n respond "Not found" 404\n}']:
            with self.assertRaises(RuntimeError): installer.routed(original)
