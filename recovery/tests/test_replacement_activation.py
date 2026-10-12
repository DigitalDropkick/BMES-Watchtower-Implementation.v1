"""Synthetic driver tests: production networking and all effects mocked.

The real plan builder, policy validator and WRITE_CONFIGS entrypoint are used.
These tests neither authorize a pilot nor demonstrate real recording recovery.
"""
import contextlib
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import shlex
import subprocess
import tempfile
import unittest
from unittest.mock import patch,Mock
import uuid
from recovery.deploy.activation import context as ctx
from recovery.deploy.activation.configuration import configs
from recovery.deploy.activation.validation import validate_configs
from recovery.deploy.activation import driver,preflight,steps
from recovery.deploy.activation.installation import wrapper


class ReplacementActivationTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        ctx.initialize('a'*40,self.tmp.name)
        self.pilot=str(uuid.uuid4());self.cycle=str(uuid.uuid4())
        r=ctx.ROOTS['watchtower']
        self.normal=dict(mode='observe',policy_status='APPROVED',system_id='sentry-ser5',
            measurement_version=3,owner_maintenance=True,candidate_commit=ctx.COMMIT,
            maintenance_window=r+'/maintenance/MAINTENANCE.json',disable_file=r+'/maintenance/OBSERVATION_DISABLED',
            report_fresh_seconds=180,media_age_seconds=1200,camera_ids=[1,2,3,4],
            deployment_id=self.pilot,cycle_id=self.cycle,inventory_version='synthetic-constant4',
            disk_identity_digest='d'*64,owner_authorization_sha256='e'*64)
        self.old={'unrelated':{'confirmations':2},'normal_recording':{
            'mode':'disabled','runtime_source':r,'deployment_id':'closed-observation',
            'observation_window':'/old/closed/WINDOW.json','owner_only_window':{'expired':True}}}
        self.session={'session_key':'agent:bmes-diagnostic:subagent:bmes-recovery-diagnostics','session_id':str(uuid.uuid4()),'binding_sha256':'b'*64}
        self.values=configs(self.pilot,2700.0,self.session,str(uuid.uuid4()),'2026-10-07T00:26:18Z')

    def test_complete_actual_config_plan_accepts_installed_schema_and_replaces_lifecycle(self):
        result=validate_configs(self.values,self.normal,self.old,ctx.COMMIT)
        self.assertEqual(result['unrelated'],self.old['unrelated'])
        self.assertNotIn('observation_window',result['normal_recording'])
        self.assertNotIn('owner_only_window',result['normal_recording'])
        self.assertNotIn('runtime_source_commit',result['normal_recording'])

    def test_real_controller_policy_rejects_invalid_schema(self):
        for key,value in [('system','argus'),('job_seconds',0),('max_actions',2),('diagnostics_enabled',False),('pilot_approval',None)]:
            bad=copy.deepcopy(self.values);bad['controller'][key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):validate_configs(bad,self.normal,self.old,ctx.COMMIT)

    def test_cross_role_scope_expiry_allowance_and_route_drift_rejected(self):
        for section,key,value in [('worker','allowance_expires_at',2701.0),('worker','max_actions',2),
                ('diagnostic','one_shot',False),('diagnostic','session_key','agent:main:main'),
                ('diagnostic','controller_policy','wrong'),('routes','staff',{})]:
            bad=copy.deepcopy(self.values);bad[section][key]=value
            with self.subTest(section=section,key=key),self.assertRaises(ValueError):validate_configs(bad,self.normal,self.old,ctx.COMMIT)

    def execute_writer(self,installed=None,expected_hash=None):
        # Map only central policy access into a temporary filesystem. Runtime
        # policy paths remain literal and the actual pure checks are not mocked.
        root=Path(self.tmp.name)/ctx.COMMIT;root.mkdir(exist_ok=True)
        (root/'maintenance').mkdir(exist_ok=True);(root/'DISABLED').touch();(root/'maintenance/OBSERVATION_DISABLED').touch()
        (root/'maintenance/owner-policy.json').write_text('{}')
        central=Path(self.tmp.name)/'central.json';central.write_text(json.dumps(installed or self.old))
        original=central.read_bytes();realpath=Path
        def mapped(path):return central if str(path)=='/etc/ddk-watchtower/blue-field-policy.json' else realpath(path)
        env=dict(ROOT=str(root),ROLE='watchtower',COMMIT=ctx.COMMIT,USER='synthetic',VALUES=self.values,NORMAL=self.normal,
            CENTRAL_SHA256=expected_hash or hashlib.sha256(original).hexdigest())
        with patch('pathlib.Path',side_effect=mapped),patch('pwd.getpwnam',return_value=Mock(pw_gid=os.getgid())),\
             patch('os.chown'),patch('sqlite3.connect'),patch('recovery.owner_maintenance.authorization'),\
             patch('recovery.owner_maintenance.authority'),contextlib.redirect_stdout(io.StringIO()):
            try:exec(steps.WRITE_CONFIGS,env)
            except Exception:
                self.assertFalse((root/'pilot.json').exists())
                self.assertFalse((root/'maintenance/normal-evidence.json').exists())
                self.assertEqual(central.read_bytes(),original)
                raise
        return root,json.loads(central.read_bytes())

    def test_exact_mutating_entrypoint_validates_before_any_writes_and_keeps_stop_marker(self):
        root,result=self.execute_writer()
        self.assertEqual(json.loads((root/'pilot.json').read_bytes()),self.values['controller'])
        self.assertTrue((root/'DISABLED').exists())
        self.assertNotIn('observation_window',result['normal_recording'])

    def test_writer_schema_mismatch_has_zero_partial_configuration_writes(self):
        bad=copy.deepcopy(self.old);bad['normal_recording'].pop('runtime_source')
        bad['normal_recording']['runtime_source_commit']=ctx.COMMIT
        with self.assertRaises(ValueError):self.execute_writer(bad)

    def test_writer_concurrent_policy_change_has_zero_writes(self):
        with self.assertRaises(ValueError):self.execute_writer(expected_hash='0'*64)

    def test_preflight_failure_never_reaches_claim_or_cleanup(self):
        args=['driver','activate','--commit',ctx.COMMIT,'--artifacts',self.tmp.name,'--execute-live','--approval',str(Path(self.tmp.name)/'approval.json')]
        Path(args[-1]).write_text('{}')
        with patch('sys.argv',args),patch.object(preflight,'prepare',side_effect=ValueError('real schema rejected')),\
                patch.object(driver,'run') as run,patch.object(driver,'close_all') as close:
            with self.assertRaises(ValueError):driver.main()
            run.assert_not_called();close.assert_not_called()

    def test_new_explicit_approval_and_recent_readiness_required(self):
        result={'pilot_id':self.pilot}
        good=dict(pilot_id=self.pilot,live_scope_approved=True,restoration_ready=True,approved_at=100.0)
        with patch.object(preflight,'prepare',return_value=result),patch.object(driver.clock_check,'checked'),patch.object(driver.time,'time',return_value=110):
            self.assertIs(driver.before_clock(good),result)
            for key,value in [('pilot_id',str(uuid.uuid4())),('restoration_ready',False),('approved_at',-200.0),('live_scope_approved',False)]:
                with self.subTest(key=key),self.assertRaises(ValueError):driver.before_clock({**good,key:value})

    def test_rehearsal_cli_cannot_activate_or_accept_live_flags(self):
        with patch('sys.argv',['driver','rehearse','--commit',ctx.COMMIT,'--artifacts',self.tmp.name,'--execute-live']),\
                patch.object(preflight,'prepare') as prepare,patch.object(driver,'run') as run:
            with self.assertRaises(ValueError):driver.main()
            prepare.assert_not_called();run.assert_not_called()

    def test_live_driver_failure_cleans_all_roles_without_second_attempt(self):
        approval=Path(self.tmp.name)/'approval.json';approval.write_text('{}')
        with patch('sys.argv',['driver','activate','--commit',ctx.COMMIT,'--artifacts',self.tmp.name,'--execute-live','--approval',str(approval)]),\
                patch.object(driver,'before_clock',return_value={}),patch.object(driver,'run',side_effect=RuntimeError('unknown')) as run,\
                patch.object(driver,'close_all',return_value={'disabled':True}) as close,contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(RuntimeError):driver.main()
            run.assert_called_once();close.assert_called_once_with('RuntimeError')

    def test_fixed_wrapper_env_changes_directory_and_rejects_unrelated_command(self):
        for role in ctx.ROOTS:
            text=wrapper(role,ctx.ROOTS[role]);argv=shlex.split(text.split('exec ',1)[1])
            if argv[0]=='sudo':argv=argv[4:]
            env=argv[:argv.index('/usr/bin/python3')];env[2]='--chdir='+self.tmp.name
            result=subprocess.run([*env,'/usr/bin/pwd'],capture_output=True,text=True,check=True)
            self.assertEqual(result.stdout.strip(),self.tmp.name)
            result=subprocess.run(['/bin/sh','-c',text],env={'SSH_ORIGINAL_COMMAND':'not-authorized'},capture_output=True)
            self.assertEqual(result.returncode,126)

    def test_driver_never_invokes_camera4_mutation_or_old_consumed_helper(self):
        source=Path(driver.__file__).read_text()
        self.assertNotIn('change_camera4',source);self.assertNotIn('start_ui_preflight',source)
        self.assertNotIn('run_pilot_once',source)

    def test_rehearsal_exercises_actual_validator_using_transport_results(self):
        role=dict(candidate_unchanged=True,unconsumed=True,disabled=True,pilot_id=self.pilot,
                  cycle_id=self.cycle,setup_changed_at='2026-10-07T00:26:18Z',authorization_sha256='e'*64)
        calls=[]
        def transport(name,code):
            calls.append((name,code))
            if code==preflight.DIAGNOSTIC_CHECK:return dict(valid=True,**self.session)
            if code==preflight.ROLE_CHECK:return role.copy()
            if code==preflight.INVENTORY_CHECK:return dict(normal_policy=self.normal.copy(),session=self.session,
                      inventory_sha256='f'*64,disk_sha256='d'*64)
            # Deserialize the real prepared plan from the driver transport, then
            # run the same production schema validator, not a canned PASS.
            import ast
            tree=ast.parse(code);data={n.targets[0].id:ast.literal_eval(n.value) for n in tree.body[:2]}
            validate_configs(data['VALUES'],data['NORMAL'],self.old,ctx.COMMIT)
            return {'valid':True,'central_sha256':'c'*64}
        result=preflight.prepare(transport=transport)
        self.assertEqual(result['pilot_id'],self.pilot)
        self.assertEqual(len(calls),6)
        self.assertEqual(calls[0],('sentry',preflight.DIAGNOSTIC_CHECK))
        self.assertFalse(list(Path(self.tmp.name).iterdir()))

    def test_runtime_binding_rejection_is_first_preflight_before_any_role_or_claim(self):
        calls=[]
        def transport(role,code):
            calls.append((role,code));return {'valid':False}
        with self.assertRaisesRegex(ValueError,'runtime/provider/profile'):
            preflight.prepare(transport=transport)
        self.assertEqual(calls,[('sentry',preflight.DIAGNOSTIC_CHECK)])
        self.assertFalse(list(Path(self.tmp.name).iterdir()))

    def test_binding_drift_before_stop_never_reaches_clock_or_camera(self):
        with patch.object(driver,'remote',return_value={'valid':False}) as remote,\
                patch.object(driver.clock_check,'require_fresh') as clock:
            with self.assertRaisesRegex(ValueError,'binding drift'):driver.fault_once({}, {})
            remote.assert_called_once_with('sentry',preflight.ACTIVE_DIAGNOSTIC_CHECK)
            clock.assert_called_once()

    def test_full_driver_rehearsal_to_verified_outcome_with_mock_external_actions(self):
        from contextlib import ExitStack
        now=driver.time.time();window={'window_id':self.pilot,'start_epoch':now,'deadline_epoch':now+2700}
        prepared={'normal':self.normal,'session':self.session,'allowance':self.values['worker']['allowance_id'],
                  'setup_changed_at':'2026-10-07T00:26:18Z','central_sha256':'c'*64,'inventory_sha256':'f'*64,'disk_sha256':'d'*64}
        sequence=[]
        empty={'incidents':[],'jobs':[],'notifications':[]}
        def remote(role,code,timeout=45):
            sequence.append('remote:'+role)
            if '"epoch"' in code:return {'epoch':now}
            if code==steps.HANDSHAKES:return {'disabled':True}
            if steps.WRITE_CONFIGS in code:
                import ast
                tree=ast.parse(code);values=ast.literal_eval(tree.body[0].value);normal=ast.literal_eval(tree.body[1].value)
                validate_configs(values,normal,self.old,ctx.COMMIT)
            return {'ok':True}
        def collect(number):
            sequence.append('collect:'+str(number))
            state=empty if number<3 else {'incidents':[{'state':'resolved','outcome':'recovered'}],'jobs':[],'notifications':[]}
            return {'finished':now},{'report':{'assessment':{str(i):'recording' for i in range(1,5)}},'pilot':state}
        with ExitStack() as stack:
            for obj,name,value in [(driver,'remote',remote),(steps,'remote',remote),(driver.time,'time',lambda:now),
                    (driver.time,'sleep',lambda x:None),(driver,'wait_to',lambda *a:None),
                    (driver,'arm_and_provision',lambda *a:sequence.append('clock') or window),
                    (driver,'enable_observation',lambda:sequence.append('observe')),
                    (driver,'collection',collect),(driver,'baseline_and_arm',lambda:sequence.append('baseline') or {}),
                    (driver,'fault_once',lambda *a:sequence.append('fault') or {'started_at':now}),
                    (driver,'status',lambda *a:{'pilot':empty})]:stack.enter_context(patch.object(obj,name,value))
            stack.enter_context(patch.object(driver.clock_check,'checked',side_effect=lambda *a:sequence.append('fresh-clock') or {'synthetic':True}))
            stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
            driver.run({'approved_at':now},prepared)
        self.assertLess(sequence.index('collect:2'),sequence.index('baseline'))
        self.assertLess(sequence.index('baseline'),sequence.index('fault'))
        self.assertLess(sequence.index('baseline'),sequence.index('fresh-clock'))
        self.assertLess(sequence.index('fresh-clock'),sequence.index('fault'))
        self.assertEqual(sequence.count('fresh-clock'),1)
        self.assertEqual(sequence.count('fault'),1)
        self.assertTrue((Path(self.tmp.name)/'PILOT-FINISHED.json').exists())

    def test_baseline_unknown_prevents_fault(self):
        now=driver.time.time();window={'start_epoch':now,'deadline_epoch':now+2700}
        with patch.object(driver,'arm_and_provision',return_value=window),patch.object(driver,'remote',return_value={'disabled':True}),\
                patch.object(driver,'configure'),patch.object(driver,'enable_observation'),\
                patch.object(driver,'collection',return_value=({'finished':now},{'report':{'assessment':{'4':'unknown'}}})),\
                patch.object(driver,'fault_once') as fault,contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaisesRegex(RuntimeError,'baseline incomplete'):driver.run({'approved_at':now},{})
            fault.assert_not_called()

    def test_actual_sqlite_session_identity_is_read_only_and_no_legacy_json_fallback(self):
        import sqlite3
        store=Path(self.tmp.name)/'agent.sqlite'
        key='agent:main:subagent:bmes-recovery-diagnostics';sid=self.session['session_id']
        with sqlite3.connect(store) as db:
            db.executescript('CREATE TABLE session_nodes(session_key,current_session_id,entry_valid);CREATE TABLE session_windows(session_id,session_key);')
            db.execute('INSERT INTO session_nodes VALUES(?,?,1)',(key,sid));db.execute('INSERT INTO session_windows VALUES(?,?)',(sid,key));db.commit()
        before=store.read_bytes()
        self.assertEqual(preflight.existing_session(store),{'session_key':key,'session_id':sid})
        self.assertEqual(before,store.read_bytes())
        with sqlite3.connect(store) as db:db.execute('UPDATE session_nodes SET entry_valid=0');db.commit()
        with self.assertRaises(ValueError):preflight.existing_session(store)
        absent=Path(self.tmp.name)/'absent.sqlite'
        with self.assertRaises(sqlite3.OperationalError):preflight.existing_session(absent)
        self.assertFalse(absent.exists())

    def test_mismatched_session_window_is_rejected(self):
        import sqlite3
        store=Path(self.tmp.name)/'agent.sqlite'
        with sqlite3.connect(store) as db:
            db.executescript('CREATE TABLE session_nodes(session_key,current_session_id,entry_valid);CREATE TABLE session_windows(session_id,session_key);')
            db.execute('INSERT INTO session_nodes VALUES(?,?,1)',(self.session['session_key'],self.session['session_id']));db.commit()
        with self.assertRaises(ValueError):preflight.existing_session(store)

    def test_exact_host_inventory_entrypoint_does_not_depend_on_legacy_session(self):
        collector={**self.normal,'static_inventory_digest':'f'*64,'disks':{'private':'mapping'},'report_secret_file':'/private/key'}
        stream=io.StringIO()
        with patch.object(preflight,'collector_policy',return_value=collector),\
                patch.object(preflight,'existing_session',side_effect=AssertionError('must not read consumed session')),contextlib.redirect_stdout(stream):
            exec(preflight.INVENTORY_CHECK,{'ROOT':self.tmp.name})
        result=json.loads(stream.getvalue())
        self.assertNotIn('session',result)
        self.assertNotIn('disks',result['normal_policy'])
        self.assertNotIn('report_secret_file',result['normal_policy'])
        self.assertFalse(result['settings_changed'])

    def test_unused_state_rejects_real_lowercase_invocation_reservation(self):
        root=Path(self.tmp.name)
        for name in ['pilot-state','worker-state','diagnostic-state','invocation-state','maintenance/runtime']:
            d=root/name;d.mkdir(parents=True);(d/'DISABLED').touch();(d/'PAUSE_REPAIRS').touch()
        preflight.unused_state(root)
        record=root/'invocation-state/invocation.json';record.write_text('{"outcome":"unknown"}')
        with self.assertRaises(ValueError):preflight.unused_state(root)
        self.assertEqual(record.read_text(),'{"outcome":"unknown"}')

    def test_unused_state_rejects_unrecognized_ledger_without_resetting_it(self):
        root=Path(self.tmp.name)
        for name in ['pilot-state','worker-state','diagnostic-state','invocation-state','maintenance/runtime']:
            d=root/name;d.mkdir(parents=True)
        record=root/'worker-state/future-budget.db';record.write_bytes(b'retained')
        with self.assertRaises(ValueError):preflight.unused_state(root)
        self.assertEqual(record.read_bytes(),b'retained')
