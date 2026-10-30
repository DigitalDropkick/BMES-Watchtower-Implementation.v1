"""Synthetic authenticated preflight and committed-state agreement, no hosts."""
import hashlib
import json
from pathlib import Path
import sqlite3
import unittest
import uuid

from recovery import argus_normal_transport as transport
from recovery.staged import argus_normal_guard as normal
from recovery.tests import test_argus_normal_guard as fixture
from recovery.tests.test_boot_inventory import BOOT


class ArgusNormalPreflightTests(unittest.TestCase):
    def setUp(self):
        self.fixture=fixture.ArgusNormalReceiverTests();self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.request={'system_id':normal.SYSTEM,'contract':normal.PREFLIGHT_CONTRACT,'request_id':str(uuid.uuid4())}

    def test_actual_handler_preflight_is_authenticated_read_only_and_binds_actual_policy(self):
        before=hashlib.sha256(self.fixture.module.DB_PATH.read_bytes()).hexdigest()
        status,result=self.fixture.post(self.request,now=BOOT+10.1234567)
        self.assertEqual(status,200);self.assertTrue(result['ready'])
        self.assertIsNone(result['state_ack'])
        self.assertEqual(result['received_at_unix'],BOOT+10.1234567)
        self.assertEqual(result['request_id'],self.request['request_id'])
        self.assertEqual(result['policy_sha256'],normal.core.digest(self.fixture.p))
        self.assertEqual(result['receiver_source_sha256'],hashlib.sha256(Path(normal.__file__).read_bytes()).hexdigest())
        self.assertEqual(before,hashlib.sha256(self.fixture.module.DB_PATH.read_bytes()).hexdigest())
        self.assertEqual(self.fixture.post(self.request,now=BOOT+11,signature='forged')[0],401)
        self.assertEqual(before,hashlib.sha256(self.fixture.module.DB_PATH.read_bytes()).hexdigest())
        accepted=transport.checked_receipt(self.request,result,status)
        self.assertTrue(accepted['ready'])
        with self.assertRaises(ValueError):transport.checked_receipt({**self.request,'request_id':str(uuid.uuid4())},result,status)

    def test_disabled_and_state_drift_preflight_never_claim_ready_or_write_report(self):
        self.fixture.p['mode']='disabled'
        status,result=self.fixture.post(self.request,now=BOOT+10)
        self.assertEqual(status,200);self.assertFalse(result['ready'])
        self.fixture.p['mode']='observe'
        with sqlite3.connect(self.fixture.module.DB_PATH) as db:
            db.execute("UPDATE operational_state SET state='TRANSIT'")
        status,result=self.fixture.post(self.request,now=BOOT+11)
        self.assertEqual(status,200);self.assertFalse(result['ready'])
        with sqlite3.connect(self.fixture.module.DB_PATH) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM argus_normal_audit').fetchone()[0],0)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM blue_field_reports').fetchone()[0],0)

    def test_receipt_committed_state_matches_only_after_correlated_acceptance(self):
        state=roster_boot=None
        for kind,end,sequence in [('boot_roster',40,1),('boot_roster',345,2),('recording',400,3)]:
            payload=fixture.wrap(self.fixture.p,kind,end,sequence)
            status,receipt=self.fixture.post(payload)
            self.assertEqual(status,202)
            validated=transport.checked_receipt(payload,receipt,status)
            result,_,roster_boot=normal.advance_trusted(self.fixture.p,state,roster_boot,payload,validated['received_at_unix'])
            state=result['state']
            self.assertEqual(validated['state_ack'],normal.state_ack(state,roster_boot))
            with sqlite3.connect(self.fixture.module.DB_PATH) as db:
                persisted=json.loads(normal._row(db)['state_json'])
                self.assertEqual(persisted,state)
        status,preflight=self.fixture.post(self.request,now=BOOT+401)
        self.assertEqual(preflight['state_ack'],normal.state_ack(state,roster_boot))
        self.assertIsNotNone(preflight['state_ack']['baseline_sha256'])

    def test_changed_or_missing_ack_cannot_be_accepted_by_sender(self):
        payload=fixture.wrap(self.fixture.p,'boot_roster',40,1)
        status,receipt=self.fixture.post(payload)
        for change in ({'state_ack':None},{'state_ack':{**receipt['state_ack'],'last_sequence':2}},
                       {'state_ack':{**receipt['state_ack'],'last_received_at':BOOT+1}}):
            with self.assertRaises(ValueError):transport.checked_receipt(payload,{**receipt,**change},status)


if __name__=='__main__':unittest.main()
