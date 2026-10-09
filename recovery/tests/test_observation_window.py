"""Isolated lifecycle regressions; synthetic state, no production credentials/I/O."""
import json
import os
from pathlib import Path
import signal
import sqlite3
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from recovery import observation_window as win
from recovery import normal_transport
from recovery.normal_evidence import assess
from recovery.staged import sentry_normal_guard
from test_repair_preparation import fixture
import test_normal_receiver as receiver_tests


class WindowTests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup)
        self.d=Path(self.t.name);(self.d/'runtime').mkdir()
        self.now=time.time();self.mono=time.monotonic()
        self.p,self.payload,_=fixture(self.now)
        self.p.update(observation_window=str(self.d/'WINDOW.json'),disable_file=str(self.d/'DISABLED'))
        self.db=self.d/'test.db'
        with sqlite3.connect(self.db) as c:
            c.executescript('CREATE TABLE operational_state(scope,state,changed_at);CREATE TABLE blue_setup_cycles(id,system_name,cycle_id,completed_at);')
            c.execute('INSERT INTO operational_state VALUES (?,?,?)',('blue_moon:sentry-ser5','SETUP','same'))
            c.execute('INSERT INTO blue_setup_cycles VALUES (1,?,?,NULL)',('sentry-ser5',self.p['cycle_id']))
        self.w=dict(window_id=self.p['deployment_id'],cycle_id=self.p['cycle_id'],state_changed_at='same',
                    role='watchtower',start_epoch=self.now-1,deadline_epoch=self.now+120,
                    task_deadline_epoch=self.now+1800,database=str(self.db))
        win.claim(self.d,self.w,now=self.now,monotonic=self.mono)
        win.write_new(self.d/'CLEANUP.json',{'policies':[],'files':{},'lines':{}},0o600)

    def test_durable_claim_cannot_restart_or_reset_old_closed_state(self):
        original=(self.d/'WINDOW.json').read_bytes()
        win.close(self.d,'first')
        with self.assertRaises(FileExistsError):win.claim(self.d,self.w)
        self.assertEqual((self.d/'WINDOW.json').read_bytes(),original)
        with self.assertRaises(ValueError):win.check(self.p)

    def test_deadline_never_replenished_by_new_process(self):
        self.assertIsNotNone(win.check(self.p))
        with self.assertRaises(ValueError):win.check(self.p,now=self.w['deadline_epoch'])
        with self.assertRaises(ValueError):win.check(self.p,now=self.now)
        self.assertTrue((self.d/'runtime/CLOSE_REQUEST.json').exists())

    def test_boot_change_and_monotonic_expiry_fail_closed(self):
        with self.assertRaises(ValueError):win.check(self.p,boot='new-boot')
        self.assertTrue((self.d/'runtime/CLOSE_REQUEST.json').exists())
        (self.d/'runtime/CLOSE_REQUEST.json').unlink()
        with self.assertRaises(ValueError):win.check(self.p,monotonic=self.mono+121,now=self.now)

    def test_collection_refuses_insufficient_cleanup_time(self):
        with self.assertRaises(ValueError):win.check(self.p,reserve=121)

    def test_current_state_and_cycle_are_authoritative(self):
        for sql in ["UPDATE operational_state SET state='DEPLOYED'", "UPDATE blue_setup_cycles SET cycle_id='other'", "UPDATE blue_setup_cycles SET completed_at='done'"]:
            with sqlite3.connect(self.db) as c:
                c.execute(sql)
            with self.assertRaises(ValueError):win.check(self.p)
            with sqlite3.connect(self.db) as c:
                c.execute("UPDATE operational_state SET state='SETUP'");c.execute('UPDATE blue_setup_cycles SET cycle_id=?,completed_at=NULL',(self.p['cycle_id'],))
            (self.d/'runtime/CLOSE_REQUEST.json').unlink()

    def test_unavailable_state_is_unknown_and_requests_close(self):
        self.db.unlink()
        self.assertEqual(set(assess(self.payload,self.p,self.now).values()),{'unknown'})
        self.assertTrue((self.d/'runtime/CLOSE_REQUEST.json').exists())

    def test_transaction_check_sees_drift_before_admission(self):
        with sqlite3.connect(self.db) as c:
            c.execute('BEGIN IMMEDIATE');c.execute("UPDATE operational_state SET state='DEPLOYED'")
            with self.assertRaises(ValueError):win.check(self.p,conn=c)
            c.rollback()

    def test_optional_window_free_policies_keep_original_behavior(self):
        p=dict(self.p);p.pop('observation_window')
        self.assertIsNone(win.check(p))
        self.assertEqual(set(assess(self.payload,p,self.now).values()),{'recording'})

    def test_close_idempotent_preserves_first_event_and_unrelated_grants(self):
        secret=self.d/'synthetic-secret';secret.write_text('fixture only')
        auth=self.d/'authorized_keys';auth.write_text('existing\nwindow-grant\nlater\n')
        policy=self.d/'policy.json';policy.write_text(json.dumps(self.p))
        win.replace_json(self.d/'CLEANUP.json',{'files':{str(secret):win.digest(secret)},'lines':{str(auth):'window-grant\n'},'policies':[str(policy)]})
        win.close(self.d,'deadline');first=(self.d/'CLOSED.json').read_bytes()
        win.close(self.d,'repeat')
        self.assertEqual(first,(self.d/'CLOSED.json').read_bytes())
        self.assertEqual(auth.read_text(),'existing\nlater\n')
        self.assertFalse(secret.exists());self.assertEqual(json.loads(policy.read_bytes())['mode'],'disabled')
        self.assertEqual(len((self.d/'CLEANUP-ATTEMPTS.jsonl').read_text().splitlines()),2)

    def test_changed_credential_is_retained_and_cleanup_failure_audited(self):
        secret=self.d/'secret';secret.write_text('one')
        win.replace_json(self.d/'CLEANUP.json',{'files':{str(secret):win.digest(secret)}})
        secret.write_text('newer-unrelated')
        with self.assertRaises(ValueError):win.close(self.d,'close')
        self.assertTrue((self.d/'DISABLED').exists());self.assertEqual(secret.read_text(),'newer-unrelated')
        self.assertTrue(json.loads((self.d/'CLEANUP-ATTEMPTS.jsonl').read_text())['errors'])

    def test_shutdown_survives_lost_orchestrator(self):
        w=json.loads((self.d/'WINDOW.json').read_bytes());w['deadline_epoch']=self.now+10
        win.replace_json(self.d/'WINDOW.json',w)
        win.watchdog(self.d)
        self.assertTrue((self.d/'CLOSED.json').exists())

    def test_hung_child_has_external_process_bound(self):
        result=win.bounded_run([sys.executable,'-c','import time;time.sleep(20)'],limit=.1)
        self.assertEqual(result[3],'collector_timeout');self.assertLess(result[4],4)
        self.assertNotEqual(result[0],0)

    def test_load_stop_terminates_process_and_records_reason(self):
        result=win.bounded_run([sys.executable,'-c','import time;time.sleep(20)'],health=lambda:False)
        self.assertEqual(result[3],'load_or_window_stop');self.assertLess(result[4],4)

    def test_external_timeout_cannot_leave_orphan_decoder(self):
        marker=self.d/'child-survived'
        child='import time,pathlib;time.sleep(1);pathlib.Path('+repr(str(marker))+').touch()'
        parent='import subprocess,sys,time;subprocess.Popen([sys.executable,"-c",'+repr(child)+']);time.sleep(20)'
        result=win.bounded_run(['/usr/bin/timeout','--foreground','--kill-after=.2s','.2s',sys.executable,'-c',parent])
        self.assertEqual(result[0],124)
        time.sleep(1.1);self.assertFalse(marker.exists())

    def test_interrupted_provision_removes_only_reserved_window_files(self):
        secret=self.d/'reserved';secret.write_text('partial fixture')
        win.replace_json(self.d/'CLEANUP.json',{'files':{str(secret):None}})
        self.assertTrue(win.close(self.d,'interrupted_provision')['credentials_absent'])

    def test_remote_preflight_failure_prevents_measurement(self):
        with patch.object(normal_transport,'measure',side_effect=AssertionError('must not collect')),patch('recovery.observation_window.preflight_remote',side_effect=ValueError('unavailable')):
            with self.assertRaises(ValueError):normal_transport.observe(self.p)

    def test_expired_relay_performs_no_http(self):
        (self.d/'DISABLED').touch()
        with patch.object(normal_transport.urllib.request,'build_opener',side_effect=AssertionError('must not send')):
            self.assertEqual(normal_transport.relay({},self.p),{'disabled':True})


