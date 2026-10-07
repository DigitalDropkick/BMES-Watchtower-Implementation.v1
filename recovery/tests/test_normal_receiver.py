"""Apply the exact proposed receiver patch to a source-derived isolated handler."""
import hashlib
import hmac
import io
import json
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import time
import unittest
from unittest.mock import patch

import test_receiver_compatibility as legacy_tests
from test_repair_preparation import fixture
from bridge.vendor import blue_field_evidence
from recovery.adapters import WatchtowerSource, IndependentVerifier, ts_order
from recovery.normal_evidence import ts, assess, recovered
from recovery.recording_evidence import stamp
from test_core import policy

ROOT=Path(__file__).resolve().parents[2]


class NormalReceiverTests(unittest.TestCase):
    def setUp(self):
        self.legacy=legacy_tests.ReceiverCompatibilityTests();self.legacy.setUp();self.addCleanup(self.legacy.doCleanups)
        self.module=self.legacy.receiver('legacy_receiver')
        self.p,self.v,self.now=fixture(int(time.time()))
        self.p.update(mode='observe',policy_status='APPROVED')
        target=self.legacy.root/'field_report_receiver.py'
        target.write_text('class Patched:\n'+(ROOT/'recovery/tests/fixtures/normal_receiver_method.txt').read_text())
        result=subprocess.run(['patch','--batch','--fuzz=0',str(target),str(ROOT/'recovery/staged/sentry-normal-receiver.patch')],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        exec(compile(target.read_text(),str(target),'exec'),self.module.__dict__)
        self.module.Handler.do_POST=self.module.Patched.do_POST

    def post(self,payload=None,signature=None):
        payload=self.v if payload is None else payload;body=json.dumps(payload).encode()
        h=object.__new__(self.module.Handler);h.path='/field/report';h.rfile=io.BytesIO(body)
        h.headers={'X-DDK-System':'sentry-ser5','Content-Length':str(len(body)),
                   'X-DDK-Signature':signature or hmac.new(self.legacy.secret,body,hashlib.sha256).hexdigest()}
        replies=[];h.reply=lambda s,p:replies.append((s,p))
        with patch.object(blue_field_evidence,'load_policy',return_value={'normal_recording':self.p}):h.do_POST()
        return replies[0]

    def test_full_normal_payload_survives_authenticated_existing_path(self):
        self.assertEqual(self.post()[0],202)
        self.assertEqual(json.loads(self.legacy.saved(self.module)[0]),self.v)
        self.assertEqual(self.post()[0],409)
        self.assertEqual(self.post(signature='forged')[0],401)

    def test_negative_reports_arrive_without_becoming_healthy(self):
        self.v['cameras'][0].update(recording_now=False,growth_bytes=0,growing=False,recording_fresh=False)
        status,response=self.post();self.assertEqual(status,202);self.assertEqual(response['status'],'degraded')

    def test_fractional_arrival_reaches_verifier_without_rounding_or_future_tolerance(self):
        self.p,self.v,self.now=fixture(int(time.time())+.25)
        observed=ts(self.v['observed_at']); arrival=observed+.125
        with patch('recovery.staged.sentry_normal_guard.time.time',return_value=arrival):
            self.assertEqual(self.post()[0],202)
            self.assertEqual(self.post()[0],409)
            self.assertEqual(self.post({**self.v,'observed_at':stamp(arrival+.01)})[0],400)
        saved=self.legacy.saved(self.module)
        self.assertEqual(ts(saved[2]),arrival)
        self.assertTrue(ts_order(observed-10,saved[1],saved[2],arrival+.1))
        with sqlite3.connect(self.module.DB_PATH) as db:
            db.executescript('CREATE TABLE operational_state(scope,state,changed_at); CREATE TABLE blue_setup_cycles(id,system_name,cycle_id);')
            db.execute('INSERT INTO operational_state VALUES (?,?,?)',('blue_moon:sentry-ser5','DEPLOYED','binding'))
            db.execute('INSERT INTO blue_setup_cycles VALUES (1,?,?)',('sentry-ser5',self.p['cycle_id']))
        pol=self.legacy.root/'policy.json';pol.write_text(json.dumps(self.p))
        p=policy(source_database=str(self.module.DB_PATH),production_state_database=str(self.module.DB_PATH),
                 evidence_policy=str(pol),deployment=self.p['deployment_id'],deployment_state_changed_at='binding')
        proof=IndependentVerifier(p,lambda:arrival+.1).verify(dict(system='sentry-ser5',deployment=p['deployment'],basis=observed-10),diagnostic=True)
        self.assertIsNotNone(proof)

    def test_optional_old_media_is_retained_but_cannot_make_positive_recording_proof(self):
        c=self.v['cameras'][0];c['media_sample']['recording_started_at']=stamp(self.now-3600)
        c['media_sample']['warnings']['timestamp']=3
        self.assertEqual(self.post()[0],202)
        self.assertEqual(assess(self.v,self.p,self.now)[1],'unknown')
        self.assertEqual(assess(self.v,self.p,self.now)[2],'recording')
        self.assertFalse(recovered(self.v,self.p,self.now-100,self.now))
        saved=json.loads(self.legacy.saved(self.module)[0])
        self.assertEqual(saved['cameras'][0]['media_sample'],c['media_sample'])

    def test_schema_future_cycle_and_disabled_fail_closed(self):
        self.assertEqual(self.post(['malformed'])[0],400)
        self.assertEqual(self.post({**self.v,'cycle_id':'old'})[0],400)
        self.assertEqual(self.post({**self.v,'observed_at':stamp(self.now+10)})[0],400)
        self.assertEqual(self.post({**self.v,'private':'extra'})[0],400)
        self.p['mode']='disabled';self.assertEqual(self.post()[0],403)
        self.assertIsNone(self.legacy.saved(self.module))

    def test_two_persistent_fault_windows_reach_read_only_controller_source(self):
        previous=fixture(self.now-60)[1]
        for v in [previous,self.v]:
            at=__import__('datetime').datetime.fromisoformat(v['observed_at']).timestamp()+1
            v.update(measurement_started_at=stamp(at-62),measurement_seconds=61)
            c=v['cameras'][0];c.update(growth_started_at=stamp(at-61),growth_observed_at=stamp(at-31),growth_bytes=0,growing=False,recording_now=False,recording_fresh=False)
            c['media_sample']['recording_started_at']=stamp(at-3600)
        self.assertEqual(self.post(previous)[0],202);self.assertEqual(self.post()[0],202)
        dbfile=self.module.DB_PATH
        with sqlite3.connect(dbfile) as db:
            db.executescript('CREATE TABLE operational_state(scope,state,changed_at); CREATE TABLE blue_setup_cycles(id,system_name,cycle_id);')
            db.execute('INSERT INTO operational_state VALUES (?,?,?)',('blue_moon:sentry-ser5','DEPLOYED','binding'))
            db.execute('INSERT INTO blue_setup_cycles VALUES (1,?,?)',('sentry-ser5',self.p['cycle_id']))
        pol=self.legacy.root/'policy.json';pol.write_text(json.dumps(self.p))
        p=policy(source_database=str(dbfile),evidence_policy=str(pol),deployment=self.p['deployment_id'],deployment_state_changed_at='binding')
        before=hashlib.sha256(dbfile.read_bytes()).hexdigest()
        with patch('recovery.adapters.time.time',return_value=self.now):events=WatchtowerSource(p).events()
        self.assertEqual(len(events),1);self.assertEqual(events[0]['fault'],'manual_recording_stopped')
        self.assertEqual(events[0]['component'],'camera1');self.assertEqual(events[0]['detected_at'],self.now-121)
        self.assertEqual(before,hashlib.sha256(dbfile.read_bytes()).hexdigest())
