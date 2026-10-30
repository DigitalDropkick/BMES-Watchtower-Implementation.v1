"""Synthetic finite closure/expiry and transaction-snapshot preflight checks."""
import json
import sqlite3
import unittest
import uuid
from unittest import mock

from recovery import argus_normal_transport as transport
from recovery.staged import argus_normal_guard as normal
from recovery.tests import test_argus_normal_guard as fixture
from recovery.tests.test_boot_inventory import BOOT


class FiniteLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.fixture=fixture.ArgusNormalReceiverTests();self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.fixture.p.update(observation_issued_at=BOOT,observation_expires_at=BOOT+900)
        self.request={'system_id':normal.SYSTEM,'contract':normal.CLOSE_CONTRACT,'request_id':str(uuid.uuid4()),
                      'observation_deployment_id':self.fixture.p['observation_deployment_id']}
        self.preflight={'system_id':normal.SYSTEM,'contract':normal.PREFLIGHT_CONTRACT,'request_id':str(uuid.uuid4())}

    def establish(self):
        for kind,end,seq in [('boot_roster',40,1),('boot_roster',345,2),('recording',400,3)]:
            self.assertEqual(self.fixture.post(fixture.wrap(self.fixture.p,kind,end,seq))[0],202)

    def test_close_is_durable_scope_bound_and_never_reopens_on_new_process_or_repeat(self):
        self.establish()
        status,receipt=self.fixture.post(self.request,now=BOOT+410)
        self.assertEqual(status,200);self.assertTrue(receipt['closed'])
        self.assertTrue(transport.checked_receipt(self.request,receipt,status)['closed'])
        status,second=self.fixture.post({**self.request,'request_id':str(uuid.uuid4())},now=BOOT+420)
        self.assertEqual(second['closed_epoch'],BOOT+410)
        self.assertEqual(self.fixture.post(fixture.wrap(self.fixture.p,'recording',430,4))[0],400)
        with sqlite3.connect(self.fixture.module.DB_PATH) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM argus_normal_closures').fetchone()[0],1)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM blue_field_reports').fetchone()[0],3)
            self.assertEqual(normal.guard(db,normal.SYSTEM,self.fixture.policy,BOOT+431)[0],'unknown')
        self.assertFalse(self.fixture.post(self.preflight,now=BOOT+432)[1]['ready'])

    def test_close_receipt_rejects_negative_future_or_clock_reversal(self):
        status,receipt=self.fixture.post(self.request,now=BOOT+410)
        for epoch in (-1,BOOT+411):
            with self.assertRaisesRegex(ValueError,'invalid_close_receipt'):
                transport.checked_receipt(self.request,{**receipt,'closed_epoch':epoch,'closed_at':normal.stamp(epoch)},status)
        status,repeated=self.fixture.post(self.request,now=BOOT+409)
        with self.assertRaisesRegex(ValueError,'invalid_close_receipt'):
            transport.checked_receipt(self.request,repeated,status)

    def test_different_observation_ordinary_policy_and_forged_close_cannot_revoke(self):
        self.establish()
        self.assertEqual(self.fixture.post({**self.request,'observation_deployment_id':str(uuid.uuid4())},now=BOOT+410)[0],400)
        self.assertEqual(self.fixture.post(self.request,now=BOOT+411,signature='forged')[0],401)
        self.fixture.p.update(observation_issued_at=None,observation_expires_at=None)
        self.assertEqual(self.fixture.post(self.request,now=BOOT+412)[0],400)
        with sqlite3.connect(self.fixture.module.DB_PATH) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM argus_normal_closures').fetchone()[0],0)

    def test_expiry_withdraws_without_any_model_agent_or_new_report(self):
        self.establish()
        # A later accepted report is fresh at expiry, so only the independent
        # immutable finite-window gate can withdraw this confidence.
        self.assertEqual(self.fixture.post(fixture.wrap(self.fixture.p,'recording',890,4))[0],202)
        with sqlite3.connect(self.fixture.module.DB_PATH) as db:
            self.assertEqual(normal.guard(db,normal.SYSTEM,self.fixture.policy,BOOT+891)[0],'healthy')
            self.assertEqual(normal.guard(db,normal.SYSTEM,self.fixture.policy,BOOT+901)[0],'unknown')
        self.assertFalse(self.fixture.post(self.preflight,now=BOOT+901)[1]['ready'])
        # Close remains permitted after expiry and operational drift: it only
        # reduces the same authority and does not require a healthy agent.
        with sqlite3.connect(self.fixture.module.DB_PATH) as db:db.execute("UPDATE operational_state SET state='TRANSIT'")
        self.assertEqual(self.fixture.post(self.request,now=BOOT+902)[0],200)

    def test_close_survives_corrupt_state_and_preserves_report_history(self):
        self.establish()
        with sqlite3.connect(self.fixture.module.DB_PATH) as db:db.execute("UPDATE argus_normal_state SET state_json='bad-json'")
        self.assertEqual(self.fixture.post(self.request,now=BOOT+410)[0],200)
        with sqlite3.connect(self.fixture.module.DB_PATH) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM blue_field_reports').fetchone()[0],3)
            self.assertEqual(normal.guard(db,normal.SYSTEM,self.fixture.policy,BOOT+411)[0],'unknown')

    def test_preflight_query_only_single_snapshot_and_expiry_evaluation_have_no_writes(self):
        self.establish();queries=[]
        def connection():
            db=sqlite3.connect(self.fixture.module.DB_PATH);db.set_trace_callback(queries.append);return db
        before=self.fixture.module.DB_PATH.read_bytes()
        with mock.patch.object(normal.time,'time',return_value=BOOT+581):
            result=normal.preflight_reply(self.preflight,self.fixture.policy,connection)
        self.assertTrue(result['ready']);self.assertEqual(result['evaluation']['field_state'],'report_stale')
        self.assertTrue(all(v=='unknown' for v in result['evaluation']['view_states'].values()))
        self.assertEqual(before,self.fixture.module.DB_PATH.read_bytes())
        self.assertEqual(queries[:2],['PRAGMA query_only=ON','BEGIN'])
        self.assertEqual(queries[-1],'ROLLBACK')
        self.assertFalse(any(q.startswith(('INSERT','UPDATE','DELETE')) for q in queries))


if __name__=='__main__':unittest.main()
