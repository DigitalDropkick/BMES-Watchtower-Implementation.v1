"""Synthetic owner exception only; no production identities or side effects."""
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

from recovery import maintenance, owner_maintenance as owner, pilot_safety
from recovery.adapters import WatchtowerSource, IndependentVerifier
from recovery.core import Engine
from recovery.recording_evidence import stamp
from test_core import policy
from test_repair_preparation import fixture

ROOT = Path(__file__).resolve().parents[2]


class OwnerMaintenanceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)/('b'*40)
        self.d = self.root/'maintenance'; self.d.mkdir(parents=True)
        (self.d/'runtime').mkdir()
        self.now = time.time()
        self.database = self.root/'source.db'
        self.db = sqlite3.connect(self.database); self.addCleanup(self.db.close)
        self.db.executescript('''CREATE TABLE operational_state(scope,state,changed_at);
        CREATE TABLE blue_setup_cycles(id,system_name,cycle_id,completed_at);
        CREATE TABLE blue_telegram_users(user_id,role,enabled);
        CREATE TABLE blue_confirmations(system_name,cycle_id,confirmer_id);
        CREATE TABLE blue_field_current(system_id,payload_json,received_at);
        CREATE TABLE blue_field_reports(id INTEGER PRIMARY KEY,system_id,payload_json,received_at);''')
        self.p, self.v, _ = fixture(self.now)
        self.p.update(system_id='sentry-ser5', owner_maintenance=True, candidate_commit=self.root.name,
                      deployment_id=str(uuid.uuid4()), cycle_id=str(uuid.uuid4()),
                      maintenance_window=str(self.d/'MAINTENANCE.json'), disable_file=str(self.d/'OBSERVATION_DISABLED'))
        self.auth = dict(kind='sentry-single-owner-maintenance-v1', authorization_id=str(uuid.uuid4()),
                         pilot_id=self.p['deployment_id'], candidate_commit=self.root.name, owner_id='101',
                         recorded_at=stamp(self.now-300), reason='Synthetic single owner; no second approver',
                         authorization='Synthetic fixture, not an actual owner approval',
                         cycle_id=self.p['cycle_id'], setup_changed_at=stamp(self.now-3600),
                         scope=copy.deepcopy(owner.SCOPE), activation_requires_separate_live_approval=True)
        self.save_auth()
        self.db.execute("INSERT INTO blue_telegram_users VALUES('101','admin',1)")
        self.db.execute("INSERT INTO operational_state VALUES('blue_moon:sentry-ser5','SETUP',?)", (self.auth['setup_changed_at'],))
        self.db.execute("INSERT INTO blue_setup_cycles VALUES(1,'sentry-ser5',?,NULL)", (self.p['cycle_id'],))
        self.db.commit()
        self.config = dict(system='sentry-ser5', owner_maintenance=True, controlled_pilot=True,
                           deployment=self.p['deployment_id'], evidence_policy=str(self.root/'policy.json'),
                           source_database=str(self.database), production_state_database=str(self.database),
                           deployment_state_changed_at=self.auth['setup_changed_at'], maintenance_expires_at=self.now+2700,
                           pilot_fault_file=str(self.d/'FAULT.json'))

    def save_auth(self):
        raw=(json.dumps(self.auth,sort_keys=True)+'\n').encode()
        (self.d/'OWNER-AUTHORIZATION.json').write_bytes(raw)
        self.p['owner_authorization_sha256']=hashlib.sha256(raw).hexdigest()
        (self.root/'policy.json').write_text(json.dumps(self.p))

    def approval(self, **changes):
        return dict(pilot_id=self.auth['pilot_id'],owner_id='101',authorization_sha256=self.p['owner_authorization_sha256'],
                    live_scope_approved=True,restoration_ready=True,approved_at=self.now,window_seconds=2700,**changes)

    def activate(self):
        return owner.activate(self.p,self.approval(),self.db,database=str(self.database),now=self.now)

    def controller(self):
        return policy(**self.config, max_actions=1, resolution_seconds=1800,
                      allowed_actions=['start_camera1_recording'], default_action='start_camera1_recording',
                      repairable_faults=['manual_recording_stopped'])

    def reports(self, stopped=True, unknown=False):
        self.db.execute('DELETE FROM blue_field_current'); self.db.execute('DELETE FROM blue_field_reports')
        for ident, at in [(1,self.now-70),(2,self.now)]:
            v=fixture(at)[1]
            v.update(deployment_id=self.p['deployment_id'],cycle_id=self.p['cycle_id'],
                     measurement_started_at=stamp(at-40),measurement_seconds=39)
            for c in v['cameras']:c['growth_started_at']=stamp(at-35)
            if stopped:v['cameras'][0].update(growth_bytes=0,growing=False,recording_fresh=False,recording_now=False)
            if unknown:v['cameras'][3].update(growth_bytes=None,growing=None,growth_reason='measurement_unavailable')
            self.db.execute('INSERT INTO blue_field_reports VALUES(?,?,?,?)',(ident,'sentry-ser5',json.dumps(v),stamp(at)))
        self.db.execute('INSERT INTO blue_field_current VALUES(?,?,?)',('sentry-ser5',json.dumps(v),stamp(self.now)))
        self.db.commit();return v

    def test_preparation_has_no_clock_and_cannot_make_maintenance_eligible(self):
        self.assertFalse((self.d/'OWNER-ACTIVATION.json').exists())
        self.assertFalse((self.d/'MAINTENANCE.json').exists())
        with self.assertRaises(ValueError):maintenance.check(self.p,deployed=True)
        self.assertEqual(WatchtowerSource(self.controller()).events(),[])

    def test_explicit_activation_changes_no_humans_or_operational_state(self):
        before=self.db.total_changes;w=self.activate()
        self.assertEqual(w['deadline_epoch'],self.now+2700)
        self.assertEqual(maintenance.check(self.p,conn=self.db,deployed=True,now=self.now)['window_id'],self.auth['pilot_id'])
        self.assertEqual(self.db.total_changes,before)
        self.assertEqual(self.db.execute('SELECT count(*) FROM blue_confirmations').fetchone()[0],0)
        self.assertEqual(self.db.execute('SELECT state FROM operational_state').fetchone()[0],'SETUP')
        with self.assertRaises(ValueError):maintenance.bind_deployed(self.p,self.db,now=self.now)

    def test_separate_live_permission_and_restoration_are_mandatory(self):
        for changes in [dict(live_scope_approved=False),dict(restoration_ready=False),dict(owner_id='102'),
                        dict(window_seconds=2701),dict(window_seconds=True),dict(approved_at=self.now-301)]:
            a=self.approval();a.update(changes)
            with self.assertRaises(ValueError):owner.activate(self.p,a,self.db,database=str(self.database),now=self.now)
            self.assertFalse((self.d/'OWNER-ACTIVATION.json').exists())

    def test_expiry_restart_reboot_and_wall_rollback_never_renew(self):
        self.activate();raw=(self.d/'OWNER-ACTIVATION.json').read_bytes()
        for kw in [dict(now=self.now+2700),dict(boot='rebooted'),dict(monotonic=time.monotonic()+2800),dict(now=self.now-1)]:
            with self.assertRaises(ValueError):maintenance.check(self.p,**kw)
        with self.assertRaises(ValueError):self.activate()
        self.assertEqual(raw,(self.d/'OWNER-ACTIVATION.json').read_bytes())

    def test_crash_after_reservation_consumes_identity_without_enabling(self):
        with patch('recovery.maintenance.claim',side_effect=OSError('synthetic crash')):
            with self.assertRaises(OSError):self.activate()
        self.assertTrue((self.d/'OWNER-ACTIVATION.json').exists())
        with self.assertRaises(FileExistsError):self.activate()
        with self.assertRaises(ValueError):maintenance.check(self.p)

    def test_no_other_system_scope_action_or_candidate_is_authorized(self):
        for name in ['argus-ser5','ranger-ser5','another']:
            with self.assertRaises(ValueError):owner.authorization({**self.p,'system_id':name})
        for changes in [dict(candidate_commit='c'*40),dict(deployment_id=str(uuid.uuid4())),dict(cycle_id=str(uuid.uuid4())),dict(camera_ids=[1,2,3])]:
            with self.assertRaises(ValueError):owner.authorization({**self.p,**changes})
        self.auth['scope']['action']='restart_recorder';self.save_auth()
        with self.assertRaises(ValueError):self.activate()

    def test_revocation_disabled_owner_or_state_cycle_timestamp_drift_fences(self):
        self.activate()
        for sql in ["UPDATE operational_state SET state='DEPLOYED'", "UPDATE operational_state SET changed_at='drift'",
                    "UPDATE blue_setup_cycles SET cycle_id='different'", "UPDATE blue_setup_cycles SET completed_at='done'",
                    "UPDATE blue_telegram_users SET enabled=0", "UPDATE blue_telegram_users SET role='viewer'"]:
            self.db.execute('SAVEPOINT drift');self.db.execute(sql)
            with self.assertRaises(ValueError):maintenance.check(self.p,conn=self.db,now=self.now)
            self.db.execute('ROLLBACK TO drift');self.db.execute('RELEASE drift')
        (self.d/'REVOKED').touch()
        with self.assertRaises(ValueError):maintenance.check(self.p,now=self.now)

    def test_source_and_diagnostic_proof_require_current_all_four_technical_evidence(self):
        self.activate();self.reports()
        events=WatchtowerSource(self.controller()).events()
        self.assertTrue(any(e['fault']=='manual_recording_stopped' for e in events))
        proof=IndependentVerifier(self.controller(),clock=lambda:self.now+1).verify(
            dict(system='sentry-ser5',deployment=self.p['deployment_id'],basis=self.now-179),diagnostic=True)
        self.assertIsNotNone(proof);self.assertFalse(proof['healthy'])
        self.reports(unknown=True)
        self.assertFalse(any(e['fault']=='manual_recording_stopped' for e in WatchtowerSource(self.controller()).events()))
        self.assertIsNone(IndependentVerifier(self.controller(),clock=lambda:self.now+1).verify(
            dict(system='sentry-ser5',deployment=self.p['deployment_id'],basis=self.now-179),diagnostic=True))

    def test_revoked_or_drifted_exception_cannot_dispatch_even_previously_queued_work(self):
        self.activate()
        f=dict(version=1,fault_id=str(uuid.uuid4()),system='sentry-ser5',deployment=self.p['deployment_id'],camera=1,action='recordStop',started_at=self.now)
        (self.d/'FAULT.json').write_text(json.dumps(f));(self.d/'FAULT-RESULT.json').write_text(json.dumps(dict(fault_id=f['fault_id'],outcome='api_accepted')))
        job=dict(fault_started_at=self.now,deadline=self.now+1800,expires=self.now+100)
        self.assertTrue(pilot_safety.action_allowed(self.config,job,self.now+1))
        self.db.execute("UPDATE operational_state SET changed_at='drift'");self.db.commit()
        self.assertFalse(pilot_safety.action_allowed(self.config,job,self.now+1))
        engine=Engine(self.root/'controller',self.controller(),clock=lambda:self.now+1)
        with engine.transaction() as db:
            self.assertEqual(engine.controlled_stop(db,{'created':self.now},self.now+1),'owner_maintenance_ineligible')
        self.assertIsNone(engine.claim_notification())
        self.assertFalse(engine.current_notification({}))

    def test_expired_exception_calls_no_model_and_creates_no_worker_ledger(self):
        from recovery.diagnostic_worker import execute
        self.activate();transport=Mock(side_effect=AssertionError('no model call'))
        cfg={**self.config,'mode':'pilot','approval':True,'tool_free_session_approved':True,
             'package_version':'2026.9.3','one_shot':True}
        state=self.root/'never-created'
        with patch('recovery.diagnostic_worker.validate_job'):
            result=execute({},cfg,state,Mock(),transport=transport,clock=lambda:self.now+2701)
        self.assertEqual(result,'blocked');transport.assert_not_called();self.assertFalse(state.exists())

    def test_revocation_after_diagnostic_reservation_blocks_model_and_retains_allowance(self):
        from recovery.diagnostic_worker import execute
        self.activate();transport=Mock(side_effect=AssertionError('no model call'))
        f=dict(version=1,fault_id=str(uuid.uuid4()),system='sentry-ser5',deployment=self.p['deployment_id'],camera=1,action='recordStop',started_at=self.now)
        (self.d/'FAULT.json').write_text(json.dumps(f));(self.d/'FAULT-RESULT.json').write_text(json.dumps(dict(fault_id=f['fault_id'],outcome='api_accepted')))
        cfg={**self.config,'mode':'pilot','approval':True,'tool_free_session_approved':True,
             'package_version':'2026.9.3','one_shot':True,'package_root':'synthetic',
             'agent_id':'synthetic','gateway_config':'synthetic','session_id':'synthetic'}
        job=dict(id=str(uuid.uuid4()),kind='diagnose',fault_started_at=self.now,deadline=self.now+1800,expires=self.now+60)
        state=self.root/'diagnostic-state'
        def revoke(_):
            (self.d/'REVOKED').touch();return 'synthetic prompt'
        with patch('recovery.diagnostic_worker.validate_job'),patch('recovery.diagnostic_worker.prompt',side_effect=revoke):
            self.assertEqual(execute(job,cfg,state,Mock(),transport=transport,clock=lambda:self.now+1),'unknown')
        transport.assert_not_called()
        with sqlite3.connect(state/'diagnostics.sqlite3') as db:self.assertEqual(db.execute('SELECT outcome FROM runs').fetchall(),[('unknown',)])
        (self.d/'REVOKED').unlink()  # Synthetic test only: prove reservation still consumed.
        with patch('recovery.diagnostic_worker.validate_job'):
            self.assertEqual(execute({**job,'id':str(uuid.uuid4())},cfg,state,Mock(),transport=transport,clock=lambda:self.now+2),'blocked')
        transport.assert_not_called()

    def test_owner_exception_does_not_relax_existing_two_person_binding(self):
        self.activate()
        with self.assertRaises(ValueError):maintenance.check({**self.p,'owner_maintenance':False},deployed=True)
        self.assertEqual(self.db.execute('SELECT count(*) FROM blue_confirmations').fetchone()[0],0)
        with self.assertRaises(ValueError):self.controller().__class__({**self.controller().data,'system':'argus-ser5'})

    def test_new_growth_with_old_video_still_cannot_prove_owner_pilot_recovery(self):
        a=self.approval();a['approved_at']=self.now-200
        w=owner.activate(self.p,a,self.db,database=str(self.database),now=self.now-200)
        self.config['maintenance_expires_at']=w['deadline_epoch']
        v=self.reports(stopped=False)
        job=dict(system='sentry-ser5',deployment=self.p['deployment_id'],basis=self.now-55,
                 fault_started_at=self.now-60,deadline=self.now+1740)
        verifier=IndependentVerifier(self.controller(),clock=lambda:self.now+1)
        self.assertIsNotNone(verifier.verify(job))
        for c in v['cameras']:c['media_sample']['recording_started_at']=stamp(self.now-500)
        self.db.execute('UPDATE blue_field_current SET payload_json=?',(json.dumps(v),));self.db.commit()
        self.assertIsNone(verifier.verify(job))

    def test_real_receiver_handler_accepts_scoped_setup_and_rejects_revocation(self):
        import test_normal_receiver
        t=test_normal_receiver.NormalReceiverTests();t.setUp();self.addCleanup(t.doCleanups)
        d=t.legacy.root/('c'*40)/'maintenance';d.mkdir(parents=True);(d/'runtime').mkdir()
        auth={**self.auth,'candidate_commit':'c'*40}
        raw=json.dumps(auth).encode();(d/'OWNER-AUTHORIZATION.json').write_bytes(raw)
        t.p.update({k:self.p[k] for k in ['system_id','owner_maintenance','deployment_id','cycle_id']})
        t.p.update(candidate_commit='c'*40,owner_authorization_sha256=hashlib.sha256(raw).hexdigest(),
                   maintenance_window=str(d/'MAINTENANCE.json'),disable_file=str(d/'OBSERVATION_DISABLED'))
        with sqlite3.connect(t.module.DB_PATH) as db:
            db.executescript('''CREATE TABLE operational_state(scope,state,changed_at);
            CREATE TABLE blue_setup_cycles(id,system_name,cycle_id,completed_at);
            CREATE TABLE blue_telegram_users(user_id,role,enabled);
            CREATE TABLE blue_confirmations(system_name,cycle_id,confirmer_id);''')
            db.execute("INSERT INTO operational_state VALUES('blue_moon:sentry-ser5','SETUP',?)",(auth['setup_changed_at'],))
            db.execute("INSERT INTO blue_setup_cycles VALUES(1,'sentry-ser5',?,NULL)",(auth['cycle_id'],))
            db.execute("INSERT INTO blue_telegram_users VALUES('101','admin',1)");db.commit()
            a=self.approval();a['authorization_sha256']=t.p['owner_authorization_sha256']
            owner.activate(t.p,a,db,database=str(t.module.DB_PATH),now=self.now)
        t.v.update(cycle_id=t.p['cycle_id'],deployment_id=t.p['deployment_id'])
        self.assertEqual(t.post()[0],202)
        (d/'REVOKED').touch()
        t.v=fixture(time.time())[1];t.v.update(cycle_id=t.p['cycle_id'],deployment_id=t.p['deployment_id'])
        self.assertNotEqual(t.post()[0],202)
        with sqlite3.connect(t.module.DB_PATH) as db:
            self.assertEqual(db.execute('SELECT state FROM operational_state').fetchone()[0],'SETUP')
            self.assertEqual(db.execute('SELECT count(*) FROM blue_confirmations').fetchone()[0],0)


