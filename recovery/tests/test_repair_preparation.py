"""Synthetic tests only: no SSH, recorder control, model calls or Telegram."""
import copy
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
import uuid
from unittest.mock import Mock, patch

from recovery.active_video import warning_categories
from recovery.normal_collector import measure
from recovery.normal_evidence import assess, recovered, continuity, recording_checks, validate
from recovery.recording_evidence import stamp
from recovery.worker import execute
from recovery.adapters import WatchtowerSource, IndependentVerifier
from test_core import policy, Engine, make_event
import test_evidence_ingest as intake_tests


def fixture(at=None):
    f = intake_tests.EvidenceIntakeTests(); f.setUp()
    p, v, now = copy.deepcopy(f.policy), copy.deepcopy(f.payload), f.now
    f.doCleanups()
    p.update(mode="observe", policy_status="APPROVED", measurement_version=3, cycle_id="synthetic-cycle", camera_ids=[1, 2, 3, 4], media_age_seconds=1200)
    v.update(measurement_version=3, cycle_id=p["cycle_id"])
    from recovery.evidence_ingest import CAMERA_FIELDS, CAMERA_V2_FIELDS
    for c in v["cameras"]:
        for k in CAMERA_FIELDS | CAMERA_V2_FIELDS:
            c.setdefault(k, None)
        c.update(recording_now=True, media_sample={"clip_ref":str(c['id'])*64, "recording_started_at":stamp(now-50),
                 "check_started_at":stamp(now-10), "checked_at":stamp(now-8), "sample_offset_seconds":2,
                 "sample_seconds":2, "decoded_frames":30, "container":"raw_mkv", "zero_buffer":True,
                 "warnings":dict(timestamp=0, truncated_container=0, corrupt_video=0, missing_parameter_set=0, other=0)})
    if at is not None:
        delta=at-now
        def shift(x):
            if isinstance(x,dict):
                for k,v in x.items():
                    if k.endswith('_at') and isinstance(v,str):
                        from recovery.normal_evidence import ts
                        x[k]=stamp(ts(v)+delta)
                    else:shift(v)
            elif isinstance(x,list):
                for v in x:shift(v)
        shift(v);now=at
    return p, v, now