class WindowReceiverTests(receiver_tests.NormalReceiverTests):
    def bind(self):
        self.window=WindowTests();self.window.setUp();self.addCleanup(self.window.doCleanups)
        self.p.update(observation_window=self.window.p['observation_window'],disable_file=self.window.p['disable_file'])
        w=json.loads((self.window.d/'WINDOW.json').read_bytes())
        w.update(database=str(self.module.DB_PATH),cycle_id=self.p['cycle_id'],window_id=self.p['deployment_id'])
        win.replace_json(self.window.d/'WINDOW.json',w)
        with sqlite3.connect(self.module.DB_PATH) as c:
            c.executescript('CREATE TABLE operational_state(scope,state,changed_at); CREATE TABLE blue_setup_cycles(id,system_name,cycle_id,completed_at);')
            c.execute('INSERT INTO operational_state VALUES (?,?,?)',('blue_moon:sentry-ser5','SETUP','same'))
            c.execute('INSERT INTO blue_setup_cycles VALUES (1,?,?,NULL)',('sentry-ser5',self.p['cycle_id']))

    def test_actual_receiver_accepts_bound_window_then_rejects_drift(self):
        self.bind();self.assertEqual(self.post()[0],202)
        with sqlite3.connect(self.module.DB_PATH) as c:c.execute("UPDATE operational_state SET state='DEPLOYED'")
        self.assertEqual(self.post()[0],400)
        self.assertTrue((self.window.d/'runtime/CLOSE_REQUEST.json').exists())

    def test_actual_receiver_rechecks_inside_write_transaction(self):
        self.bind();original=sentry_normal_guard.reject_regression
        def drift(conn,payload,policy):
            conn.execute("UPDATE operational_state SET state='DEPLOYED'")
            return original(conn,payload,policy)
        with patch.object(sentry_normal_guard,'reject_regression',side_effect=drift):
            self.assertEqual(self.post()[0],409)
        self.assertIsNone(self.legacy.saved(self.module))
