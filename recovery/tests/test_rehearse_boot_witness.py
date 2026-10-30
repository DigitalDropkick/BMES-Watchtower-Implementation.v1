"""Actual sealed-memory loader and local orchestration; no remote execution."""
import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock

from recovery.deploy import rehearse_boot_witness as driver
from recovery.tests.test_boot_source_witness import snapshots


def failure():
    return {'schema_version': 1, 'scope': 'one_passive_source_rehearsal', 'outcome': 'UNKNOWN',
            'source_sha256': driver.SOURCE_HASHES, 'error_class': 'ValueError', 'error_reason': None,
            'installed': False, 'recording_proof': False, 'boot_qualification': False, 'report_sent': False}


class RehearseBootWitnessTests(unittest.TestCase):
    def test_actual_memfd_loader_preserves_source_file_hash_and_prevents_writes(self):
        program = driver.memory_program(driver.source_bytes()) + '''
from pathlib import Path
from recovery import boot_source_witness as witness
fd=memory_sources[-1]
try:
 os.write(fd,b'changed')
 sealed=False
except PermissionError:
 sealed=True
print(json.dumps({'sealed':sealed,'source_matches':hashlib.sha256(Path(witness.__file__).read_bytes()).hexdigest()==SOURCE_HASHES['boot_source_witness'],'memory_file':witness.__file__.startswith('/proc/self/fd/')}))
'''
        completed = subprocess.run([sys.executable, '-B', '-'], input=program, text=True, capture_output=True, timeout=5)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(json.loads(completed.stdout), {'sealed': True, 'source_matches': True, 'memory_file': True})

    def test_actual_remote_orchestration_with_only_host_boundary_replaced(self):
        first, last = snapshots()
        program = driver.memory_program(driver.source_bytes())
        # Tuple-keyed private socket fixtures are represented as Python literals,
        # exactly as the actual in-memory module would hold them; never exported.
        program += '\nFIRST=' + repr(first) + '\nLAST=' + repr(last) + '\n'
        program += '''
from recovery import boot_source_witness as witness
import time
class FakeReader:
 calls=0
 def __init__(self,policy): self.end=time.monotonic()+75
 def snapshot(self):
  FakeReader.calls+=1
  return FIRST
def collect(policy,reader):
 assert policy['configuration_sha256']==FIRST['configuration']['sha256']
 assert policy['expires_at']-policy['issued_at']==90
 assert policy['window_seconds']==10
 reader.snapshot();reader.snapshot()
 result=witness.public_presence(FIRST,LAST);result['elapsed_seconds']=12
 return result
witness.ActualReader=FakeReader;witness.collect_presence=collect
'''
        # The test process has no production /etc/machine-id dependency.
        program += "witness.bounded_read=lambda *args:b'test-machine-id\\n'\n"
        program += driver.REMOTE_MAIN
        program += "print(json.dumps({'snapshot_calls':FakeReader.calls}))\n"
        completed = subprocess.run([sys.executable, '-B', '-'], input=program, text=True, capture_output=True, timeout=5)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        result, calls = map(json.loads, completed.stdout.splitlines())
        self.assertEqual(driver.validate_result(result)['outcome'], 'OBSERVED')
        self.assertEqual(calls, {'snapshot_calls': 3})
        self.assertFalse(result['boot_qualification'])
        self.assertEqual(result['resources']['address_space_limit_bytes'], 268435456)
        leaked = copy.deepcopy(result); leaked['resources']['cpu_user_seconds'] = 'private-data'
        with self.assertRaisesRegex(ValueError, 'invalid_resource_result'):
            driver.validate_result(leaked)

    def test_source_edit_is_rejected_before_ssh_or_claim(self):
        source = driver.source_bytes(); source['boot_source_witness'] += b'\n'
        with self.assertRaisesRegex(ValueError, 'reviewed_source_mismatch'):
            driver.memory_program(source)

    def test_fixed_ssh_one_claim_no_repeat(self):
        with tempfile.TemporaryDirectory() as parent:
            path = Path(parent) / 'new'
            def run(argv, **kwargs):
                self.assertTrue((path / 'claim.json').is_file())
                self.assertEqual(argv, driver.SSH_ARGV)
                self.assertEqual(kwargs['timeout'], 100)
                self.assertIn('HostName=100.69.40.117', argv)
                self.assertIn('User=bmesecurity', argv)
                self.assertIn('StrictHostKeyChecking=yes', argv)
                self.assertIn('os.memfd_create', kwargs['input'])
                return subprocess.CompletedProcess(argv, 0, json.dumps(failure()), '')
            runner = Mock(side_effect=run)
            result = driver.run(path, runner=runner)
            self.assertEqual(result, failure())
            self.assertEqual(runner.call_count, 1)
            self.assertEqual((path / 'result.json').stat().st_mode & 0o777, 0o600)
            with self.assertRaisesRegex(ValueError, 'new_private_directory_required'):
                driver.run(path, runner=runner)
            self.assertEqual(runner.call_count, 1)

    def test_timeout_retains_unknown_claim_and_never_retries(self):
        with tempfile.TemporaryDirectory() as parent:
            runner = Mock(side_effect=subprocess.TimeoutExpired(['private-command'], 100))
            path = Path(parent) / 'new'
            result = driver.run(path, runner=runner)
            self.assertEqual(result['outcome'], 'UNKNOWN')
            self.assertTrue(result['claim_retained'])
            self.assertFalse(result['retry_performed'])
            self.assertEqual(runner.call_count, 1)
            self.assertNotIn('private-command', (path / 'result.json').read_text())

    def test_bad_output_retained_only_as_digest_without_secret_text(self):
        with tempfile.TemporaryDirectory() as parent:
            path = Path(parent) / 'new'
            runner = Mock(return_value=subprocess.CompletedProcess([], 1, 'private-secret', 'private-secret'))
            result = driver.run(path, runner=runner)
            self.assertEqual(result['outcome'], 'UNKNOWN')
            self.assertTrue((path / 'transport.json').is_file())
            self.assertTrue(all('private-secret' not in p.read_text() for p in path.iterdir()))

    def test_public_contract_rejects_extra_fields_or_unscoped_claim(self):
        for change in ({'secret': 'untrusted'}, {'report_sent': True}, {'source_sha256': {}},
                       {'error_class': 'untrusted message with secret'}, {'error_reason': 'private-secret'}):
            with self.assertRaises(ValueError):
                driver.validate_result({**failure(), **change})

    def test_explicit_cli_flag_required_without_host_call(self):
        completed = subprocess.run([sys.executable, '-B', '-m', 'recovery.deploy.rehearse_boot_witness',
                                    '--directory', '/tmp/not-used-bmes-passive'], capture_output=True, text=True, timeout=5)
        self.assertEqual(completed.returncode, 2)
        self.assertIn('nothing ran', completed.stderr)


if __name__ == '__main__':
    unittest.main()
