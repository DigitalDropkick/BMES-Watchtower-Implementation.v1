"""Synthetic fixed-action worker/transport/controller integration. No live I/O."""
import json
from pathlib import Path
import tempfile
import unittest
import uuid
from unittest.mock import Mock, patch

from recovery.adapters import SSHWorker, run_job
from recovery.core import Engine
from recovery.pilot_messages import render
from recovery.repair_receipt import ACTION, RepairResult, validate
from recovery.worker import execute
from test_core import policy, make_event


class ReceiptTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.now=1000.
        self.allowance=str(uuid.uuid4())
        self.p=policy(default_action=ACTION,allowed_actions=[ACTION],repairable_faults=['manual_recording_stopped'],
                      worker_allowance_id=self.allowance,max_actions=1)
        self.e=Engine(self.root/'controller',self.p,lambda:self.now)
        self.ident=self.e.ingest(make_event(fault='manual_recording_stopped'))
        self.cfg=dict(mode='pilot',approval=True,system='sentry-ser5',deployment=self.p['deployment'],
                      controller_policy=self.p.digest,allowed_actions=[ACTION],repairable_faults=['manual_recording_stopped'],
                      max_actions=1,one_shot=True,allowance_id=self.allowance,allowance_expires_at=1200,cooldown_seconds=60)

    def worker(self,job,recording=False,start=None):
        responses=[{'objectList':[dict(id=1,typeID=2,data=dict(online=True,recording=recording,recordMode=2))]},
                   {'status':'ok'} if start is None else start]
        self.api=Mock(side_effect=responses)
        return execute(job,self.cfg,self.root/'worker',api=self.api,clock=lambda:self.now+.25)

    def verify(self):
        self.now+=2;job=self.e.claim('verify');self.assertIsNotNone(job)
        self.e.complete(job,'success',dict(system='sentry-ser5',deployment=self.p['deployment'],independent=True,
                                         healthy=True,observed_at=self.now,digest='a'*64))
        return self.e.status()['pilot_outcomes'][0]

    def test_full_worker_receipt_reaches_durable_controller_and_survives_restart(self):
        def run(job):
            value=self.worker(job);self.now+=1
            return RepairResult(value['outcome'],value)
        self.assertTrue(run_job(self.e,'repair',Mock(execute=run)))
        saved=self.e.status()['repair_receipts'][0]
        self.assertEqual(saved['accepted'],1)
        value=json.loads(saved['payload']);self.assertTrue(value['action_attempted'])
        self.assertEqual(value['allowance_id'],self.allowance)
        self.assertEqual(value['reason'],'api_accepted')
        self.assertEqual(self.e.status()['pilot_outcomes'][0]['outcome'],'PENDING')
        self.assertEqual(self.verify()['outcome'],'PASS')
        resumed=Engine(self.root/'controller',self.p,lambda:self.now)
        self.assertEqual(resumed.status()['pilot_outcomes'],self.e.status()['pilot_outcomes'])
        notice=self.e.claim_notification();self.assertEqual(notice['pilot_outcome']['outcome'],'PASS')
        self.assertIn('repair pilot PASS',render(notice))

    def test_self_recovery_is_recording_verified_but_not_demonstrated(self):
        job=self.e.claim('repair');value=self.worker(job,recording=True);self.now+=1
        self.e.complete(job,'failed',worker_receipt=value)
        result=self.verify()
        self.assertTrue(result['recording_verified']);self.assertEqual(result['outcome'],'NOT_DEMONSTRATED')
        self.assertEqual(result['reason'],'action_not_attempted');self.assertEqual(self.api.call_count,1)
        self.assertIn('NOT DEMONSTRATED',render(self.e.claim_notification()))

    def test_controller_preflight_skip_is_not_demonstrated(self):
        run_job(self.e,'repair',Mock(execute=Mock(return_value=RepairResult('failed',not_dispatched=True))))
        self.assertEqual(self.verify()['outcome'],'NOT_DEMONSTRATED')
        self.assertFalse(self.e.status()['repair_receipts'])

    def test_unstructured_success_and_malformed_receipts_cannot_claim_repair(self):
        job=self.e.claim('repair');value=self.worker(job)
        for change in [{'token':str(uuid.uuid4())},{'allowance_id':str(uuid.uuid4())},{'action_attempted':False},
                       {'action_started_at':float('inf')},{'reason':'arbitrary result'},{'private':'extra'}]:
            with self.assertRaises(ValueError):validate({**value,**change},job,self.allowance)
        self.now+=1;self.e.complete(job,'success')
        self.assertEqual(self.e.status()['pilot_outcomes'][0]['outcome'],'UNKNOWN')
        self.assertIsNone(self.e.claim('verify'));self.assertIsNone(self.e.claim('repair'))

    def test_unknown_api_result_and_duplicate_preserve_attempt_and_never_retry(self):
        job=self.e.claim('repair');value=self.worker(job,start=TimeoutError())
        self.assertEqual(value['outcome'],'unknown');self.assertTrue(value['action_attempted'])
        self.assertIsNone(value['action_finished_at'])
        self.assertEqual(execute(job,self.cfg,self.root/'worker',api=Mock(side_effect=AssertionError('retry')),
                                 clock=lambda:self.now+.5),value)
        self.now+=1;self.e.complete(job,'unknown',worker_receipt=value)
        self.assertEqual(self.e.status()['pilot_outcomes'][0]['outcome'],'UNKNOWN')
        self.assertIsNone(self.e.claim('repair'));self.assertIsNone(self.e.claim('verify'))

    def test_late_receipt_is_retained_without_promoting_expired_or_cancelled_pilot(self):
        job=self.e.claim('repair');value=self.worker(job)
        self.now=job['expires']+1;self.e.sweep()
        self.assertFalse(self.e.complete(job,'success',worker_receipt=value))
        self.assertEqual(self.e.status()['repair_receipts'][0]['accepted'],0)
        self.assertNotEqual(self.e.status()['pilot_outcomes'][0]['outcome'],'PASS')
        self.e.cancel(self.ident,'operator')
        self.assertEqual(self.e.status()['pilot_outcomes'][0]['outcome'],'CANCELLED')
        self.assertFalse(self.e.complete(job,'success',worker_receipt=value))

    def test_absolute_deadline_retains_unknown_execution_and_never_becomes_pass(self):
        job=self.e.claim('repair');value=self.worker(job)
        self.now=job['deadline']+1;self.e.sweep()
        self.assertEqual(self.e.status()['pilot_outcomes'][0]['outcome'],'UNKNOWN')
        self.assertFalse(self.e.complete(job,'success',worker_receipt=value))
        self.assertEqual(self.e.status()['repair_receipts'][0]['accepted'],0)
        self.assertEqual(self.e.status()['pilot_outcomes'][0]['outcome'],'UNKNOWN')

    def test_ssh_adapter_preserves_valid_receipt_and_rejects_correlation_failures(self):
        job=self.e.claim('repair');value=self.worker(job)
        approval={k:True for k in ['policy','maintenance_window','worker','recording_inventory','notification_recipients',
                                  'notification_delivery','adapter_contract','diagnostic_contract']}
        p=policy(**{**self.p.data,'mode':'pilot','policy_status':'APPROVED','pilot_approval':approval,'diagnostics_enabled':True,
                    'ssh_destination':'ddropkick@100.122.49.102','worker_path':'/home/ddropkick/bmes-repair-pilot/recovery/worker.py',
                    'worker_config':'/home/ddropkick/bmes-repair-pilot/worker.json','worker_state':'/home/ddropkick/bmes-repair-pilot/state',
                    'repair_transport':'repairpilot-forced-command'})
        adapter=SSHWorker(p)
        with patch('recovery.adapters.WatchtowerSource.events',return_value=[job]),patch('recovery.adapters.time.time',return_value=self.now),\
                patch('recovery.adapters.subprocess.run',return_value=Mock(returncode=0,stdout=json.dumps(value))) as transport:
            result=adapter.execute(job)
            self.assertEqual(result,RepairResult('success',value))
            for bad in [{**value,'token':str(uuid.uuid4())},{'id':job['id'],'token':job['token'],'outcome':'success'}]:
                transport.return_value.stdout=json.dumps(bad)
                self.assertEqual(adapter.execute(job),RepairResult('unknown'))
        with patch('recovery.adapters.WatchtowerSource.events',return_value=[]),patch('recovery.adapters.subprocess.run') as transport:
            self.assertEqual(adapter.execute(job),RepairResult('failed',not_dispatched=True));transport.assert_not_called()


if __name__=='__main__':unittest.main()
