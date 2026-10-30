"""Private framing/process boundaries with explicitly synthetic endpoints."""
import copy
import hashlib
import json
import os
from pathlib import Path
import signal
import struct
import subprocess
import sys
import tempfile
import threading
import time
import types
import unittest
from unittest.mock import Mock,patch

from recovery import argus_private_provisioning as private
from recovery.tests.test_boot_inventory import BOOT,opaque

PLAN='f566e9b4-946c-46d0-869f-76092c4dcc19'


def config():
    return {**private.DEFAULT_CONFIG,'mode':'prepare','policy_status':'APPROVED','approval':True,
        'plan_id':PLAN,'tools_commit':'a'*40,'issued_at':BOOT,'expires_at':BOOT+900,
        'source_bindings':{role:{'tools_manifest_sha256':opaque(role),'installed_manifest_sha256':opaque(role+'installed')}
                           for role in private.HOSTS}}


def success():
    return {'plan_id':PLAN,'outcome':'PREPARED_DISABLED','observation_enabled':False,'credential_write_state':'complete',
            'credentials_created':True,'credential_files_written':3,'handoff_confirmed':True,'cleanup_required':True,
            'access_sha256':'c'*64}


class PrivateTests(unittest.TestCase):
    def watchtower_endpoint(self,receipt):
        """Use real endpoint branching; only framing and provision are test seams."""
        read_a,write_a=os.pipe();read_b,write_b=os.pipe()
        try:
            with os.fdopen(read_a,'rb') as input_,os.fdopen(write_b,'wb') as output:
                provider=Mock(return_value={'prepared':False,'plan_id':PLAN})
                modules={'argus_report_provision':types.SimpleNamespace(cleanup=None),
                    'argus_watchtower_provision':types.SimpleNamespace(prepare=provider)}
                begin=private.frame('begin',PLAN,PLAN,{})
                bundle=private.frame('bundle',PLAN,PLAN,{'plan_id':PLAN})
                with patch.object(private,'receive',side_effect=[begin,bundle]),patch.object(private,'send') as send:
                    status=private._endpoint('watchtower',PLAN,modules,stdin=input_,stdout=output,
                        plan={'plan_id':PLAN,'mode':'prepare','policy_status':'APPROVED','approval':True},
                        bootstrap_receipt=receipt)
                return status,provider,send
        finally:os.close(write_a);os.close(read_b)
    def test_watchtower_endpoint_passes_verified_loader_receipt_to_actual_prepare_boundary(self):
        receipt={'checked':True,'role':'watchtower','candidate_commit':private.CANDIDATE,
            'candidate_root':'/opt/bmes-argus-administration/runtime/'+private.CANDIDATE,
            'tools_manifest_sha256':'e'*64,'installed_manifest_sha256':'f'*64}
        status,provider,send=self.watchtower_endpoint(receipt)
        self.assertEqual(status,0);provider.assert_called_once()
        self.assertIs(provider.call_args.kwargs['bootstrap_receipt'],receipt)
        self.assertEqual(send.call_args_list[0].args[1]['payload'],{'ready':True})
        self.assertNotIn('bootstrap_receipt',send.call_args_list[-1].args[1]['payload'])
    def test_watchtower_endpoint_refuses_missing_wrong_role_or_old_home_runtime_receipt(self):
        valid={'checked':True,'role':'watchtower','candidate_commit':private.CANDIDATE,
            'candidate_root':'/opt/bmes-argus-administration/runtime/'+private.CANDIDATE}
        for value in (None,{**valid,'role':'argus'},{**valid,'checked':1},
                      {**valid,'candidate_root':'/opt/ddk-watchtower/argus-normal-observation'},
                      {**valid,'candidate_commit':'a'*40}):
            with self.subTest(value=value),self.assertRaisesRegex(ValueError,'verified_loader_required'):
                self.watchtower_endpoint(value)
    def test_disabled_has_no_child_clock_or_state(self):
        self.assertEqual(private.coordinate(private.DEFAULT_CONFIG,'/unreachable',factory=Mock(side_effect=AssertionError),
            clock=Mock(side_effect=AssertionError)),{'disabled':True,'prepared':False,'observation_enabled':False})
    def test_frame_roundtrip_and_typed_correlation(self):
        read,write=os.pipe();value=private.frame('begin',PLAN,PLAN,{})
        try:
            private.send(write,value,time.monotonic()+1)
            got=private.receive(read,time.monotonic()+1)
            self.assertEqual(private.checked_frame(got,'begin',PLAN,PLAN),{})
            got['schema_version']=True
            with self.assertRaises(ValueError):private.checked_frame(got,'begin',PLAN,PLAN)
        finally:os.close(read);os.close(write)
    def test_oversize_duplicate_nonfinite_eof_and_timeout_are_bounded(self):
        for raw in (struct.pack('!I',private.MAX_FRAME+1),struct.pack('!I',13)+b'{"a":1,"a":2}',
                    struct.pack('!I',9)+b'{"a":NaN}'):
            read,write=os.pipe()
            try:
                os.write(write,raw);os.close(write);write=None
                with self.assertRaises((ValueError,json.JSONDecodeError)):private.receive(read,time.monotonic()+.1)
            finally:os.close(read);os.close(write) if write is not None else None
        read,write=os.pipe();start=time.monotonic()
        try:
            with self.assertRaises(ValueError):private.receive(read,time.monotonic()+.02)
        finally:os.close(read);os.close(write)
        self.assertLess(time.monotonic()-start,.2)
    def test_prepared_receipts_cannot_hide_partial_state_or_int_booleans(self):
        self.assertEqual(private.public_argus(success(),PLAN)['outcome'],'PREPARED_DISABLED')
        for key,value in [('credentials_created',1),('credentials_created',False),('credential_files_written',2),
                          ('credential_write_state','partial_or_unknown'),('handoff_confirmed',False),('access_sha256',None)]:
            result=success();result[key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):private.public_argus(result,PLAN)
    def test_partial_unknown_is_preserved_without_unknown_extra_payload(self):
        value={**success(),'outcome':'UNKNOWN','credential_write_state':'partial_or_unknown',
            'credentials_created':None,'credential_files_written':1,'handoff_confirmed':False,'secret':'DO-NOT-OUTPUT'}
        result=private.public_argus(value,PLAN)
        self.assertIsNone(result['credentials_created']);self.assertEqual(result['credential_files_written'],1)
        self.assertNotIn('secret',result)
    def test_completed_child_never_signals_reaped_process_group(self):
        child=private.Child([sys.executable,'-c','pass'])
        child.process.wait(timeout=2)
        with patch.object(private.os,'killpg') as kill:child.close()
        kill.assert_not_called()
    def test_hung_child_is_stopped_with_owned_group_and_bounded_wait(self):
        child=private.Child([sys.executable,'-c','import time;time.sleep(60)']);start=time.monotonic()
        child.close()
        self.assertIsNotNone(child.process.returncode);self.assertLess(time.monotonic()-start,2)
    def test_endpoint_rejects_terminal_or_file_output_before_private_plan_read(self):
        with tempfile.TemporaryFile() as output,tempfile.TemporaryFile() as input_:
            with self.assertRaisesRegex(ValueError,'dedicated_pipes'):
                private.endpoint('argus',PLAN,{},stdin=input_,stdout=output)
    def test_existing_operator_auth_agent_is_preserved_only_in_child_environment(self):
        with patch.dict(os.environ,{'SSH_AUTH_SOCK':'/synthetic/operator-agent'}),patch.object(private.subprocess,'Popen') as popen:
            private.Child(['/fixed/operator/ssh'])
        self.assertEqual(popen.call_args.kwargs['env']['SSH_AUTH_SOCK'],'/synthetic/operator-agent')
        self.assertEqual(popen.call_args.kwargs['stderr'],subprocess.DEVNULL)
    def test_boolean_protocol_and_bundle_versions_are_rejected(self):
        c=config();c['schema_version']=True
        with self.assertRaises(ValueError):private.validate(c,BOOT+20)
        bundle={'schema_version':1,'system':'argus-ser5','plan_id':PLAN,'candidate_commit':private.CANDIDATE,
            'issued_at':BOOT,'expires_at':BOOT+900,'collector_sha256':'a'*64,'normal_policy':{},'source_sha256':{},
            'public_key':'ssh-ed25519 AAAA bmes-argus-observation:'+PLAN,'hmac_key_hex':'ab'*32}
        private.validate_bundle(bundle,config())
        bundle['schema_version']=True
        with self.assertRaises(ValueError):private.validate_bundle(bundle,config())
    def test_command_binds_roles_loader_source_and_fixed_root_operation(self):
        for role in private.HOSTS:
            argv=private.command(config(),role)
            self.assertIn('40s',argv);self.assertIn('--private-endpoint',argv)
            self.assertIn('/opt/bmes-argus-window-tools/'+'a'*40+'/recovery/deploy/argus_bootstrap_loader.py',argv)
            self.assertIn('Hostname='+private.HOSTS[role][0],argv)
            self.assertIn('argus' if role=='argus' else private.HOSTS[role][0],argv)
            self.assertNotIn('hmac',json.dumps(argv));self.assertNotIn('api_key',json.dumps(argv))

class RealSubprocessTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.shared=self.root/'shared';self.shared.mkdir()
        self.cfg=config()
        from recovery import argus_baseline_recording as recording
        from recovery.tests.test_boot_inventory_capture import policy
        from recovery.staged import argus_normal_guard as normal
        sources={name:hashlib.sha256(('synthetic source '+name).encode()).hexdigest()
                 for name in (*recording.SOURCE_MODULES,*recording.OPTIONAL_SHARED_MODULES)}
        p={**normal.DEFAULT_POLICY,**policy(),'candidate_commit':private.CANDIDATE,
           'runtime_source':str(self.shared/'watchtower-fixture/runtime'),
           'disable_file':str(self.shared/'watchtower-fixture/state/control/OBSERVATION_DISABLED'),
           'observation_deployment_id':PLAN,'observation_issued_at':BOOT,'observation_expires_at':BOOT+900,
           'collector_sha256':hashlib.sha256(private.canonical(sources)).hexdigest()}
        (self.shared/'public-context.json').write_text(json.dumps({'config':self.cfg,'source_sha256':sources,'normal_policy':p}))
        self.fixture=Path(__file__).parent/'fixtures/argus_private_subprocess.py'
    def commands(self,argus='normal',wt='normal'):
        return {role:[sys.executable,'-E','-s','-B',str(self.fixture),role,str(self.shared),behavior]
                for role,behavior in [('argus',argus),('watchtower',wt)]}
    def run_pair(self,**kwargs):
        with patch.object(private,'COORDINATOR_HANDOFF_SECONDS',kwargs.pop('budget',6)):
            return private.coordinate(self.cfg,self.root/'state',commands=self.commands(**kwargs),clock=lambda:BOOT+20)
    def assert_private(self,result):
        public=json.dumps(result)
        self.assertNotIn('ab'*32,public);self.assertNotIn('SYNTHETIC-NOT-A-KEY',public)
        for path in (self.root/'state').rglob('*'):
            if path.is_file():
                self.assertNotIn('ab'*32,path.read_text());self.assertNotIn('SYNTHETIC-NOT-A-KEY',path.read_text())
    def test_actual_helpers_shared_schemas_through_two_captured_children(self):
        result=self.run_pair()
        self.assertTrue(result['prepared'],result);self.assertEqual(result['outcome'],'PREPARED_DISABLED')
        self.assertEqual(result['argus']['credential_files_written'],3)
        self.assertTrue(result['watchtower']['cleanup_armed']);self.assertFalse(result['observation_enabled'])
        self.assert_private(result)
        with self.assertRaises(FileExistsError):self.run_pair()
    def test_actual_delayed_peer_succeeds_inside_one_handoff_budget(self):
        start=time.monotonic();result=self.run_pair(wt='delay')
        self.assertTrue(result['prepared'],result);self.assertGreater(time.monotonic()-start,.35)
        self.assert_private(result)
    def test_partial_argus_write_never_launches_watchtower(self):
        result=self.run_pair(argus='partial')
        self.assertFalse(result['prepared']);self.assertEqual(result['remote_roles_started'],['argus'])
        self.assertIsNone(result['argus']['credentials_created'])
        self.assertEqual(result['argus']['credential_files_written'],1);self.assert_private(result)
    def test_wrong_or_unknown_peer_keeps_durable_unknown_no_retry(self):
        result=self.run_pair(wt='wrong-receipt')
        self.assertFalse(result['prepared']);self.assertEqual(result['outcome'],'UNKNOWN');self.assertTrue(result['cleanup_required'])
        self.assert_private(result)
        with self.assertRaises(FileExistsError):self.run_pair()
    def test_blocked_peer_uses_total_deadline_and_closes_both_children(self):
        start=time.monotonic();result=self.run_pair(wt='hang',budget=.35)
        self.assertFalse(result['prepared']);self.assertLess(time.monotonic()-start,2)
        self.assertEqual(result['remote_roles_started'],['argus','watchtower']);self.assert_private(result)
    def test_independent_endpoint_deadline_stops_hung_argus_before_bundle(self):
        start=time.monotonic();result=self.run_pair(argus='endpoint-hang')
        self.assertFalse(result['prepared']);self.assertEqual(result['remote_roles_started'],['argus'])
        self.assertLess(time.monotonic()-start,2);self.assert_private(result)


if __name__=='__main__':unittest.main()
