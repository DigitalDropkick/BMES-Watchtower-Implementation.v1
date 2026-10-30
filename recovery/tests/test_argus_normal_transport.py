"""Fixed report-only transport with synthetic key, subprocess and HTTP adapters."""
import hashlib
import copy
import hmac
import io
import os
import signal
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import types
import time
import unittest
from unittest import mock

from recovery import argus_normal_transport as transport
from recovery.isolated_observation import canonical
from recovery.staged import argus_normal_guard as normal
from recovery.tests.test_argus_normal_guard import policy, wrap
from recovery.tests.test_boot_inventory import BOOT


class ArgusTransportTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.roots={role:self.root/role for role in ('send','relay')}
        for root in self.roots.values():root.mkdir(mode=0o700)
        (self.roots['send']/'ssh').mkdir(mode=0o700)
        (self.roots['send']/'ssh/known_hosts').write_text('synthetic-host-key-fixture-only\n')
        (self.roots['send']/'ssh/known_hosts').chmod(0o644)
        self.addCleanup(mock.patch.stopall)
        mock.patch.object(transport,'ROOTS',self.roots).start()
        self.runtime_check=transport.runtime
        mock.patch.object(transport,'runtime').start()
        self.secret=b'synthetic-test-key-only-not-a-production-key'
        key=self.roots['send']/'report-hmac.key';key.write_bytes(self.secret);key.chmod(0o600)
        self.payload=wrap(policy(self.root),'boot_roster',40,1)
        self.p=lambda role:{'mode':'observe','approval':True,'policy_status':'APPROVED','role':role,'expected_hostname':'synthetic'}
        self.receipt={'accepted':True,'http_status':202,'report_sha256':hashlib.sha256(canonical(self.payload)).hexdigest(),
                      'received_at':normal.stamp(BOOT+41),'received_at_unix':BOOT+41}
        p=policy(self.root)
        transition,_,roster_boot=normal.advance_trusted(p,None,None,self.payload,BOOT+41)
        self.receipt['state_ack']=normal.state_ack(transition['state'],roster_boot)

    def test_nested_credentials_urls_and_unknown_fields_rejected_before_key_or_ssh(self):
        for kind in ('boot_roster','recording'):
            original=wrap(policy(self.root),kind,40,1)
            for mutate in (lambda evidence:evidence.update(api_key='synthetic-private-value'),
                           lambda evidence:evidence.update(host_sha256='rtsp://private-camera/source')):
                value=copy.deepcopy(original);mutate(value['evidence'])
                runner=mock.Mock(side_effect=AssertionError('SSH must not start'))
                with mock.patch.object(transport,'key_bytes',side_effect=AssertionError('key must not be read')):
                    with self.assertRaises(ValueError):transport.send(value,self.p('send'),runner=runner)
                runner.assert_not_called()
        value=copy.deepcopy(self.payload)
        value['evidence']['witnesses'][0]['camera_url']='rtsp://private-camera/source'
        with mock.patch.object(transport,'key_bytes',side_effect=AssertionError('key must not be read')):
            with self.assertRaises(ValueError):transport.send(value,self.p('send'))

    def test_valid_unknown_recording_and_incomplete_roster_export_without_health_gate(self):
        value=wrap(policy(self.root),'recording',40,1)
        for device in value['evidence']['devices']:
            for view in device['views']:
                view.update(identity_observed=False,growth_measured=None,growth_bytes=None,
                            decode_verified=None,decoded_frames=None,media_observed_at=None,recording_now=None)
        value['evidence']['inventory_complete']=False
        self.assertEqual(json.loads(transport.checked_payload(value)),value)
        value=copy.deepcopy(self.payload);value['evidence']['witnesses']=[]
        self.assertEqual(json.loads(transport.checked_payload(value)),value)

    def test_disabled_path_never_reads_key_runs_subprocess_or_contacts_receiver(self):
        with mock.patch.object(transport,'key_bytes',side_effect=AssertionError('key read')):
            runner=mock.Mock(side_effect=AssertionError('ssh'))
            self.assertEqual(transport.send(None,transport.DEFAULT_POLICY,runner=runner),{'disabled':True})
            self.assertEqual(transport.relay(None,transport.DEFAULT_POLICY,opener=runner),{'disabled':True})
        runner.assert_not_called()

    def test_sender_uses_only_fixed_argus_key_command_host_and_exact_hmac_body(self):
        runner=mock.Mock(return_value=types.SimpleNamespace(returncode=0,stdout=canonical(self.receipt)))
        result=transport.send(self.payload,self.p('send'),runner=runner)
        self.assertEqual(result,self.receipt)
        argv=runner.call_args.args[0];kwargs=runner.call_args.kwargs
        self.assertEqual(argv[:5],['/usr/bin/ssh','-F','/dev/null','-p','22'])
        self.assertIn('UserKnownHostsFile='+str(self.roots['send']/'ssh/known_hosts'),argv)
        self.assertIn('ClearAllForwardings=yes',argv)
        self.assertEqual(argv[-2:],['astro@100.96.25.43','bmes-argus-recording-report-v1'])
        self.assertIn('StrictHostKeyChecking=yes',argv);self.assertIn('IdentityAgent=none',argv)
        self.assertNotIn('sentry',repr(argv));self.assertNotIn(self.secret.decode(),repr(argv))
        wire=json.loads(kwargs['input']);self.assertEqual(wire['payload'],self.payload)
        self.assertEqual(wire['signature'],hmac.new(self.secret,canonical(self.payload),hashlib.sha256).hexdigest())
        self.assertEqual(kwargs['timeout'],10)

    def test_disable_recheck_blocks_send_after_signing(self):
        def secret():
            (self.roots['send']/'OBSERVATION_DISABLED').touch()
            return self.secret
        runner=mock.Mock()
        with mock.patch.object(transport,'key_bytes',side_effect=secret):
            self.assertEqual(transport.send(self.payload,self.p('send'),runner=runner),{'disabled':True})
        runner.assert_not_called()

    def test_timeout_wrong_digest_or_wrong_status_remains_unconfirmed_without_retry(self):
        failures=[subprocess.TimeoutExpired('ssh',10),types.SimpleNamespace(returncode=1,stdout=b''),
                  types.SimpleNamespace(returncode=0,stdout=canonical({**self.receipt,'http_status':500})),
                  types.SimpleNamespace(returncode=0,stdout=canonical({**self.receipt,'report_sha256':'f'*64}))]
        for failure in failures:
            runner=mock.Mock(side_effect=failure) if isinstance(failure,Exception) else mock.Mock(return_value=failure)
            self.assertEqual(transport.send(self.payload,self.p('send'),runner=runner)['outcome'],'delivery_unconfirmed')
            self.assertEqual(runner.call_count,1)

    def test_other_system_arbitrary_command_and_unprotected_key_rejected(self):
        with self.assertRaisesRegex(ValueError,'unsupported_argus_report'):
            transport.send({**self.payload,'system_id':'sentry-ser5'},self.p('send'))
        with self.assertRaisesRegex(ValueError,'unsupported_argus_report'):
            transport.send({**self.payload,'command':'arbitrary'},self.p('send'))
        (self.roots['send']/'report-hmac.key').chmod(0o644)
        with self.assertRaisesRegex(ValueError,'unprotected_reporting_key'):
            transport.send(self.payload,self.p('send'))

    def test_fixed_loopback_relay_preserves_body_signature_and_real_receipt(self):
        response=mock.MagicMock();response.status=202
        response.read.return_value=canonical({**self.receipt,'ok':True})
        response.__enter__.return_value=response
        opener=mock.Mock();opener.open.return_value=response
        signature=hmac.new(self.secret,canonical(self.payload),hashlib.sha256).hexdigest()
        result=transport.relay({'payload':self.payload,'signature':signature},self.p('relay'),opener=opener)
        self.assertEqual(result,self.receipt)
        request=opener.open.call_args.args[0]
        self.assertEqual(request.full_url,'http://127.0.0.1:8792/field/report')
        self.assertEqual(request.get_header('X-ddk-system'),'argus-ser5')
        self.assertEqual(request.get_header('X-ddk-signature'),signature)
        self.assertEqual(request.data,canonical(self.payload));self.assertEqual(opener.open.call_args.kwargs['timeout'],5)

    def test_actual_bounded_child_rejects_oversize_stdout_and_discards_stderr(self):
        with self.assertRaisesRegex(ValueError,'report_transport_output_limit'):
            transport.bounded_report_run([sys.executable,'-c',
                'import sys; sys.stdout.write("x"*1000000); sys.stdout.flush()'],input=b'report',timeout=1)
        result=transport.bounded_report_run([sys.executable,'-c',
            'import sys; sys.stdin.buffer.read(); sys.stderr.write("private"*100000); print("ok")'],input=b'report',timeout=1)
        self.assertEqual(result.returncode,0);self.assertEqual(result.stdout,b'ok\n')

    def test_actual_child_stalled_stdin_is_bounded_and_runtime_rejects_wrong_account(self):
        with self.assertRaises(subprocess.TimeoutExpired):
            transport.bounded_report_run([sys.executable,'-c','import time; time.sleep(10)'],input=b'x'*100000,timeout=.1)
        with mock.patch.object(transport.os,'geteuid',return_value=0), \
                mock.patch.object(transport.pwd,'getpwuid',return_value=types.SimpleNamespace(pw_name='root')):
            with self.assertRaisesRegex(ValueError,'transport_runtime_mismatch'):
                self.runtime_check(self.p('send'),'send')

    def test_exited_leader_cannot_leave_pipe_holding_descendant_alive(self):
        pidfile=self.root/'synthetic-child.pid'
        code=('import os,pathlib,sys,time; child=os.fork(); '
              'sys.exit(0) if child else None; '
              'pathlib.Path(sys.argv[1]).write_text(str(os.getpid())); time.sleep(10)')
        try:
            with self.assertRaises(subprocess.TimeoutExpired):
                transport.bounded_report_run([sys.executable,'-c',code,str(pidfile)],input=b'report',timeout=.2)
            pid=int(pidfile.read_text())
            status=Path('/proc')/str(pid)/'stat'
            for _ in range(50):
                if not status.exists() or status.read_text().split(') ',1)[1].split()[0]=='Z':
                    break
                time.sleep(.01)
            if status.exists():
                self.assertEqual(status.read_text().split(') ',1)[1].split()[0],'Z')
        finally:
            if pidfile.exists():
                try:os.kill(int(pidfile.read_text()),signal.SIGKILL)
                except ProcessLookupError:pass

    def test_active_input_without_eof_has_its_own_finite_deadline(self):
        process=subprocess.Popen([sys.executable,'-c',
            'import sys; from recovery.argus_normal_transport import read_active_input; '
            'read_active_input(sys.stdin.buffer, timeout=.1)'],
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        began=time.monotonic()
        try:
            process.wait(timeout=2)
            self.assertNotEqual(process.returncode,0)
            self.assertIn(b'report_input_timeout',process.stderr.read())
            self.assertLess(time.monotonic()-began,2)
        finally:
            if process.poll() is None:
                process.kill();process.wait(timeout=1)
            process.stdin.close();process.stdout.close();process.stderr.close()

    def test_disabled_cli_does_not_read_stdin(self):
        config=self.root/'disabled.json';config.write_text(json.dumps(transport.DEFAULT_POLICY));config.chmod(0o600)
        stdin=mock.Mock();stdin.buffer.read.side_effect=AssertionError('stdin read')
        with mock.patch.object(sys,'argv',['transport','send','--policy',str(config)]),mock.patch.object(sys,'stdin',stdin),mock.patch.object(sys,'stdout',io.StringIO()) as output:
            transport.main()
        self.assertEqual(json.loads(output.getvalue()),{'disabled':True})
        stdin.buffer.read.assert_not_called()


if __name__=='__main__':unittest.main()