class RepairProofTests(unittest.TestCase):
    def setUp(self):
        self.p,self.v,self.now=fixture()

    def test_new_segments_and_new_growth_required_for_every_expected_camera(self):
        self.assertTrue(recovered(self.v,self.p,self.now-100,self.now))
        for c in self.v["cameras"]:
            old=c["media_sample"]["recording_started_at"]
            c["media_sample"]["recording_started_at"]=stamp(self.now-110)
            self.assertFalse(recovered(self.v,self.p,self.now-100,self.now))
            c["media_sample"]["recording_started_at"]=old
        self.v["cameras"][0]["growth_started_at"]=stamp(self.now-100)
        self.assertFalse(recovered(self.v,self.p,self.now-100,self.now))

    def test_old_playable_clip_fresh_decode_and_growth_are_not_recovery(self):
        for c in self.v["cameras"]:
            c["media_sample"]["recording_started_at"]=stamp(self.now-500)
        self.assertEqual(set(assess(self.v,self.p,self.now).values()), {"recording"})
        self.assertFalse(recovered(self.v,self.p,self.now-100,self.now))

    def test_clock_margin_rejects_boundary_ambiguity(self):
        self.v["cameras"][0]["media_sample"]["recording_started_at"]=stamp(self.now-99)
        self.assertFalse(recovered(self.v,self.p,self.now-100,self.now))

    def test_fault_and_unknown_are_retained_but_never_green(self):
        c=self.v["cameras"][0]
        self.v.update(measurement_started_at=stamp(self.now-40),measurement_seconds=39)
        c['growth_started_at']=stamp(self.now-35)
        c.update(growth_bytes=0,growing=False,recording_fresh=False,recording_now=False)
        validate(self.v,self.p,self.now)
        self.assertEqual(assess(self.v,self.p,self.now)[1],"stopped")
        self.assertFalse(recovered(self.v,self.p,self.now-100,self.now))
        c.update(growth_bytes=None,growing=None,growth_reason="measurement_unavailable")
        self.assertEqual(assess(self.v,self.p,self.now)[1],"unknown")

    def test_stale_replayed_future_malformed_unbound_and_incomplete_reports_rejected(self):
        variants=[]
        for k,v in [('observed_at',stamp(self.now+1)),('observed_at',stamp(self.now-181)),('cycle_id','old'),('inventory_version','old'),('private','extra')]:
            d=copy.deepcopy(self.v);d[k]=v;variants.append(d)
        d=copy.deepcopy(self.v);d['cameras'].pop();variants.append(d)
        for k,v in [('growth_bytes',True),('recording_now','true'),('growth_observed_at',stamp(self.now+2))]:
            d=copy.deepcopy(self.v);d['cameras'][0][k]=v;variants.append(d)
        for d in variants:
            with self.assertRaises((ValueError,TypeError)):validate(d,self.p,self.now)
            self.assertEqual(set(assess(d,self.p,self.now).values()),{'unknown'})

    def test_staleness_withdraws_only_technical_recording_confidence(self):
        with sqlite3.connect(':memory:') as db:
            db.execute('CREATE TABLE blue_readiness_checks(cycle_id,system_name,check_key,status,source,updated_by,updated_at)')
            for k in ['hardware_complete','camera_1_live','telegram_ready']+[f'recording_{i}_growing' for i in range(1,5)]:
                db.execute('INSERT INTO blue_readiness_checks VALUES (?,?,?,?,?,?,?)',('synthetic-cycle','sentry-ser5',k,'PASS','manual','human','old'))
            recording_checks(db,'synthetic-cycle',self.v,self.p,self.now+181)
            values=dict(db.execute('SELECT check_key,status FROM blue_readiness_checks'))
            self.assertEqual(values['camera_1_live'],'PASS')
            self.assertEqual(values['hardware_complete'],'PASS')
            self.assertTrue(all(values[f'recording_{i}_growing']=='PENDING' for i in range(1,5)))

    def test_timestamp_warnings_retained_and_corrupt_media_never_passes(self):
        counts=warning_categories('Application provided non monotonically increasing dts\ninvalid data found')
        self.assertEqual(counts['timestamp'],1);self.assertEqual(counts['corrupt_video'],1)
        self.v['cameras'][0]['media_sample']['warnings']['timestamp']=2
        self.assertTrue(recovered(self.v,self.p,self.now-100,self.now))
        self.v['cameras'][0]['media_sample']['warnings']['corrupt_video']=1
        self.assertFalse(recovered(self.v,self.p,self.now-100,self.now))

    def test_disabled_collector_does_not_read_recorder_or_contact_api(self):
        with patch('recovery.normal_collector.inventory',side_effect=AssertionError('live read')),patch('recovery.normal_collector.recording_status',side_effect=AssertionError('network')):
            self.assertEqual(measure(Path('/does-not-exist'),{'mode':'disabled'}),{'disabled':True})

    def test_continuity_rejects_missing_windows_and_other_camera_stoppage(self):
        older=fixture(self.now-120)[1]
        self.assertTrue(continuity([older,self.v],self.p,self.now-100,self.now))
        self.assertFalse(continuity([self.v],self.p,self.now-100,self.now))
        self.assertFalse(continuity([fixture(self.now-400)[1],self.v],self.p,self.now-100,self.now))
        older['cameras'][1].update(growth_bytes=0,growing=False,recording_now=False)
        self.assertFalse(continuity([older,self.v],self.p,self.now-100,self.now))

    def test_normal_transport_disabled_reads_no_key_and_makes_no_calls(self):
        from recovery.normal_transport import observe,relay
        with patch('recovery.normal_transport.measure',side_effect=AssertionError('collector')),patch('recovery.normal_transport.urllib.request.build_opener',side_effect=AssertionError('network')):
            self.assertEqual(observe({'mode':'disabled'}),{'disabled':True})
            self.assertEqual(relay({}, {'mode':'disabled'}),{'disabled':True})

    def test_normal_sender_uses_fixed_verified_account_and_signed_measurements(self):
        from recovery.normal_transport import observe
        import hashlib,hmac
        from recovery.recording_evidence import canonical
        with tempfile.TemporaryDirectory() as tmp:
            key=Path(tmp)/'synthetic-key';key.write_text('x'*32)
            p={**self.p,'report_secret_file':str(key),'disable_file':str(Path(tmp)/'DISABLED')}
            with patch('recovery.normal_transport.measure',return_value=self.v),patch('recovery.normal_transport.time.time',return_value=self.now),patch('recovery.normal_transport.subprocess.run',return_value=Mock(returncode=0,stdout='{"accepted":true}')) as sender:
                self.assertTrue(observe(p)['delivered'])
                argv=sender.call_args.args[0];envelope=json.loads(sender.call_args.kwargs['input'])
                self.assertEqual(argv[-2:],['astro@100.96.25.43','bmes-sentry-recording-report-v1'])
                self.assertEqual(envelope['signature'],hmac.new(b'x'*32,canonical(self.v).encode(),hashlib.sha256).hexdigest())

    def test_collector_oneshot_has_effective_hard_timeout_and_child_cleanup(self):
        import configparser
        unit = configparser.ConfigParser(interpolation=None)
        unit.read(Path(__file__).resolve().parents[1] / 'deploy/sentry-evidence-proposed.service')
        service = unit['Service']
        self.assertEqual(service['Type'], 'oneshot')
        self.assertEqual(service['TimeoutStartSec'], '90')
        self.assertEqual(service['TimeoutStopSec'], '2')
        self.assertEqual(service['KillMode'], 'control-group')
        self.assertNotIn('RuntimeMaxSec', service)

    def test_v3_verifier_uses_production_cycle_deadline_and_full_window(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);dbfile=root/'db';pol=root/'expected.json';pol.write_text(json.dumps(self.p))
            with sqlite3.connect(dbfile) as db:
                db.executescript('CREATE TABLE operational_state(scope,state,changed_at); CREATE TABLE blue_setup_cycles(id,system_name,cycle_id); CREATE TABLE blue_field_current(system_id,payload_json,received_at); CREATE TABLE blue_field_reports(id,system_id,payload_json);')
                db.execute('INSERT INTO operational_state VALUES (?,?,?)',('blue_moon:sentry-ser5','DEPLOYED','binding'))
                db.execute('INSERT INTO blue_setup_cycles VALUES (1,?,?)',('sentry-ser5',self.p['cycle_id']))
                db.execute('INSERT INTO blue_field_current VALUES (?,?,?)',('sentry-ser5',json.dumps(self.v),stamp(self.now)))
                for i,v in enumerate([fixture(self.now-120)[1],self.v]):db.execute('INSERT INTO blue_field_reports VALUES (?,?,?)',(i,'sentry-ser5',json.dumps(v)))
            p=policy(source_database=str(dbfile),production_state_database=str(dbfile),evidence_policy=str(pol),deployment=self.p['deployment_id'],deployment_state_changed_at='binding')
            job=dict(system='sentry-ser5',deployment=p['deployment'],basis=self.now-100,deadline=self.now+100)
            verifier=IndependentVerifier(p,lambda:self.now)
            self.assertIsNotNone(verifier.verify(job))
            self.assertIsNone(verifier.verify({**job,'deadline':self.now}))
            with sqlite3.connect(dbfile) as db:db.execute("UPDATE operational_state SET state='SETUP'")
            self.assertIsNone(verifier.verify(job))

    def test_only_sentry_only_application_events_use_owner_exception(self):
        from recovery.staged.sentry_normal_guard import owner_only_event
        pol={'normal_recording':{'mode':'observe','policy_status':'APPROVED','owner_only_window':{'approved':True,'starts_at':stamp(self.now-50),'expires_at':stamp(self.now+50),
             'deployment_state_changed_at':'binding','expected_systems':['sentry-ser5','other-test-system']}}}
        ctx={'members':[{'name':'sentry-ser5','state':'healthy'},{'name':'other-test-system','state':'healthy'}],
             'operational_state':{'systems':{'sentry-ser5':{'state':'DEPLOYED','changed_at':'binding'},'other-test-system':{'state':'DEPLOYED'}},
                                  'field_states':{'sentry-ser5':{'field_state':'field_degraded'},'other-test-system':{'field_state':'healthy'}}}}
        event=dict(group_name='blue_moon_portable',new_state='deployment_application_degraded',observed_at=stamp(self.now),context_json=json.dumps(ctx))
        self.assertTrue(owner_only_event(event,pol))
        self.assertFalse(owner_only_event({**event,'observed_at':stamp(self.now+51)},pol))
        self.assertFalse(owner_only_event({**event,'new_state':'deployment_network_outage'},pol))
        ctx['operational_state']['field_states']['other-test-system']['field_state']='field_degraded'
        self.assertFalse(owner_only_event({**event,'context_json':json.dumps(ctx)},pol))

    def test_guard_withdraws_pass_when_current_setup_cycle_changes(self):
        from recovery.staged.sentry_normal_guard import guard
        with sqlite3.connect(':memory:') as db:
            db.executescript('CREATE TABLE blue_field_current(system_id,payload_json); CREATE TABLE blue_setup_cycles(id,system_name,cycle_id,completed_at); CREATE TABLE blue_readiness_checks(cycle_id,system_name,check_key,status,source,updated_by,updated_at);')
            db.execute('INSERT INTO blue_field_current VALUES (?,?)',('sentry-ser5',json.dumps(self.v)))
            db.execute("INSERT INTO blue_setup_cycles VALUES (1,'sentry-ser5','new-cycle',NULL)")
            db.execute("INSERT INTO blue_readiness_checks VALUES ('new-cycle','sentry-ser5','recording_1_growing','PASS','manual','human','old')")
            state,*_=guard(db,'sentry-ser5',{'normal_recording':self.p},'SETUP',self.now)
            self.assertEqual(state,'field_degraded')
            self.assertEqual(db.execute('SELECT status FROM blue_readiness_checks').fetchone()[0],'PENDING')