class BridgeImportPathTests(unittest.TestCase):
    def test_dynamic_native_import_needs_app_helper_on_actual_bridge_path(self):
        from recovery.deploy.repair_service_wiring import drop_in
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);app=root/'app';app.mkdir();candidate=root/'candidate';candidate.mkdir()
            (app/'sentry_readiness_gate.py').write_bytes((ROOT/'recovery/staged/sentry_readiness_gate.py').read_bytes())
            (app/'native.py').write_text("def technical_gate(conn, system):\n    from sentry_readiness_gate import missing\n    return missing(conn, system)\n")
            script="from controls_bridge import Bridge;from pathlib import Path;b=object.__new__(Bridge);b.native_path=Path("+repr(str(app/'native.py'))+");n=b.native();print(n.technical_gate(None,'sentry-ser5'))"
            import os
            before=subprocess.run(['/usr/bin/python3','-B','-c',script],cwd=ROOT/'bridge',env={**os.environ,'PYTHONPATH':str(candidate)},capture_output=True,text=True)
            self.assertNotEqual(before.returncode,0);self.assertIn('sentry_readiness_gate',before.stderr)
            declared=drop_in('bmes-controls-bridge.service','/opt/ddk-watchtower/repair-candidates/'+'b'*40)
            path=declared.split('PYTHONPATH=',1)[1].split('"',1)[0].replace('/opt/ddk-watchtower/repair-candidates/'+'b'*40,str(candidate)).replace('/opt/ddk-watchtower/app',str(app))
            after=subprocess.run(['/usr/bin/python3','-B','-c',script],cwd=ROOT/'bridge',env={**os.environ,'PYTHONPATH':path},capture_output=True,text=True)
            self.assertEqual(after.returncode,0,after.stderr);self.assertIn('fresh_recording_policy_unavailable',after.stdout)
            with self.assertRaises(ValueError):drop_in('ddk-watchtower-telegram-control.service','/opt/ddk-watchtower/repair-candidates/'+'b'*40)
