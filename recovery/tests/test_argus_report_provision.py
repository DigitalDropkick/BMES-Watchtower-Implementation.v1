"""Synthetic credential values/files only; no crypto generation or host access."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock,patch

from recovery import argus_report_provision as provision
from recovery.tests.test_argus_startup_runtime import config
from recovery.tests.test_boot_inventory import BOOT,BOOT_ID,opaque


class Crypto:
    def __init__(self):self.calls=0;self.available=True
    def check(self):
        if not self.available:raise ImportError('synthetic unavailable')
    def generate(self,plan):
        self.calls+=1
        return (b'-----BEGIN OPENSSH PRIVATE KEY-----\nSYNTHETIC-NOT-A-KEY\n',
                b'ssh-ed25519 SYNTHETIC-NOT-A-KEY bmes-argus-observation:'+plan.encode()+b'\n',b'f'*64+b'\n')


class Host(provision.Host):
    def __init__(self,base,sender):self.base=base;self.sender=sender;self.writes=0;self.fail_write=None;self.checks=0
    def check(self,request):self.checks+=1
    def inspect(self,request):
        raw=(self.base/'startup-config.json').read_bytes()
        provision.require(provision.sha(raw)==request['expected_before']['startup_config_sha256'],'provision_startup_changed')
        provision.require(json.loads(raw)['plan_id'] is None,'provision_existing_plan_not_adopted')
        for name in provision.cleanup.ROLES['argus']['files']:
            provision.require(not Path(name).exists() and not Path(name).is_symlink(),'provision_existing_credential')
        provision.require((self.base/'control/OBSERVATION_DISABLED').is_file(),'missing_stop')
        return raw
    def assert_disabled(self,request):
        provision.require(json.loads((self.base/'startup-config.json').read_bytes())==request['startup_config'],
                          'provision_disabled_binding_changed')
        provision.require((self.base/'control/OBSERVATION_DISABLED').is_file(),'missing_stop')
    def arm_cleanup(self,manifest,callback,clock):
        callback(manifest)
        return {'armed':True,'actual_access_verified':True,'actual_current_binding_verified':True,'access_sha256':provision.core.digest(manifest),'plan_id':manifest['plan_id'],
                'expires_at':manifest['expires_at'],'role':'argus','cleanup_due_at':manifest['expires_at']-30}
    def write_credential(self,path,value,public=False):
        self.writes+=1
        if self.writes==self.fail_write:raise OSError('synthetic private failure must not escape')
        with Path(path).open('xb') as stream:stream.write(value)


class ProvisionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name)/'root';self.sender=Path(self.tmp.name)/'sender'
        for p in (self.base/'control',self.base/'startup-state',self.sender/'ssh'):p.mkdir(parents=True)
        (self.base/'control/OBSERVATION_DISABLED').write_text('disabled')
        (self.sender/'OBSERVATION_DISABLED').write_text('disabled')
        original={'mode':'disabled','approval':False,'plan_id':None}
        self.original=json.dumps(original).encode();(self.base/'startup-config.json').write_bytes(self.original)
        c=config();c.update(mode='disabled',policy_status='PROPOSED',approval=False)
        c['normal_policy']['candidate_commit']=provision.CANDIDATE
        self.r={**provision.DEFAULT_REQUEST,'mode':'provision','policy_status':'APPROVED','approval':True,
            'plan_id':c['plan_id'],'issued_at':c['issued_at'],'expires_at':c['expires_at'],
            'machine_sha256':c['machine_sha256'],'boot_id':BOOT_ID,'source_sha256':c['source_sha256'],
            'cleanup_source_sha256':opaque('cleanup'),'helper_source_sha256':opaque('helper'),
            'watchdog_source_sha256':opaque('watchdog'),
            'startup_config':c,'expected_before':{'startup_config_sha256':provision.sha(self.original),
                'sender_policy_sha256':opaque('sender'),'known_hosts_sha256':opaque('hostkeys')}}
        self.files=[str(self.sender/'ssh/report_ed25519'),str(self.sender/'ssh/report_ed25519.pub'),str(self.sender/'report-hmac.key')]
        self.host=Host(self.base,self.sender);self.crypto=Crypto();self.bundles=[]
        patches=[patch.object(provision,'BASE',self.base),patch.object(provision,'SENDER',self.sender),
                 patch.object(provision.cleanup,'BASE',self.base),patch.object(provision.cleanup,'protected',lambda *a,**k:None),
                 patch.dict(provision.cleanup.ROLES,{'argus':{**provision.cleanup.ROLES['argus'],'files':tuple(self.files),
                    'binding':str(self.base/'startup-config.json'),'marker':str(self.base/'control/OBSERVATION_DISABLED')}})]
        for p in patches:p.start();self.addCleanup(p.stop)
    def handoff(self,b):
        self.bundles.append(b)
        return {'prepared':True,'plan_id':b['plan_id'],'normal_policy_sha256':provision.core.digest(b['normal_policy']),
                'hmac_sha256':provision.sha((b['hmac_key_hex']+'\n').encode()),
                'public_key_sha256':provision.sha((b['public_key']+'\n').encode())}
    def run_prepare(self,**kw):
        return provision.prepare(self.r,handoff=kw.pop('handoff',self.handoff),arm_cleanup=kw.pop('arm_cleanup',lambda manifest:None),host=self.host,crypto=self.crypto,
                                 clock=kw.pop('clock',lambda:BOOT+50),**kw)
    def test_disabled_prevents_crypto_files_handoff_clock(self):
        result=provision.prepare(provision.DEFAULT_REQUEST,handoff=Mock(side_effect=AssertionError),
             host=Mock(side_effect=AssertionError),crypto=Mock(side_effect=AssertionError),clock=Mock(side_effect=AssertionError))
        self.assertEqual(result,{'disabled':True,'credentials_created':False})
    def test_success_exact_access_precedes_files_and_retains_disabled_configuration(self):
        original_write=self.host.write_credential
        def witnessed(*a,**kw):
            self.assertTrue((self.base/'access'/self.r['plan_id']/'ACCESS.json').is_file())
            return original_write(*a,**kw)
        self.host.write_credential=witnessed
        result=self.run_prepare();self.assertEqual(result['outcome'],'PREPARED_DISABLED')
        self.assertTrue(result['handoff_confirmed']);self.assertFalse(result['observation_enabled'])
        config=json.loads((self.base/'startup-config.json').read_text())
        self.assertEqual((config['mode'],config['policy_status'],config['approval']),('disabled','PROPOSED',False))
        self.assertEqual((self.base/'control/OBSERVATION_DISABLED').read_text(),'disabled')
        self.assertEqual((self.sender/'OBSERVATION_DISABLED').read_text(),'disabled')
        manifest=json.loads((self.base/'access'/self.r['plan_id']/'ACCESS.json').read_text())
        provision.cleanup.validate(manifest,'argus',self.r['plan_id'])
        self.assertEqual({i['path']:i['sha256'] for i in manifest['new_files']},{f:provision.sha(Path(f).read_bytes()) for f in self.files})
        self.assertEqual(self.crypto.calls,1);self.assertEqual(len(self.bundles),1)
        self.assertIn('source_sha256',self.bundles[0])
        public=json.dumps(result)
        self.assertNotIn('SYNTHETIC-NOT-A-KEY',public);self.assertNotIn('f'*64,public)
        for path in (self.base/'access'/self.r['plan_id']).iterdir():
            self.assertNotIn('SYNTHETIC-NOT-A-KEY',path.read_text())
    def test_partial_write_is_durable_unknown_without_retry(self):
        self.host.fail_write=2;result=self.run_prepare()
        self.assertEqual(result['outcome'],'UNKNOWN');self.assertTrue(result['cleanup_required'])
        self.assertIsNone(result['credentials_created']);self.assertEqual(result['credential_write_state'],'partial_or_unknown')
        self.assertEqual(result['credential_files_written'],1);self.assertEqual(len(self.bundles),0)
        self.assertTrue(Path(self.files[0]).exists());self.assertFalse(Path(self.files[1]).exists())
        self.assertTrue((self.base/'access'/self.r['plan_id']/'ACCESS.json').exists())
        with self.assertRaises(ValueError):self.run_prepare()
        self.assertEqual(self.crypto.calls,1)
    def test_unknown_peer_receipt_or_exception_never_retries_handoff(self):
        def failed(_):raise RuntimeError('PRIVATE-SECRET-DO-NOT-EXPORT')
        result=self.run_prepare(handoff=failed)
        self.assertEqual(result['outcome'],'UNKNOWN');self.assertTrue(result['credentials_created'])
        self.assertTrue((self.base/'access'/self.r['plan_id']/'HANDOFF-CLAIM.json').exists())
        self.assertNotIn('PRIVATE',json.dumps(result))
        with self.assertRaises(ValueError):self.run_prepare()
        self.assertEqual(self.crypto.calls,1)
    def test_own_cleanup_must_verify_before_any_credential_write(self):
        def failed(_):raise ValueError('watchdog_not_armed')
        result=self.run_prepare(arm_cleanup=failed)
        self.assertEqual(result['outcome'],'UNKNOWN');self.assertTrue(result['cleanup_required'])
        self.assertFalse(result['credentials_created']);self.assertEqual(self.host.writes,0)
        self.assertEqual(self.bundles,[])
    def test_lease_expiry_after_crypto_never_writes_canonical_credentials(self):
        times=iter([BOOT+50,self.r['expires_at']])
        result=self.run_prepare(clock=lambda:next(times))
        self.assertEqual(result['outcome'],'UNKNOWN');self.assertEqual(self.host.writes,0)
        self.assertTrue(result['cleanup_required'])
    def test_revoker_lock_is_available_during_both_external_callbacks(self):
        import fcntl,os
        def check_lock(value):
            fd=os.open(self.base/'control/ACCESS.lock',os.O_RDWR)
            try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
            finally:os.close(fd)
            return self.handoff(value) if 'public_key' in value else None
        result=self.run_prepare(handoff=check_lock,arm_cleanup=check_lock)
        self.assertEqual(result['outcome'],'PREPARED_DISABLED')
    def test_actual_bounded_handoff_times_out_and_cannot_reuse_claim(self):
        import time
        with patch.object(provision,'CALLBACK_SECONDS',.02):
            result=self.run_prepare(handoff=lambda value:time.sleep(1))
        self.assertEqual(result['outcome'],'UNKNOWN');self.assertTrue(result['credentials_created'])
        self.assertFalse(result['handoff_confirmed'])
        with self.assertRaises(ValueError):self.run_prepare()
    def test_late_success_receipt_or_cleanup_claim_cannot_be_prepared(self):
        def callback(value):
            (self.base/'access'/self.r['plan_id']/'CLEANUP-CLAIM.json').write_text('{}')
            return self.handoff(value)
        result=self.run_prepare(handoff=callback)
        self.assertEqual(result['outcome'],'UNKNOWN');self.assertFalse(result['handoff_confirmed'])
    def test_full_prepared_policy_passes_actual_candidate_supervisor_schema(self):
        from recovery import argus_startup_supervisor as supervisor
        active={**self.r['startup_config'],'mode':'observe','policy_status':'APPROVED','approval':True}
        with patch.object(supervisor.recording,'verify_sources'):
            supervisor.validate(active,BOOT+50)
        self.assertEqual(provision.validate(self.r,BOOT+50),active['normal_policy'])
    def test_actual_concurrent_scoped_revoker_can_finish_during_handoff(self):
        import threading
        outcomes=[]
        def callback(bundle):
            def revoke():outcomes.append(provision.cleanup.cleanup('argus',self.r['plan_id'],clock=lambda:BOOT+60))
            with patch.object(provision.cleanup,'protected_credential_parent',lambda fd:None):
                thread=threading.Thread(target=revoke);thread.start();thread.join(2)
                self.assertFalse(thread.is_alive())
            return self.handoff(bundle)
        result=self.run_prepare(handoff=callback)
        self.assertEqual(result['outcome'],'UNKNOWN');self.assertFalse(result['handoff_confirmed'])
        self.assertTrue(outcomes[0]['credentials_revoked']);self.assertTrue(outcomes[0]['disabled'])
        self.assertFalse(any(Path(f).exists() for f in self.files))
    def test_disabled_scope_drift_during_arm_never_creates_credentials(self):
        def changed(_):
            c=json.loads((self.base/'startup-config.json').read_text());c['mode']='observe'
            (self.base/'startup-config.json').write_text(json.dumps(c))
        result=self.run_prepare(arm_cleanup=changed)
        self.assertEqual(result['outcome'],'UNKNOWN');self.assertEqual(self.host.writes,0)
    def test_real_observer_receipt_field_names_are_used_by_prepare(self):
        from recovery.tests.test_argus_window_artifacts import ArtifactTests
        actual=ArtifactTests().observed()
        self.assertTrue(actual['actual_current_binding_verified'])
        original=self.host.arm_cleanup
        def with_actual_contract(manifest,callback,clock):
            result=original(manifest,callback,clock)
            result.pop('actual_current_binding_verified')
            # Use the actual observer's proof field, not an assumed spelling.
            result.update({key:value for key,value in actual.items() if key.startswith('actual_')})
            return result
        self.host.arm_cleanup=with_actual_contract
        self.assertEqual(self.run_prepare()['outcome'],'PREPARED_DISABLED')
    def test_wrong_peer_binding_stays_unknown(self):
        result=self.run_prepare(handoff=lambda b:{**self.handoff(b),'plan_id':BOOT_ID})
        self.assertEqual(result['outcome'],'UNKNOWN');self.assertFalse(result['handoff_confirmed'])
    def test_missing_crypto_or_private_handoff_precedes_claim(self):
        self.crypto.available=False
        with self.assertRaises(ImportError):self.run_prepare()
        self.assertFalse((self.base/'access').exists())
        with self.assertRaisesRegex(ValueError,'handoff_required'):self.run_prepare(handoff=None)
        self.assertEqual(self.crypto.calls,0)
    def test_existing_credential_and_source_or_boot_drift_precede_claim(self):
        Path(self.files[0]).write_text('EXISTING')
        with self.assertRaisesRegex(ValueError,'existing_credential'):self.run_prepare()
        self.assertEqual(Path(self.files[0]).read_text(),'EXISTING');self.assertEqual(self.crypto.calls,0)
    def test_wrong_lease_candidate_or_enabled_template_rejected_before_host(self):
        for change in (lambda r:r.update(expires_at=r['expires_at']+1),lambda r:r.update(candidate_commit='a'*40),
                       lambda r:r['startup_config'].update(mode='observe'),lambda r:r.update(boot_id='wrong')):
            saved=copy.deepcopy(self.r);change(self.r)
            with self.assertRaises(ValueError):self.run_prepare()
            self.r=saved
        self.assertEqual(self.host.checks,0)
    def test_concurrent_binding_change_retains_unknown_without_credentials(self):
        actual=self.host.bind_disabled
        def changed(config,original,folder):
            (self.base/'startup-config.json').write_text('NEWER-OWNER-WORK')
            return actual(config,original,folder)
        self.host.bind_disabled=changed
        result=self.run_prepare()
        self.assertEqual(result['outcome'],'UNKNOWN');self.assertFalse(result['credentials_created'])
        self.assertEqual((self.base/'startup-config.json').read_text(),'NEWER-OWNER-WORK')
        self.assertEqual(self.crypto.calls,0)
    def test_elapsed_lease_blocks_handoff_after_created_files_without_renewal(self):
        times=iter([BOOT+50,BOOT+50,BOOT+50,BOOT+50,BOOT+50,BOOT+50,self.r['expires_at']])
        result=self.run_prepare(clock=lambda:next(times))
        self.assertEqual(result['outcome'],'UNKNOWN');self.assertTrue(result['credentials_created'])
        self.assertEqual(self.bundles,[])
        self.assertEqual(result['expires_at'],self.r['expires_at'])


if __name__=='__main__':unittest.main()
