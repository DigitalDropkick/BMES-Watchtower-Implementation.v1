"""Synthetic readiness/pilot tests. No live cameras, roles, sends or model calls."""
import copy
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import time
import unittest
import uuid
from unittest.mock import Mock, patch

from recovery import maintenance, pilot_safety
from recovery.core import Engine
from recovery.recording_evidence import stamp
from recovery.staged.sentry_normal_guard import readiness_missing
from test_core import policy, make_event
from test_repair_preparation import fixture
import test_pilot_routing

ROOT=Path(__file__).resolve().parents[2]


class MaintenanceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);(self.root/'runtime').mkdir()
        self.now=time.time();self.db=sqlite3.connect(self.root/'source.db');self.addCleanup(self.db.close)
        self.db.executescript('''CREATE TABLE operational_state(scope,state,changed_at);
        CREATE TABLE blue_setup_cycles(id,system_name,cycle_id,completed_at);
        CREATE TABLE blue_confirmations(system_name,cycle_id,confirmer_id);
        CREATE TABLE blue_telegram_users(user_id,enabled,role);
        CREATE TABLE blue_field_current(system_id,payload_json);
        INSERT INTO operational_state VALUES('blue_moon:sentry-ser5','SETUP','setup');
        INSERT INTO blue_setup_cycles VALUES(1,'sentry-ser5','synthetic-cycle',NULL);''')
        self.p,self.v,_=fixture(self.now)
        self.p.update(maintenance_window=str(self.root/'MAINTENANCE.json'),disable_file=str(self.root/'OBSERVATION_DISABLED'))
        self.w=dict(database=str(self.root/'source.db'),kind='repair-readiness-v1',role='watchtower',window_id=self.p['deployment_id'],cycle_id=self.p['cycle_id'],
                    setup_changed_at='setup',start_epoch=self.now-1,deadline_epoch=self.now+2699)
        maintenance.claim(self.root,self.w)
        self.db.execute('INSERT INTO blue_field_current VALUES (?,?)',('sentry-ser5',json.dumps(self.v)))
        self.db.commit()

    def test_set_up_then_legitimate_completed_cycle_requires_explicit_binding(self):
        maintenance.check(self.p,conn=self.db)
        with self.assertRaises(ValueError):maintenance.check(self.p,conn=self.db,deployed=True)
        self.db.execute("UPDATE operational_state SET state='DEPLOYED',changed_at='deployed'")
        self.db.execute("UPDATE blue_setup_cycles SET completed_at='complete'")
        with self.assertRaises(ValueError):maintenance.check(self.p,conn=self.db)
        with self.assertRaises(ValueError):maintenance.bind_deployed(self.p,self.db)
        for i,role in [(1,'admin'),(2,'confirmer')]:
            self.db.execute('INSERT INTO blue_telegram_users VALUES (?,1,?)',(i,role))
            self.db.execute("INSERT INTO blue_confirmations VALUES('sentry-ser5','synthetic-cycle',?)",(i,))
        changes=self.db.total_changes
        binding=maintenance.bind_deployed(self.p,self.db)
        self.assertEqual(self.db.total_changes,changes)
        self.assertEqual(binding['state_changed_at'],'deployed')
        maintenance.check(self.p,conn=self.db,deployed=True)
        with self.assertRaises(FileExistsError):maintenance.bind_deployed(self.p,self.db)
        self.db.execute("UPDATE operational_state SET changed_at='later'")
        with self.assertRaises(ValueError):maintenance.check(self.p,conn=self.db)

    def test_closed_expired_reboot_and_cycle_drift_fence_without_replenishment(self):
        with self.assertRaises(FileExistsError):maintenance.claim(self.root,self.w)
        for kw in [dict(now=self.now+2700),dict(boot='other'),dict(monotonic=time.monotonic()+2800)]:
            with self.assertRaises(ValueError):maintenance.check(self.p,conn=self.db,**kw)
        (self.root/'OBSERVATION_DISABLED').touch()
        with self.assertRaises(ValueError):maintenance.check(self.p,conn=self.db)
        self.assertEqual(json.loads((self.root/'MAINTENANCE.json').read_text())['deadline_epoch'],self.w['deadline_epoch'])

    def test_missing_lease_withdraws_confidence_instead_of_leaving_cached_pass(self):
        from recovery.normal_evidence import assess
        p={**self.p,'maintenance_window':str(self.root/'missing.json')}
        self.assertEqual(set(assess(self.v,p,self.now).values()),{'unknown'})

    def test_baseline_requires_two_consecutive_current_windows(self):
        self.db.execute("UPDATE operational_state SET state='DEPLOYED',changed_at='deployed'")
        self.db.execute("UPDATE blue_setup_cycles SET completed_at='complete'")
        for i in [1,2]:
            self.db.execute("INSERT INTO blue_telegram_users VALUES(?,1,'admin')",(i,))
            self.db.execute("INSERT INTO blue_confirmations VALUES('sentry-ser5','synthetic-cycle',?)",(i,))
        self.db.commit();maintenance.bind_deployed(self.p,self.db)
        self.db.execute('CREATE TABLE blue_field_reports(id,system_id,payload_json,received_at)')
        for i,at in [(1,self.now-70),(2,self.now)]:
            v=fixture(at)[1];v.update(measurement_started_at=stamp(at-40),measurement_seconds=39)
            for c in v['cameras']:c['growth_started_at']=stamp(at-35)
            self.db.execute("INSERT INTO blue_field_reports VALUES(?,'sentry-ser5',?,?)",(i,json.dumps(v),stamp(at)))
        self.db.commit();pol=self.root/'policy.json';pol.write_text(json.dumps(self.p))
        cfg=dict(mode='pilot',policy_status='APPROVED',source_database=str(self.root/'source.db'),evidence_policy=str(pol))
        baseline=pilot_safety.baseline(cfg,now=self.now+1)
        self.assertEqual([r['id'] for r in baseline['reports']],[1,2])
        v['cameras'][3].update(growth_bytes=None,growing=None,growth_reason='measurement_unavailable')
        self.db.execute('UPDATE blue_field_reports SET payload_json=? WHERE id=2',(json.dumps(v),));self.db.commit()
        with self.assertRaises(ValueError):pilot_safety.baseline(cfg,now=self.now+1)

    def test_old_observation_cannot_be_combined_with_new_lease(self):
        from recovery.normal_transport import lifecycle_module
        with self.assertRaises(ValueError):lifecycle_module({**self.p,'observation_window':'old'})

    def test_fresh_check_gate_never_uses_cached_pass_or_synthesizes_humans(self):
        changes=self.db.total_changes
        self.assertEqual(readiness_missing(self.db,'sentry-ser5',{'normal_recording':self.p},self.now),[])
        self.assertEqual(len(readiness_missing(self.db,'sentry-ser5',{'normal_recording':self.p},self.now+181)),4)
        disabled={**self.p,'mode':'disabled'}
        self.assertEqual(len(readiness_missing(self.db,'sentry-ser5',{'normal_recording':disabled},self.now)),4)
        self.assertEqual(self.db.total_changes,changes)
        self.assertEqual(readiness_missing(self.db,'other',{},self.now),[])

    def test_actual_readiness_patch_calls_fresh_gate_at_confirm_and_deploy(self):
        path=self.root/'readiness.py';path.write_bytes((ROOT/'bridge/tests/fixtures/blue_readiness.py').read_bytes())
        result=subprocess.run(['patch','--batch','--fuzz=0',str(path),str(ROOT/'recovery/staged/sentry-fresh-readiness.patch')],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        module={};exec(compile(path.read_text(),str(path),'exec'),module)
        import types, sys
        from recovery.staged.sentry_normal_guard import installed_readiness_missing
        patcher=patch.dict(sys.modules,sentry_readiness_gate=types.SimpleNamespace(missing=installed_readiness_missing))
        patcher.start();self.addCleanup(patcher.stop)
        # Exercise real technical/readiness functions against source-derived schema;
        # mock only the host reachability helper and policy loading, never the gate.
        self.db.execute('CREATE TABLE blue_readiness_checks(cycle_id,system_name,check_key,status,source,updated_by,updated_at)')
        self.db.row_factory=sqlite3.Row
        self.db.execute('ALTER TABLE blue_confirmations ADD COLUMN confirmed_at')
        self.db.execute('ALTER TABLE blue_confirmations ADD COLUMN confirmer_name')
        module['active_cycle']=lambda *_:{'cycle_id':'synthetic-cycle'}
        module['host_reachability']=lambda *_:{'ok':True}
        for key in module['REQUIRED_CHECKS']:
            self.db.execute("INSERT INTO blue_readiness_checks(cycle_id,system_name,check_key,status,source,updated_by,updated_at) VALUES('synthetic-cycle','sentry-ser5',?,'PASS','manual','human','old')",(key,))
        with patch('bridge.vendor.blue_field_evidence.load_policy',return_value={'normal_recording':self.p}),patch('recovery.staged.sentry_normal_guard.time.time',return_value=self.now+181):
            ok,missing=module['technical_gate'](self.db,'sentry-ser5');self.assertFalse(ok)
            self.assertEqual(len(missing),4)
            self.assertFalse(module['readiness'](self.db,'sentry-ser5')['ready'])
            with self.assertRaises(RuntimeError):module['confirm'](self.db,'sentry-ser5','human','human')
        self.assertEqual(self.db.execute('SELECT count(*) FROM blue_confirmations').fetchone()[0],0)


class ControlledPilotTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.now=1001.;self.start=1000.
        self.cfg=dict(mode='pilot',fault_approved=True,baseline_verified_at=1000,maintenance_expires_at=3700,
                      camera=1,expected_cameras=[1,2,3,4],clock_uncertainty_seconds=2,
                      fault_id=str(uuid.uuid4()),deployment='synthetic-pilot')
        self.api=Mock(side_effect=[{'objectList':[dict(id=i,typeID=2,data=dict(online=True,recording=True,recordMode=2)) for i in range(1,5)]},{'status':'ok'}])
        pilot_safety.stop_once(self.cfg,self.root,api=self.api,clock=lambda:self.start)
        self.p=policy(controlled_pilot=True,pilot_fault_file=str(self.root/'FAULT.json'),maintenance_expires_at=3700,
                      max_actions=1,resolution_seconds=1800,verification_seconds=1800,worker_allowance_id=str(uuid.uuid4()),
                      default_action='start_camera1_recording',allowed_actions=['start_camera1_recording'],repairable_faults=['manual_recording_stopped'])
        self.e=Engine(self.root/'state',self.p,lambda:self.now)
        self.ident=self.e.ingest(make_event(fault='manual_recording_stopped',detected=1001))

    def test_fault_allowance_not_reset_even_when_api_uncertain(self):
        with self.assertRaises(FileExistsError):pilot_safety.stop_once(self.cfg,self.root,api=Mock(return_value={'objectList':[dict(id=i,typeID=2,data=dict(online=True,recording=True,recordMode=2)) for i in range(1,5)]}),clock=lambda:self.start)
        root=self.root/'unknown';root.mkdir()
        api=Mock(side_effect=[{'objectList':[dict(id=i,typeID=2,data=dict(online=True,recording=True,recordMode=2)) for i in range(1,5)]},TimeoutError()])
        self.assertEqual(pilot_safety.stop_once(self.cfg,root,api=api,clock=lambda:self.start)['outcome'],'unknown')
        with self.assertRaises(ValueError):pilot_safety.fault({**self.p.data,'pilot_fault_file':str(root/'FAULT.json')},self.now)

    def test_disabled_fault_entrypoint_has_no_api_or_state_side_effect(self):
        api=Mock(side_effect=AssertionError('API'))
        self.assertEqual(pilot_safety.stop_once({'mode':'disabled'},self.root/'absent',api=api),{'disabled':True})
        self.assertFalse((self.root/'absent').exists())

    def test_fixed_fault_deadline_and_takeover_independent_of_model(self):
        job=self.e.claim('repair');self.assertEqual(job['deadline'],2800);self.assertEqual(job['fault_started_at'],1000)
        self.now=1300;self.e.sweep()
        self.assertFalse(self.e.current_lease(job));self.assertIsNone(self.e.claim('repair'))
        row=self.e.status()['incidents'][0];self.assertEqual(row['escalation'],'manual_takeover_due')
        e=Engine(self.e.root,self.p,lambda:self.now)
        self.assertEqual(e.ingest(make_event(source='later',fault='manual_recording_stopped',detected=1300)),self.ident)
        self.assertEqual(e.status()['incidents'][0]['deadline'],2800)
        self.assertFalse(pilot_safety.action_allowed(self.p.data,job,self.now))

    def repair(self):
        from recovery.repair_receipt import receipt
        job=self.e.claim('repair');r=receipt(job,self.p['worker_allowance_id'])
        r.update(outcome='success',action_attempted=True,reason='api_accepted',action_started_at=self.now,action_finished_at=self.now+1)
        self.now+=1;self.assertTrue(self.e.complete(job,'success',worker_receipt=r));self.now+=1
        return self.e.claim('verify')

    def test_timely_growth_allows_rollover_wait_but_is_not_recovery(self):
        job=self.repair()
        v=dict(kind='camera1_growth',independent=True,system=job['system'],deployment=job['deployment'],basis=job['basis'],observed_at=self.now,digest='a'*64)
        self.assertTrue(self.e.record_progress(job,v));self.assertEqual(self.e.status()['incidents'][0]['state'],'open')
        self.e.defer_verification(job);self.now=1301;self.e.sweep()
        self.assertEqual(self.e.status()['incidents'][0]['state'],'open')
        self.now=2800;self.e.sweep();self.assertEqual(self.e.status()['incidents'][0]['escalation'],'deadline_expired')

    def test_operator_takeover_and_late_growth_cannot_produce_pilot_pass(self):
        job=self.repair();(self.root/'MANUAL_TAKEOVER').touch()
        proof=dict(system=job['system'],deployment=job['deployment'],independent=True,healthy=True,observed_at=self.now,digest='a'*64)
        self.assertFalse(self.e.complete(job,'success',proof));self.e.sweep()
        self.assertNotEqual(self.e.status()['pilot_outcomes'][0]['outcome'],'PASS')
        self.now=1300
        self.assertFalse(self.e.record_progress(job,{**proof,'kind':'camera1_growth','basis':job['basis']}))


class DisabledDeliveryRoutingTests(test_pilot_routing.RoutingTests):
    def test_completed_cycle_transition_routes_only_approved_sentry_without_action_bypass(self):
        from recovery.staged.sentry_normal_guard import owner_only_route
        root=Path(self.tmp.name);lease=root/'MAINTENANCE.json'
        lease.write_text(json.dumps(dict(kind='repair-readiness-v1',role='watchtower',window_id='pilot',cycle_id='cycle',start_epoch=self.now-100,deadline_epoch=self.now+200)))
        p=self.policy['normal_recording'];p.update(maintenance_window=str(lease),deployment_id='pilot',cycle_id='cycle')
        p['owner_only_window'].update(bind_completed_cycle=True,deployment_state_changed_at=None)
        self.db.executescript("CREATE TABLE operational_state(scope,state,changed_at); CREATE TABLE blue_setup_cycles(id,system_name,cycle_id,completed_at); CREATE TABLE blue_confirmations(system_name,cycle_id,confirmer_id);")
        self.db.execute("INSERT INTO operational_state VALUES('blue_moon:sentry-ser5','DEPLOYED',?)",(stamp(self.now-40),))
        self.db.execute("INSERT INTO blue_setup_cycles VALUES(1,'sentry-ser5','cycle',?)",(stamp(self.now-41),))
        for i in ['one','two']:
            self.db.execute("INSERT INTO blue_telegram_users VALUES(?,'admin',1)",(i,))
            self.db.execute("INSERT INTO blue_confirmations VALUES('sentry-ser5','cycle',?)",(i,))
        ctx=copy.deepcopy(self.degraded);ctx['operational_state']['systems']['sentry-ser5']['changed_at']=stamp(self.now-40)
        event=self.event(2,'healthy','deployment_application_degraded',ctx,self.now-30)
        changes=self.db.total_changes
        self.assertTrue(owner_only_route(self.db,event,self.policy));self.assertEqual(self.db.total_changes,changes)
        self.assertFalse((root/'DEPLOYED.json').exists())
        self.db.execute("UPDATE blue_setup_cycles SET cycle_id='another'")
        self.assertFalse(owner_only_route(self.db,event,self.policy))

    def test_explicit_routing_approval_survives_observation_stop_only_for_bound_chain(self):
        self.policy['normal_recording']['owner_only_window']['retain_after_observation_disable']=True
        self.event(2,'healthy','deployment_application_degraded',self.degraded,self.now-30)
        self.deliver();self.sender.assert_not_called()
        self.policy['normal_recording']['mode']='disabled'
        self.event(3,'deployment_application_degraded','healthy',self.healthy,self.now+120)
        self.deliver();self.sender.assert_not_called()
        self.event(4,'healthy','deployment_application_degraded',self.degraded,self.now+121)
        self.deliver();self.assertEqual(self.sender.call_count,1)


if __name__=='__main__':unittest.main()


class PersistentFaultTests(unittest.TestCase):
    def test_previous_other_camera_failure_cannot_authorize_camera1_repair(self):
        from recovery.adapters import WatchtowerSource
        now=time.time();pol,current,_=fixture(now);prior=fixture(now-70)[1]
        for report,at in [(current,now),(prior,now-70)]:
            report.update(measurement_started_at=stamp(at-40),measurement_seconds=39)
            for c in report['cameras']:c['growth_started_at']=stamp(at-35)
            report['cameras'][0].update(growth_bytes=0,growing=False,recording_fresh=False,recording_now=False)
        prior['cameras'][1].update(growth_bytes=0,growing=False,recording_fresh=False,recording_now=False)
        with sqlite3.connect(':memory:') as db:
            db.executescript("CREATE TABLE operational_state(scope,state,changed_at); CREATE TABLE blue_setup_cycles(id,system_name,cycle_id); CREATE TABLE blue_field_reports(id,system_id,payload_json);")
            db.execute("INSERT INTO operational_state VALUES('blue_moon:sentry-ser5','DEPLOYED','bound')")
            db.execute("INSERT INTO blue_setup_cycles VALUES(1,'sentry-ser5',?)",(pol['cycle_id'],))
            for i,p in enumerate([prior,current]):db.execute("INSERT INTO blue_field_reports VALUES(?,'sentry-ser5',?)",(i,json.dumps(p)))
            controller=policy(deployment=pol['deployment_id'],deployment_state_changed_at='bound')
            events=WatchtowerSource(controller).normal_events(db,pol)
            self.assertTrue(any(e['fault']=='recording_stopped_unapproved' for e in events))
            self.assertFalse(any(e['fault']=='manual_recording_stopped' for e in events))

class ReceiverMaintenanceIntegration(unittest.TestCase):
    def test_authenticated_setup_then_deployed_intake_and_drift_rejection(self):
        import test_normal_receiver
        t=test_normal_receiver.NormalReceiverTests();t.setUp();self.addCleanup(t.doCleanups)
        d=t.legacy.root/'fresh-maintenance';d.mkdir();(d/'runtime').mkdir();now=time.time()
        t.p.update(maintenance_window=str(d/'MAINTENANCE.json'),disable_file=str(d/'OBSERVATION_DISABLED'))
        maintenance.claim(d,dict(kind='repair-readiness-v1',role='watchtower',database=str(t.module.DB_PATH),
                            window_id=t.p['deployment_id'],cycle_id=t.p['cycle_id'],setup_changed_at='setup',
                            start_epoch=now-1,deadline_epoch=now+2699))
        with sqlite3.connect(t.module.DB_PATH) as db:
            db.executescript('''CREATE TABLE operational_state(scope,state,changed_at);
            CREATE TABLE blue_setup_cycles(id,system_name,cycle_id,completed_at);
            CREATE TABLE blue_confirmations(system_name,cycle_id,confirmer_id);
            CREATE TABLE blue_telegram_users(user_id,enabled,role);''')
            db.execute("INSERT INTO operational_state VALUES('blue_moon:sentry-ser5','SETUP','setup')")
            db.execute("INSERT INTO blue_setup_cycles VALUES(1,'sentry-ser5',?,NULL)",(t.p['cycle_id'],))
        self.assertEqual(t.post()[0],202)
        with sqlite3.connect(t.module.DB_PATH) as db:
            db.execute("UPDATE operational_state SET state='DEPLOYED',changed_at='deployed'")
            db.execute("UPDATE blue_setup_cycles SET completed_at='done'")
            for i in [1,2]:
                db.execute("INSERT INTO blue_telegram_users VALUES(?,1,'admin')",(i,))
                db.execute("INSERT INTO blue_confirmations VALUES('sentry-ser5',?,?)",(t.p['cycle_id'],i))
        t.v=fixture(time.time())[1]
        self.assertNotEqual(t.post()[0],202)
        with sqlite3.connect(t.module.DB_PATH) as db:maintenance.bind_deployed(t.p,db)
        self.assertEqual(t.post()[0],202)
        self.assertEqual(t.post()[0],409)
        with sqlite3.connect(t.module.DB_PATH) as db:db.execute("UPDATE operational_state SET changed_at='drift'")
        t.v=fixture(time.time())[1];self.assertNotEqual(t.post()[0],202)
        self.assertEqual(json.loads(t.legacy.saved(t.module)[0])['cycle_id'],t.p['cycle_id'])


class BootstrapTests(unittest.TestCase):
    def test_bot_subprocess_uses_pinned_candidate_without_global_pythonpath(self):
        from recovery.staged import sentry_readiness_gate as gate
        import types,sys
        root='/opt/ddk-watchtower/repair-candidates/'+'a'*40
        module=types.SimpleNamespace(__file__=root+'/recovery/staged/sentry_normal_guard.py',readiness_missing=Mock(return_value=['fresh_recording_4=unknown']))
        pol={'normal_recording':{'runtime_source':root}}
        before=list(sys.path)
        with patch.object(Path,'read_bytes',return_value=json.dumps(pol).encode()),patch.object(gate.importlib,'import_module',return_value=module):
            self.assertEqual(gate.missing(None,'sentry-ser5'),['fresh_recording_4=unknown'])
        self.assertEqual(sys.path,before)
        with patch.object(Path,'read_bytes',side_effect=OSError):
            self.assertEqual(gate.missing(None,'other'),[])
            self.assertEqual(gate.missing(None,'sentry-ser5'),['fresh_recording_policy_unavailable'])


class NarrowDiagnosticTests(unittest.TestCase):
    def test_camera1_diagnostic_cannot_recommend_whole_recorder_restart(self):
        from recovery.diagnostic_contract import validate_result,prompt,identity
        j=dict(system='sentry-ser5',id=str(uuid.uuid4()),incident=str(uuid.uuid4()),run_id=str(uuid.uuid4()),session_key='synthetic',fault='manual_recording_stopped',component='camera1',deadline=2000,snapshot=dict(ref='receiver',digest='a'*64,observed_at=1000))
        r=dict(schema=1,**identity(j),classification='recording_fault',proposed_action='start_camera1_recording',evidence=[j['snapshot']])
        validate_result(j,r)
        with self.assertRaises(ValueError):validate_result(j,{**r,'proposed_action':'restart_recorder'})
        self.assertNotIn('restart_recorder',prompt(j))


class DiagnosticExpiryTests(unittest.TestCase):
    def test_expired_controlled_config_never_reserves_or_calls_model(self):
        from recovery.diagnostic_worker import execute
        with tempfile.TemporaryDirectory() as tmp:
            state=Path(tmp)/'never-created';transport=Mock(side_effect=AssertionError('model'))
            cfg=dict(mode='pilot',approval=True,system='sentry-ser5',tool_free_session_approved=True,package_version='2026.9.3',controlled_pilot=True,one_shot=True,pilot_fault_file=str(Path(tmp)/'missing'))
            with patch('recovery.diagnostic_worker.validate_job'):
                self.assertEqual(execute({},cfg,state,Mock(),transport=transport),'blocked')
            transport.assert_not_called();self.assertFalse(state.exists())
