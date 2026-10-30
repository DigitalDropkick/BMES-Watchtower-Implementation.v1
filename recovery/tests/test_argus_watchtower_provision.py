"""Actual prepare/files/SQLite with synthetic credentials and mocked systemd."""
import base64
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import sqlite3
import stat
import time
import tempfile
import types
import unittest
import uuid
from unittest import mock

from recovery import argus_watchtower_provision as provision
from recovery.tests.test_boot_inventory import BOOT, opaque
from recovery.tests.test_boot_inventory_capture import policy as core_policy


class WatchtowerProvisionTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.base=Path(self.temp.name)
        paths={'ROOT':self.base/'runtime','BASE':self.base/'state','POLICY':self.base/'etc/policy.json',
               'SECRET':self.base/'etc/secrets/argus-ser5','AUTHORIZED':self.base/'astro/.ssh/authorized_keys',
               'DATABASE':self.base/'watchtower.sqlite3','UNIT_ROOT':self.base/'units',
               'MACHINE_ID':self.base/'machine-id','WRAPPER_ROOT':self.base/'libexec'}
        for name,path in paths.items():
            patcher=mock.patch.object(provision,name,path);patcher.start();self.addCleanup(patcher.stop)
            path.parent.mkdir(parents=True,exist_ok=True)
        for path in (provision.ROOT,provision.BASE/'access',provision.BASE/'control',provision.UNIT_ROOT,provision.WRAPPER_ROOT):path.mkdir(parents=True,exist_ok=True)
        for name,path in {'MIRROR':self.base/'mirror','NORMAL_ROOT':provision.ROOT,'BASE':provision.BASE,
                'MARKER':provision.BASE/'control/OBSERVATION_DISABLED','DATABASE':provision.DATABASE}.items():
            patcher=mock.patch.object(provision.admin,name,path);patcher.start();self.addCleanup(patcher.stop)
        provision.admin.MIRROR.mkdir();provision.admin.MARKER.touch()
        for name in ('DISABLED','OBSERVATION_DISABLED','PAUSE_REPAIRS'):(provision.ROOT/name).touch()
        (provision.ROOT/'transport-relay.json').write_text(json.dumps({**provision.transport.DEFAULT_POLICY,
            'role':'relay','expected_hostname':'vps-vii-watchtower'}))
        provision.MACHINE_ID.write_bytes(b'synthetic-machine-id\n')
        provision.AUTHORIZED.write_bytes(b'preserved prior operator grant\n')
        for name,value in [('bmes-argus-recording-report-v1',provision.artifacts.WRAPPER),('bmes-argus-relay-root',provision.artifacts.RELAY)]:
            (provision.WRAPPER_ROOT/name).write_text(value)
        manifest={}
        self.source_manifest={}
        for name in (*provision.recording.SOURCE_MODULES,*provision.recording.OPTIONAL_SHARED_MODULES,'argus_access_cleanup'):
            path=provision.ROOT/'recovery'/(name+'.py');path.parent.mkdir(parents=True,exist_ok=True);path.write_text('synthetic source '+name)
            mirror=provision.admin.MIRROR/'recovery'/(name+'.py');mirror.parent.mkdir(parents=True,exist_ok=True);mirror.write_bytes(path.read_bytes())
            self.source_manifest['recovery/'+name+'.py']=provision.sha(path.read_bytes())
            if name!='argus_access_cleanup':manifest[name]=provision.sha(path.read_bytes())
        for i in range(319-len(self.source_manifest)):
            name='bridge/fixture-'+str(i)+'.txt';raw=b'synthetic byte-identical source\n'
            for root in (provision.ROOT,provision.admin.MIRROR):
                file=root/name;file.parent.mkdir(exist_ok=True);file.write_bytes(raw)
            self.source_manifest[name]=provision.sha(raw)
        (provision.ROOT/'INSTALLATION.json').write_text(json.dumps({'candidate_commit':provision.artifacts.CANDIDATE,
            'archive_sha256':provision.admin.ARCHIVE,'role':'watchtower','source_sha256':{**self.source_manifest,
                **{n:provision.sha(b'')for n in ('DISABLED','OBSERVATION_DISABLED','PAUSE_REPAIRS')}}}))
        self.binding={'tools_commit':'c'*40,'tools_manifest_sha256':'d'*64,'installed_manifest_sha256':'e'*64}
        self.bootstrap_receipt={'checked':True,'role':'watchtower','candidate_commit':provision.artifacts.CANDIDATE,
            'candidate_root':str(provision.admin.MIRROR),'base_runtime_preserved':True,**self.binding}
        for patcher in (mock.patch.object(provision.admin,'local_binding',return_value=self.binding),
                        mock.patch.object(provision.admin,'verify_mirror',return_value=self.source_manifest),
                        mock.patch.object(provision.admin,'run_service_proof',side_effect=self.service_proof)):
            patcher.start();self.addCleanup(patcher.stop)
        self.planid=str(uuid.uuid4());self.now=BOOT+20
        self.p={**provision.normal.DEFAULT_POLICY,**core_policy(),'candidate_commit':provision.artifacts.CANDIDATE,
            'runtime_source':str(provision.ROOT),'disable_file':str(provision.admin.MARKER),
            'observation_deployment_id':self.planid,'observation_issued_at':BOOT,'observation_expires_at':BOOT+900,
            'collector_sha256':provision.normal.core.digest(manifest)}
        self.original={'other':{'keep':True},provision.normal.SECTION:copy.deepcopy(provision.normal.DEFAULT_POLICY)}
        provision.POLICY.write_text(json.dumps(self.original))
        with sqlite3.connect(provision.DATABASE)as db:
            db.execute('CREATE TABLE operational_state(scope TEXT,state TEXT,changed_at TEXT)')
            db.execute('CREATE TABLE blue_field_reports(system_id TEXT)')
            db.execute('INSERT INTO operational_state VALUES (?,?,?)',('blue_moon:argus-ser5','DEPLOYED',self.p['operational_state_changed_at']))
            provision.normal.initialize(db)
        public=base64.b64encode(b'\x00\x00\x00\x0bssh-ed25519\x00\x00\x00\x20'+b'X'*32).decode()
        self.bundle={'schema_version':1,'system':'argus-ser5','plan_id':self.planid,'candidate_commit':provision.artifacts.CANDIDATE,
            'issued_at':BOOT,'expires_at':BOOT+900,'collector_sha256':self.p['collector_sha256'],'normal_policy':self.p,
            'source_sha256':manifest,'public_key':'ssh-ed25519 '+public+' bmes-argus-observation:'+self.planid,'hmac_key_hex':'ab'*32}
        self.plan={**provision.DEFAULT_PLAN,'mode':'prepare','policy_status':'APPROVED','approval':True,'plan_id':self.planid,
            'machine_sha256':provision.sha(provision.MACHINE_ID.read_bytes()),'expected_before':{
                'policy_sha256':provision.sha(provision.POLICY.read_bytes()),'authorized_keys_sha256':provision.sha(provision.AUTHORIZED.read_bytes()),
                'normal_runtime_manifest_sha256':provision.sha((provision.ROOT/'INSTALLATION.json').read_bytes())}}
        for patcher in (mock.patch.object(provision.os,'geteuid',return_value=0),mock.patch.object(provision.os,'fchown'),
                        mock.patch.object(provision.socket,'gethostname',return_value='vps-vii-watchtower'),
                        mock.patch.object(provision.pwd,'getpwnam',return_value=types.SimpleNamespace(pw_uid=999,pw_gid=988,pw_dir='/opt/ddk-watchtower')),
                        mock.patch.object(provision.cleanup,'protected')):
            patcher.start();self.addCleanup(patcher.stop)
        self.host=provision.Local();self.events=[]
        self.host.command=lambda args:types.SimpleNamespace(stdout='not-found\n',returncode=0)
        self.host.arm=self.arm

    def arm(self,bundle,access):
        self.events.append('arm')
        folder=provision.BASE/'access'/self.planid
        self.assertTrue((folder/'ACCESS.json').exists());self.assertFalse(provision.SECRET.exists())
        self.assertNotIn(self.bundle['public_key'].encode(),provision.AUTHORIZED.read_bytes())
        self.assertEqual(json.loads(provision.POLICY.read_bytes())[provision.normal.SECTION]['mode'],'disabled')
        return {'armed':True,'role':'watchtower','plan_id':self.planid,'candidate_commit':provision.artifacts.CANDIDATE,
            'access_sha256':provision.normal.core.digest(access),'issued_at':BOOT,'expires_at':BOOT+900,
            'cleanup_due_at':BOOT+870,'observed_at':self.now,
            'actual_access_verified':True,'actual_current_binding_verified':True}

    def service_proof(self,request):
        with (mock.patch.object(provision.admin.os,'geteuid',return_value=999),
              mock.patch.object(provision.admin.pwd,'getpwuid',return_value=types.SimpleNamespace(pw_name='ddk-watchtower',pw_dir='/opt/ddk-watchtower'))):
            return provision.admin.service_proof(request)

    def run_prepare(self):return provision.prepare(self.bundle,self.plan,host=self.host,clock=lambda:self.now,bootstrap_receipt=self.bootstrap_receipt)

    def test_disabled_never_reads_bundle_state_or_credentials(self):
        with mock.patch.object(provision.os,'open',side_effect=AssertionError):
            self.assertEqual(provision.prepare(None,provision.DEFAULT_PLAN),{'disabled':True,'prepared':False})

    def test_literal_inactive_plan_matches_actual_entrypoint_schema(self):
        path=Path(__file__).resolve().parents[1]/'config/argus-watchtower-provision-disabled.json'
        self.assertEqual(json.loads(path.read_text()),provision.DEFAULT_PLAN)

    def test_actual_prepare_orders_access_policy_arm_credentials_and_keeps_normal_disabled(self):
        result=self.run_prepare();self.assertTrue(result['prepared'],result)
        self.assertEqual(self.events,['arm']);self.assertFalse(result['observation_enabled']);self.assertFalse(result['relay_enabled'])
        self.assertEqual(provision.SECRET.read_bytes(),(self.bundle['hmac_key_hex']+'\n').encode())
        grant=provision.AUTHORIZED.read_bytes();self.assertTrue(grant.startswith(b'preserved prior operator grant\n'))
        self.assertIn(b'restrict,from="100.69.40.117",command="/usr/local/libexec/bmes-argus-recording-report-v1"',grant)
        current=json.loads(provision.POLICY.read_bytes());self.assertEqual(current['other'],self.original['other'])
        self.assertEqual(current[provision.normal.SECTION],{**self.p,'mode':'disabled'})
        access=provision.cleanup.read_json(provision.BASE/'access'/self.planid/'ACCESS.json')
        self.assertEqual(result['access_sha256'],provision.normal.core.digest(access))
        self.assertNotEqual(result['access_sha256'],provision.sha((provision.BASE/'access'/self.planid/'ACCESS.json').read_bytes()))
        self.assertEqual(result['hmac_sha256'],provision.sha((self.bundle['hmac_key_hex']+'\n').encode()))
        self.assertEqual(result['public_key_sha256'],provision.sha((self.bundle['public_key']+'\n').encode()))
        self.assertTrue(all((provision.ROOT/n).exists()for n in ('DISABLED','OBSERVATION_DISABLED','PAUSE_REPAIRS')))

    def test_actual_arm_writes_exact_files_and_enables_persistent_timer_before_credentials(self):
        calls=[]
        self.host.arm=types.MethodType(provision.Local.arm,self.host)
        self.host.command=lambda argv:(calls.append(argv) or types.SimpleNamespace(stdout='not-found\n'))
        def observe(role,plan,issued,expires,digest):
            unit=provision.unit_name(plan)
            files={suffix:(provision.UNIT_ROOT/(unit+suffix)).read_text()for suffix in ('.timer','.service')}
            def props(suffix):return {'Id':unit+suffix,'LoadState':'loaded',
                'FragmentPath':'/etc/systemd/system/'+unit+suffix,'DropInPaths':'','NeedDaemonReload':'no','Transient':'no'}
            timer={**props('.timer'),'ActiveState':'active','SubState':'waiting','Result':'success','Unit':unit+'.service',
                'Triggers':unit+'.service','UnitFileState':'enabled','Persistent':'yes','AccuracyUSec':'1s',
                'RandomizedDelayUSec':'0','LastTriggerUSecMonotonic':'0',
                'TimersCalendar':'{ OnCalendar=fixed ; next_elapse=@'+str(expires-30)+' }'}
            service={**props('.service'),'ActiveState':'inactive','SubState':'dead','Result':'success',
                'User':'root','MainPID':'0','InvocationID':'','ExecMainStartTimestampMonotonic':'0'}
            self.assertFalse(provision.SECRET.exists())
            return {**provision.artifacts.verify_watchdog(role,plan,issued,expires,digest,files,timer,service,self.now,watchtower_binding=self.binding),
                    'actual_access_verified':True,'actual_current_binding_verified':True}
        with mock.patch.object(provision.artifacts,'observe_watchdog',side_effect=observe):result=self.run_prepare()
        self.assertTrue(result['prepared'],result)
        self.assertIn(['/usr/bin/systemctl','enable','--now',provision.unit_name(self.planid)+'.timer'],calls)

    def test_failed_or_ambiguous_arm_never_creates_canonical_credentials(self):
        self.host.arm=lambda *_:(_ for _ in ()).throw(TimeoutError('private detail'))
        result=self.run_prepare();self.assertFalse(result['prepared']);self.assertEqual(result['outcome'],'unknown')
        self.assertFalse(provision.SECRET.exists());self.assertEqual(provision.AUTHORIZED.read_bytes(),b'preserved prior operator grant\n')
        self.assertTrue((provision.BASE/'access'/self.planid/'PROVISION-UNKNOWN.json').exists())
        self.assertNotIn('private detail',json.dumps(result))

    def test_wrong_arm_binding_or_stale_receipt_does_not_provision(self):
        original=self.arm
        self.host.arm=lambda b,a:{**original(b,a),'access_sha256':'f'*64}
        result=self.run_prepare();self.assertFalse(result['prepared']);self.assertFalse(provision.SECRET.exists())

    def test_partial_secret_then_grant_failure_is_retained_unknown_no_retry(self):
        self.host.grant=lambda *_:(_ for _ in ()).throw(OSError('grant-failed'))
        result=self.run_prepare();self.assertEqual(result['outcome'],'unknown');self.assertTrue(provision.SECRET.exists())
        previous=provision.SECRET.read_bytes()
        with self.assertRaises(ValueError):self.run_prepare()
        self.assertEqual(provision.SECRET.read_bytes(),previous)

    def test_existing_secret_and_public_key_are_preserved_before_claim(self):
        provision.SECRET.write_text('old-owner-credential')
        with self.assertRaisesRegex(ValueError,'secret_exists'):self.run_prepare()
        self.assertFalse((provision.BASE/'access'/self.planid).exists())
        self.assertEqual(provision.SECRET.read_text(),'old-owner-credential')

    def test_installed_source_and_operational_drift_block_before_claim(self):
        name=next(iter(self.bundle['source_sha256']));path=provision.ROOT/'recovery'/(name+'.py');original=path.read_bytes();path.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError,'source_changed'):self.run_prepare()
        path.write_bytes(original)
        with sqlite3.connect(provision.DATABASE)as db:db.execute("UPDATE operational_state SET state='TRANSIT'")
        with self.assertRaisesRegex(ValueError,'operational_drift'):self.run_prepare()
        self.assertFalse((provision.BASE/'access'/self.planid).exists())

    def test_loaded_or_existing_cleanup_unit_collision_blocks(self):
        self.host.command=lambda _:types.SimpleNamespace(stdout='loaded\n')
        with self.assertRaisesRegex(ValueError,'unit_already_loaded'):self.run_prepare()
        self.assertFalse(provision.SECRET.exists())

    def test_changed_relay_configuration_blocks_before_claim_or_credentials(self):
        path=provision.ROOT/'transport-relay.json';before=json.loads(path.read_text())
        for altered in ({**before,'mode':'observe'},{**before,'expected_hostname':'other'},
                        {**before,'policy_status':'APPROVED'},{**before,'extra_route':'unreviewed'}):
            path.write_text(json.dumps(altered))
            with self.assertRaisesRegex(ValueError,'relay_not_disabled'):self.run_prepare()
            self.assertFalse((provision.BASE/'access'/self.planid).exists())
        self.assertFalse(provision.SECRET.exists())

    def test_owner_replaced_authorized_keys_parent_cannot_redirect_root_write(self):
        original=provision.os.replace;unrelated=self.base/'keep';unrelated.write_bytes(b'never-change')
        def replace(source,target,**kwargs):
            if target=='authorized_keys':
                provision.AUTHORIZED.parent.rename(provision.AUTHORIZED.parent.with_name('retained-old-ssh'))
                provision.AUTHORIZED.parent.mkdir();provision.AUTHORIZED.symlink_to(unrelated)
            return original(source,target,**kwargs)
        with mock.patch.object(provision.os,'replace',side_effect=replace):result=self.run_prepare()
        self.assertEqual(result['outcome'],'unknown');self.assertEqual(unrelated.read_bytes(),b'never-change')
        self.assertTrue(provision.AUTHORIZED.is_symlink())

    def test_active_prepare_requires_matching_explicit_loader_receipt(self):
        for receipt in (None,{**self.bootstrap_receipt,'role':'argus'},
                         {**self.bootstrap_receipt,'candidate_root':str(provision.ROOT)},
                         {**self.bootstrap_receipt,'installed_manifest_sha256':'f'*64}):
            with self.assertRaisesRegex(ValueError,'verified_loader_required'):
                provision.prepare(self.bundle,self.plan,host=self.host,clock=lambda:self.now,bootstrap_receipt=receipt)
            self.assertFalse((provision.BASE/'access'/self.planid).exists())

    def test_service_account_cannot_treat_inaccessible_root_control_as_absent(self):
        with mock.patch.object(provision.admin.os,'access',return_value=False):
            with self.assertRaisesRegex(ValueError,'root_control_unavailable'):self.run_prepare()
        self.assertFalse((provision.BASE/'access'/self.planid).exists())

    def test_deadline_and_provider_unrelated_extra_fields_reject(self):
        self.bundle['expires_at']+=1
        with self.assertRaisesRegex(ValueError,'window'):self.run_prepare()
        self.bundle['expires_at']-=1;self.bundle['api_key']='must-not-be-accepted'
        with self.assertRaisesRegex(ValueError,'scope'):self.run_prepare()

    def test_wider_startup_gate_or_reduced_inventory_is_not_silently_authorized(self):
        for key,value in [('min_devices',3),('startup_capture_window_seconds',300),('minimum_free_percent',0)]:
            original=self.p[key];self.p[key]=value
            with self.assertRaisesRegex(ValueError,'normal_binding_mismatch'):self.run_prepare()
            self.p[key]=original
        self.assertFalse((provision.BASE/'access'/self.planid).exists())

    def test_unknown_claim_is_exclusive_even_if_no_credentials_were_written(self):
        folder=provision.BASE/'access'/self.planid;folder.mkdir();(folder/'PROVISION-CLAIM.json').write_text('{}')
        with self.assertRaises(FileExistsError):self.run_prepare()
        self.assertFalse(provision.SECRET.exists());self.assertEqual(self.events,[])

    def test_atomic_replacement_syncs_owner_file_and_directory_in_order(self):
        events=[];original_sync=os.fsync;original_replace=os.replace
        def fsync(fd):
            events.append('directory_sync' if stat.S_ISDIR(os.fstat(fd).st_mode) else 'file_sync')
            return original_sync(fd)
        def replace(*args):events.append('replace');return original_replace(*args)
        with (mock.patch.object(provision.os,'fchown',side_effect=lambda *_:events.append('owner')),
             mock.patch.object(provision.os,'fsync',side_effect=fsync),
             mock.patch.object(provision.os,'replace',side_effect=replace)):
            provision.atomic(provision.POLICY,b'new state\n',provision.sha(provision.POLICY.read_bytes()))
        self.assertEqual(events,['owner','file_sync','replace','directory_sync'])
        self.assertEqual(provision.POLICY.read_bytes(),b'new state\n')

    def test_secret_owner_file_and_filename_are_durable_before_return(self):
        events=[];original_sync=os.fsync
        def fsync(fd):
            events.append('directory_sync' if stat.S_ISDIR(os.fstat(fd).st_mode) else 'file_sync')
            return original_sync(fd)
        with (mock.patch.object(provision.os,'fchown',side_effect=lambda *_:events.append('owner')),
             mock.patch.object(provision.os,'fsync',side_effect=fsync)):
            self.host.secret(b'synthetic-only\n')
        self.assertEqual(events,['owner','file_sync','directory_sync'])

    def test_executable_alarm_interrupts_blocked_arm_and_retains_unknown(self):
        plan_path=self.base/'approved-plan.json';plan_path.write_text(json.dumps(self.plan))
        self.host.arm=lambda *_:time.sleep(5)
        actual_prepare=provision.prepare;actual_timer=provision.signal.setitimer;timers=[]
        def set_timer(kind,seconds):
            timers.append(seconds)
            return actual_timer(kind,min(seconds,.05))
        captured=io.StringIO()
        with tempfile.TemporaryFile() as private_input:
            private_input.write(json.dumps(self.bundle).encode());private_input.flush();private_input.seek(0)
            with (mock.patch.object(provision.sys,'argv',['prepare','--plan',str(plan_path),'--execute-approved-prepare']),
              mock.patch.object(provision.sys,'stdin',types.SimpleNamespace(buffer=private_input)),
              mock.patch.object(provision.sys,'stdout',captured),
              mock.patch.object(provision,'prepare',side_effect=lambda b,p:actual_prepare(b,p,host=self.host,clock=lambda:self.now,bootstrap_receipt=self.bootstrap_receipt)),
              mock.patch.object(provision.signal,'setitimer',side_effect=set_timer)):
                status=provision.main()
        self.assertEqual(status,2);self.assertEqual(timers,[60,0])
        result=json.loads(captured.getvalue());self.assertEqual(result['outcome'],'unknown')
        self.assertNotIn(self.bundle['hmac_key_hex'],captured.getvalue())
        self.assertFalse(provision.SECRET.exists())
        self.assertTrue((provision.BASE/'access'/self.planid/'PROVISION-UNKNOWN.json').exists())


if __name__=='__main__':unittest.main()
