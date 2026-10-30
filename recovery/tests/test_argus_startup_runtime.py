"""Synthetic hooks plus local subprocess checks; no Argus/Watchtower contact."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import types
import unittest
from unittest.mock import Mock, patch

from recovery import argus_startup_runtime as runtime
from recovery import argus_baseline_recording as recording
from recovery.tests.test_argus_normal_guard import policy, wrap
from recovery.tests.test_boot_inventory import BOOT, BOOT_ID, opaque


def config():
    p = policy(Path('/synthetic-normal'))
    manifest = {name: opaque(name) for name in (*recording.SOURCE_MODULES, *recording.OPTIONAL_SHARED_MODULES)}
    p.update(candidate_commit='a'*40, collector_sha256=runtime.core.digest(manifest),
             observation_issued_at=BOOT+10, observation_expires_at=BOOT+910)
    c = {**runtime.DEFAULT_CONFIG, 'mode':'observe','policy_status':'APPROVED','approval':True,
         'plan_id':p['observation_deployment_id'],'issued_at':BOOT+10,'expires_at':BOOT+910,
         'normal_policy':p,'source_sha256':manifest,'machine_sha256':opaque('machine'),
         'recorder_config_sha256':opaque('config'),'recording_volume_path':'/synthetic-media',
         'receiver_source_sha256':opaque('receiver')}
    c['unit_name']='bmes-argus-startup-'+c['plan_id'].replace('-','')[:12]
    return c


def properties(c):
    _, run = runtime.checked_config(c)
    return {'Id':c['unit_name']+'.service','LoadState':'loaded','ActiveState':'active','Type':'exec','User':'root',
        'ControlGroup':'/system.slice/'+c['unit_name']+'.service','InvocationID':'b'*32,
        'CPUAccounting':'yes','MemoryAccounting':'yes','CPUQuotaPerSecUSec':'400ms','MemoryMax':'536870912','RuntimeMaxUSec':'15min','TimeoutStopUSec':'2s',
        'PrivateTmp':'yes','NoNewPrivileges':'yes','ProtectSystem':'strict','ProtectHome':'read-only','KillMode':'control-group',
        'Nice':'10','ReadWritePaths':' '.join([c['state_root'],str(runtime.CONTROL),str(run)]),
        'RuntimeDirectory':run.name,'RuntimeDirectoryMode':'0700','CPUUsageNSec':'1234567','MemoryPeak':'24576000',
        'MemoryCurrent':'12000000','TasksCurrent':'1','IOReadBytes':'18446744073709551615','IOWriteBytes':'0'}


class FakeLocal:
    def __init__(self,c):
        self.c=c; self.props=properties(c); self.files={}; self.events=[]; self.calls=[]; self.fail_write=set()
        p=c['normal_policy']
        self.meta={'boot_id':BOOT_ID,'boot_started_at':BOOT,'recorder_instance_sha256':opaque('recorder-instance'),
            'inventory_sha256':p['inventory_sha256'],'host_sha256':p['host_sha256'],'storage_sha256':p['storage_sha256'],
            'recorder_config_sha256':c['recorder_config_sha256'],
            'storage':{'mount_verified':True,'free_percent':75,'available_bytes':75,'total_bytes':100}}
        self.result=types.SimpleNamespace(returncode=0,stdout=b'{}')
        self.mutate_after_run=None
    def host(self): self.events.append('host')
    def unit(self,name): self.events.append('unit'); return copy.deepcopy(self.props)
    def membership(self): return '0::'+self.props['ControlGroup']
    def directories(self,*args): self.events.append('directories')
    def sources(self,*args): self.events.append('sources')
    def marker(self,path): return str(path) in self.files
    def empty(self,path): return not any(k.startswith(str(path)+'/') for k in self.files)
    def write(self,path,value):
        self.events.append('write:'+Path(path).name)
        if str(path) in self.fail_write: raise OSError('synthetic write failure')
        if str(path) in self.files: raise FileExistsError
        self.files[str(path)]=copy.deepcopy(value)
    def read_owned(self,path): return copy.deepcopy(self.files[str(path)])
    def metadata(self,c): return copy.deepcopy(self.meta)
    def run(self,argv,raw,timeout,output_limit):
        self.calls.append((argv,json.loads(raw),timeout,output_limit))
        if self.mutate_after_run: self.mutate_after_run(self)
        return self.result


class StartupRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.c=config(); self.local=FakeLocal(self.c); self.now=BOOT+50
        self.r=runtime.Runtime(self.c,local=self.local,clock=lambda:self.now)
    def arm(self): self.r.arm(); self.local.events.clear()
    def report(self,kind='boot_roster',seq=1):
        payload=wrap(self.c['normal_policy'],kind,end=60,sequence=seq)
        result={'report_ready':True,'evidence':payload['evidence'],
                'recorder_instance_sha256':self.local.meta['recorder_instance_sha256'],'view_audit':[]}
        self.local.result=types.SimpleNamespace(returncode=0,stdout=json.dumps(result).encode())
        return result
    def test_disabled_no_host_state_source_clock_or_subprocess_access(self):
        local=Mock(); clock=Mock(side_effect=AssertionError)
        r=runtime.Runtime(runtime.DEFAULT_CONFIG,local=local,clock=clock)
        for result in (r.metadata(),r.arm(),r.collect('invalid',None,None),r.exchange({'bad':'raw'}),r.finish()):
            self.assertTrue(result['disabled'])
        local.assert_not_called(); self.assertEqual(local.mock_calls,[]); clock.assert_not_called()
    def test_exact_protected_paths_and_runtime_self_hash_required(self):
        root,run=runtime.checked_config(self.c)
        self.assertEqual(str(root),'/opt/bmes-argus-observation/candidates/'+'a'*40)
        self.assertEqual(self.c['state_root'],'/var/lib/bmes-argus-observation/startup-state')
        self.assertIn('argus_startup_runtime',self.c['source_sha256'])
        for key,value in [('state_root','/home/bmesecurity/startup'),('disable_file','/tmp/DISABLED'),('unit_name','AgentDVR'),
                          ('recording_volume_path','/private/../bad'),('maximum_reports',6)]:
            c=copy.deepcopy(self.c);c[key]=value
            with self.subTest(key=key),self.assertRaises(ValueError): runtime.checked_config(c)
        del self.c['source_sha256']['argus_startup_runtime']
        with self.assertRaisesRegex(ValueError,'release_binding'): runtime.checked_config(self.c)
    def test_unit_caps_and_membership_are_verified(self):
        self.assertTrue(runtime.check_unit(self.c,self.local.props,self.local.membership()))
        for key,value in [('Type','oneshot'),('CPUQuotaPerSecUSec','infinity'),('MemoryMax','infinity'),('ProtectHome','no'),
                          ('ReadWritePaths','/opt/AgentDVR'),('RuntimeMaxUSec','infinity'),('TimeoutStopUSec','10s'),
                          ('RuntimeDirectoryMode','0755'),('NoNewPrivileges','no')]:
            props=copy.deepcopy(self.local.props);props[key]=value
            with self.subTest(key=key),self.assertRaisesRegex(ValueError,'caps_unverified'):
                runtime.check_unit(self.c,props,self.local.membership())
        with self.assertRaisesRegex(ValueError,'identity_unverified'):
            runtime.check_unit(self.c,self.local.props,'0::/unrelated.service')
    def test_arm_is_create_only_and_process_restart_cannot_reuse_it(self):
        self.arm(); before=copy.deepcopy(self.local.files)
        restarted=runtime.Runtime(self.c,local=self.local,clock=lambda:self.now)
        with self.assertRaisesRegex(ValueError,'already_used'): restarted.arm()
        self.assertEqual(before,self.local.files)
        self.local.props['InvocationID']='c'*32
        with self.assertRaisesRegex(ValueError,'ownership_drift'): self.r.collect('boot_roster',1,None)
    def test_global_and_exact_run_disable_markers_prevent_collection(self):
        for marker in (self.c['disable_file'],runtime.REPORT_ROOT/'OBSERVATION_DISABLED',self.r.run_root/'OBSERVATION_DISABLED'):
            self.local.files.clear();self.arm();self.local.files[str(marker)]={}
            with self.subTest(marker=marker),self.assertRaisesRegex(ValueError,'startup_disabled'):
                self.r.collect('boot_roster',1,None)
        self.assertEqual(self.local.calls,[])
    def test_worker_fixed_command_limits_and_actual_nested_contract(self):
        self.arm(); expected=self.report(); result=self.r.collect('boot_roster',1,None)
        self.assertEqual(result,expected)
        argv,request,timeout,limit=self.local.calls[0]
        self.assertEqual(argv,['/usr/bin/env','--chdir='+str(self.r.root),'/usr/bin/python3','-E','-s','-B','-m','recovery.argus_startup_runtime','--worker'])
        self.assertEqual((timeout,limit),(90,262144));self.assertEqual(request['sequence'],1)
        self.assertEqual(request['expected_metadata'],self.local.meta)
    def test_worker_nonzero_unknown_and_malformed_results_never_retry(self):
        self.arm()
        for code,body in [(1,b'{}'),(0,b'{}'),(0,b'invalid'),(0,b'x'*262145)]:
            self.local.result=types.SimpleNamespace(returncode=code,stdout=body)
            before=len(self.local.calls)
            with self.assertRaises((ValueError,KeyError)): self.r.collect('boot_roster',1,None)
            self.assertEqual(len(self.local.calls),before+1)
    def test_completed_worker_drift_or_late_result_is_not_admitted(self):
        for mutation in (lambda h:h.meta.update(recorder_instance_sha256=opaque('other')),
                         lambda h:h.meta.update(inventory_sha256=opaque('other')),
                         lambda h:h.files.update({self.c['disable_file']:{}})):
            self.local=FakeLocal(self.c);self.r=runtime.Runtime(self.c,local=self.local,clock=lambda:self.now)
            self.arm();self.report();self.local.mutate_after_run=mutation
            with self.assertRaises(ValueError):self.r.collect('boot_roster',1,None)
            self.assertEqual(len(self.local.calls),1)
        self.local=FakeLocal(self.c);self.r=runtime.Runtime(self.c,local=self.local,clock=lambda:self.now)
        self.arm();self.report();self.local.mutate_after_run=lambda h:setattr(self,'now',self.c['expires_at'])
        with self.assertRaisesRegex(ValueError,'lease_expired'):self.r.collect('boot_roster',1,None)
    def test_expected_slot_mismatch_rejected_without_transport(self):
        self.arm();result=self.report();result['evidence']['inventory_sha256']=opaque('wrong')
        self.local.result.stdout=json.dumps(result).encode()
        with self.assertRaisesRegex(ValueError,'binding_drift'):self.r.collect('boot_roster',1,None)
        self.assertEqual(len(self.local.calls),1)
    def test_exchange_is_fixed_unprivileged_sender_and_never_reads_key(self):
        self.arm();request={'system_id':'argus-ser5','contract':runtime.normal.PREFLIGHT_CONTRACT,
                           'request_id':'660a0f25-fcf7-434a-990a-607493c5d0c9'}
        self.local.result.stdout=b'{"accepted":true}'
        self.assertEqual(self.r.exchange(request),{'accepted':True})
        argv,_,timeout,limit=self.local.calls[0]
        self.assertEqual(argv[:5],['/usr/sbin/runuser','-u','bmesecurity','--','/usr/bin/env'])
        self.assertEqual(argv[-2:],['--policy','/home/bmesecurity/argus-normal-observation/transport-send.json'])
        self.assertEqual((timeout,limit),(22,4096))
        with self.assertRaises(ValueError): self.r.exchange({'command':'arbitrary'})
        self.assertEqual(len(self.local.calls),1)
    def test_cleanup_close_is_plan_scoped_and_does_not_clear_disable_or_extend(self):
        self.arm();self.now=self.c['expires_at']+1;self.local.files[self.c['disable_file']]={}
        request={'system_id':'argus-ser5','contract':runtime.normal.CLOSE_CONTRACT,
                 'request_id':'660a0f25-fcf7-434a-990a-607493c5d0c9','observation_deployment_id':self.c['plan_id']}
        self.local.result.stdout=b'{"disabled":true}'
        self.assertEqual(self.r.exchange(request),{'disabled':True})
        self.assertIn(self.c['disable_file'],self.local.files)
        request['observation_deployment_id']='660a0f25-fcf7-434a-990a-607493c5d0c9'
        with self.assertRaisesRegex(ValueError,'close_scope'):self.r.exchange(request)
        self.assertEqual(len(self.local.calls),1)
    def test_cancelled_close_uses_actual_transport_disabled_boundary_without_key_or_network(self):
        self.arm();self.now=self.c['expires_at']+1;self.local.files[self.c['disable_file']]={}
        request={'system_id':'argus-ser5','contract':runtime.normal.CLOSE_CONTRACT,
                 'request_id':'660a0f25-fcf7-434a-990a-607493c5d0c9','observation_deployment_id':self.c['plan_id']}
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);(root/'OBSERVATION_DISABLED').touch()
            def actual_sender(argv,raw,timeout,limit):
                result=runtime.transport.send(json.loads(raw),{'mode':'observe','policy_status':'APPROVED',
                    'approval':True,'role':'send','expected_hostname':'unused'},runner=Mock(side_effect=AssertionError))
                return types.SimpleNamespace(returncode=0,stdout=json.dumps(result).encode())
            self.local.run=actual_sender
            with patch.dict(runtime.transport.ROOTS,{'send':root}),\
                 patch.object(runtime.transport,'key_bytes',side_effect=AssertionError),\
                 patch.object(runtime.transport,'runtime',side_effect=AssertionError):
                result=self.r.exchange(request)
        self.assertEqual(result,{'disabled':True})
        with self.assertRaises(ValueError):runtime.transport.checked_receipt(request,result,result.get('http_status'))
    def test_finish_after_expiry_accounts_while_loaded_and_preserves_unknown_counter(self):
        self.arm();self.now=self.c['expires_at']+1
        result=self.r.finish()
        self.assertTrue(result['disabled']);self.assertTrue(result['loaded_during_capture']);self.assertTrue(result['accounting_complete'])
        self.assertIsNone(result['resources']['IOReadBytes'])
        self.assertEqual(self.local.events[-1],'unit')
        self.assertEqual(self.local.calls,[])
    def test_finish_attempts_independent_control_marker_after_run_marker_failure(self):
        self.arm();self.local.fail_write.add(str(self.r.run_root/'OBSERVATION_DISABLED'))
        result=self.r.finish()
        self.assertFalse(result['disabled']);self.assertEqual(result['disable_markers'],{'run':False,'control':True})
        self.assertIn(self.c['disable_file'],self.local.files);self.assertTrue(result['accounting_complete'])
    def test_accounting_unknown_and_changed_caps_are_never_reported_success(self):
        self.arm();self.local.props.update(MemoryPeak='18446744073709551615',CPUUsageNSec='[not set]',PrivateTmp='no')
        result=self.r.finish()
        self.assertFalse(result['accounting_complete']);self.assertFalse(result['caps_verified'])
        self.assertIsNone(result['resources']['MemoryPeak'])
    def test_accounting_never_adopts_replacement_unit_invocation(self):
        self.arm()
        original=self.local.unit
        calls=[]
        def replaced(name):
            result=original(name);calls.append(name)
            if len(calls)==2:result['InvocationID']='c'*32
            return result
        self.local.unit=replaced
        with self.assertRaisesRegex(ValueError,'accounting_invocation_changed'):self.r.finish()
        self.assertIn(self.c['disable_file'],self.local.files)
    def test_bounded_subprocess_captures_large_worker_output_without_changing_sender_default(self):
        result=runtime.Local().run([sys.executable,'-c','print("x"*6000)'],b'',2,262144)
        self.assertEqual(result.returncode,0);self.assertEqual(len(result.stdout),6001)
        with self.assertRaises(ValueError):runtime.Local().run([sys.executable,'-c','print("x"*6000)'],b'',2,4096)
    def test_real_disabled_worker_cli_has_no_host_dependencies(self):
        request={'config':runtime.DEFAULT_CONFIG,'kind':'boot_roster','sequence':1,'receiver_state':None,'expected_metadata':None}
        result=subprocess.run([sys.executable,'-B','-m','recovery.argus_startup_runtime','--worker'],
                              input=json.dumps(request).encode(),capture_output=True,timeout=5)
        self.assertEqual(result.returncode,1);self.assertEqual(json.loads(result.stdout),{'disabled':True,'report_ready':False})
    def test_actual_roster_worker_builds_exact_contract_and_retains_missing_witnesses(self):
        self.arm()
        report=wrap(self.c['normal_policy'],'boot_roster',end=60)['evidence']
        measured={key:report[key] for key in ('boot_id','boot_started_at','recorder_instance_sha256',
            'measurement_started_at','observed_at','configured_views','witnesses')}
        measured['witnesses'].pop()
        measured['unknowns']=[{'slot':14,'reason':'no_source_progress'}]
        request={'config':self.c,'kind':'boot_roster','sequence':1,'receiver_state':None,'expected_metadata':self.local.meta}
        with patch.object(runtime,'Runtime',return_value=self.r),patch.object(runtime.presence,'collect_presence',return_value=measured) as collect,\
             patch.object(runtime.time,'time',return_value=self.now):
            result=runtime.worker(request)
        self.assertTrue(result['report_ready']);self.assertEqual(len(result['evidence']['witnesses']),3)
        self.assertEqual(len(result['evidence']['configured_views']),8)
        self.assertEqual(result['view_audit'],measured['unknowns'])
        self.assertEqual(collect.call_args.args[0]['helper_sha256'],self.c['source_sha256']['boot_source_witness'])
        self.assertEqual(collect.call_args.args[0]['window_seconds'],10)
        runtime.transport.structural_evidence(result['evidence'],'boot_roster')
    def test_recording_worker_passes_receiver_state_sequence_and_exact_disable_marker(self):
        self.arm(); state={'synthetic_accepted_receiver_state':True}
        request={'config':self.c,'kind':'recording','sequence':3,'receiver_state':state,'expected_metadata':self.local.meta}
        with patch.object(runtime,'Runtime',return_value=self.r),patch.object(recording,'collect_baseline',return_value={'report_ready':False}) as collect:
            result=runtime.worker(request)
        self.assertFalse(result['report_ready'])
        cp,actualstate,sequence=collect.call_args.args
        self.assertEqual((actualstate,sequence),(state,3))
        self.assertEqual(cp['disable_file'],str(self.r.run_root/'OBSERVATION_DISABLED'))
        self.assertEqual(cp['expires_at'],self.c['expires_at']-30)
        self.assertEqual(cp['recorder_instance_sha256'],self.local.meta['recorder_instance_sha256'])
        self.assertEqual(collect.call_count,1)
    def test_protected_directory_checks_intermediate_owner_and_writable_ancestors(self):
        fake=types.SimpleNamespace(st_uid=0,st_mode=0o40755)
        def metadata(path):
            if path==Path('/opt/candidates'):return types.SimpleNamespace(st_uid=1000,st_mode=0o40755)
            return fake
        with patch.object(Path,'is_symlink',return_value=False),patch.object(Path,'lstat',metadata):
            with self.assertRaisesRegex(ValueError,'directory_unprotected'):runtime.protected_directory('/opt/candidates/release/recovery')
    def test_source_location_and_intermediate_directory_are_checked(self):
        root,_=runtime.checked_config(self.c)
        with patch.object(runtime,'__file__',str(root/'recovery/argus_startup_runtime.py')),\
             patch.object(runtime,'protected_directory') as check,patch.object(recording,'verify_sources'),\
             patch.object(Path,'lstat',return_value=types.SimpleNamespace(st_uid=0,st_mode=0o100644,st_nlink=1)),\
             patch.object(Path,'is_symlink',return_value=False):
            runtime.Local().sources(self.c,root)
        self.assertIn(unittest.mock.call(root/'recovery/staged'),check.call_args_list)
        self.assertIn(unittest.mock.call(root/'recovery'),check.call_args_list)


if __name__=='__main__':unittest.main()