class CameraExecutorTests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup);self.state=Path(self.t.name)/'fresh-worker'
        self.cfg=dict(mode='pilot',approval=True,system='sentry-ser5',deployment='synthetic',allowed_actions=['start_camera1_recording'],
                      repairable_faults=['manual_recording_stopped'],controller_policy='a'*64,cooldown_seconds=60,
                      one_shot=True,max_actions=1,allowance_id=str(uuid.uuid4()),allowance_expires_at=2000)
        self.job=dict(id=str(uuid.uuid4()),token=str(uuid.uuid4()),incident=str(uuid.uuid4()),kind='repair',system='sentry-ser5',
                      deployment='synthetic',action='start_camera1_recording',component='camera1',fault='manual_recording_stopped',
                      policy='a'*64,started=1000,expires=1015,deadline=1800)
        self.api=Mock(side_effect=[{'objectList':[dict(id=1,typeID=2,data=dict(online=True,recording=False,recordMode=2))]}, {'status':'ok'}])
        self.shell=Mock(side_effect=AssertionError('no shell'))

    def call(self,job=None,cfg=None,now=1001):
        return execute(job or self.job,cfg or self.cfg,self.state,runner=self.shell,clock=lambda:now,api=self.api)

    def test_one_fixed_camera_action_durable_duplicate_and_global_allowance(self):
        first=self.call();self.assertEqual(first['outcome'],'success');self.assertTrue(first['action_attempted'])
        self.assertEqual(self.call(),first);self.assertEqual([v.args[0] for v in self.api.call_args_list],['status','start'])
        later={**self.job,'id':str(uuid.uuid4()),'started':1200,'expires':1215}
        self.assertEqual(self.call(later,now=1201)['outcome'],'unknown');self.assertEqual(self.api.call_count,2)

    def test_remote_timeout_consumes_allowance_and_never_retries(self):
        self.api.side_effect=TimeoutError()
        self.assertEqual(self.call()['outcome'],'unknown')
        self.assertEqual(self.call()['outcome'],'unknown');self.assertEqual(self.api.call_count,1)

    def test_self_recovery_aborts_action_and_retains_cause(self):
        self.api.side_effect=[{'objectList':[dict(id=1,typeID=2,data=dict(online=True,recording=True,recordMode=2))]}]
        reply=self.call();self.assertEqual(reply['outcome'],'failed');self.assertFalse(reply['action_attempted'])
        self.assertEqual(self.api.call_count,1)

    def test_disable_cancel_scope_and_expiry_do_not_contact_recorder(self):
        for cfg in [{**self.cfg,'mode':'disabled'},{**self.cfg,'repairs_paused':True},{**self.cfg,'allowance_expires_at':1000}]:self.call(cfg=cfg)
        for job in [{**self.job,'component':'camera2'},{**self.job,'action':'shell'},{**self.job,'expires':1000}]:self.call(job)
        self.api.assert_not_called();self.assertFalse(self.state.exists())

    def test_cancel_between_status_and_start_prevents_mutation(self):
        def status(command):
            (self.state/'PAUSE_REPAIRS').touch()
            return {'objectList':[dict(id=1,typeID=2,data=dict(online=True,recording=False,recordMode=2))]}
        self.api.side_effect=status
        self.assertEqual(self.call()['outcome'],'unknown');self.assertEqual(self.api.call_count,1)


if __name__=='__main__':unittest.main()
