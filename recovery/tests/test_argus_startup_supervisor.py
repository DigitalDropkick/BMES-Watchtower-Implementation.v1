"""Synthetic finite orchestration using actual receiver transitions and ledger.

No host accesses, model calls, credentials, cameras or real waiting. The HTTP
handler is the reviewed source-derived receiver fixture; only runtime collection,
wall/monotonic clocks and protected temporary filesystem ownership are mocked.
"""
import copy
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
import uuid
from unittest import mock

from recovery import argus_startup_supervisor as engine
from recovery import argus_normal_transport as transport
from recovery.staged import argus_normal_guard as normal
from recovery.tests import test_argus_normal_guard as fixture
from recovery.tests.test_boot_inventory import BOOT, BOOT_ID, opaque


class Clock:
    def __init__(self): self.now = BOOT + 20; self.elapsed = 0
    def wall(self): return self.now
    def mono(self): return self.elapsed
    def sleep(self, seconds): self.now += seconds; self.elapsed += seconds


class Hooks:
    def __init__(self, case):
        self.case=case;self.clock=case.clock;self.config=case.config;self.f=case.f
        self.calls=[];self.finished=False;self.armed=False
        self.before_send=None;self.collect_change=None;self.close_failure=False
        self.instance=opaque('recorder-instance')

    def metadata(self):
        p=self.config['normal_policy']
        return {'boot_id':BOOT_ID,'boot_started_at':BOOT,'recorder_instance_sha256':self.instance,
                'inventory_sha256':p['inventory_sha256'],'host_sha256':p['host_sha256'],
                'storage_sha256':p['storage_sha256'],'recorder_config_sha256':self.config['recorder_config_sha256']}

    def arm(self): self.armed=True

    def collect(self, kind, sequence, receiver_state):
        self.calls.append(('collect',kind,sequence))
        self.clock.sleep(10 if kind=='boot_roster' else 35)
        value=fixture.wrap(self.config['normal_policy'],kind,self.clock.wall()-BOOT,sequence)
        value['recorder_instance_sha256']=self.instance
        if kind=='boot_roster':
            value['evidence']['recorder_instance_sha256']=self.instance
            for witness in value['evidence']['witnesses']:witness['recorder_instance_sha256']=self.instance
            start=value['evidence']['observed_at']-10
            value['evidence']['measurement_started_at']=start
            for witness in value['evidence']['witnesses']:witness['started_at']=start
        if self.collect_change:self.collect_change(value)
        return {'report_ready':True,'evidence':value['evidence'],
                'recorder_instance_sha256':value['recorder_instance_sha256']}

    def exchange(self, request):
        self.calls.append(('exchange',request['contract'],request.get('kind')))
        if self.before_send:self.before_send(request)
        if request['contract']==normal.CLOSE_CONTRACT and self.close_failure:raise OSError('private-error')
        self.clock.sleep(.125)
        status,receipt=self.f.post(request,now=self.clock.wall())
        return transport.checked_receipt(request,receipt,status)

    def finish(self):self.finished=True;return {'disabled':True,'accounting_complete':True,'caps_verified':True,'loaded_during_capture':True,'accounting':{'fixture_only':True}}


class StartupSupervisorTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.state=self.root/'startup-state';self.state.mkdir(mode=0o700)
        self.control=self.root/'control';self.control.mkdir();self.marker=self.control/'OBSERVATION_DISABLED'
        self.f=fixture.ArgusNormalReceiverTests();self.f.setUp();self.addCleanup(self.f.doCleanups)
        self.clock=Clock();identity=str(uuid.uuid4())
        manifest={k:opaque(k) for k in (*engine.recording.SOURCE_MODULES,*engine.SHARED_MODULES)}
        self.config={**engine.DEFAULT_CONFIG,'mode':'observe','policy_status':'APPROVED','approval':True,
            'plan_id':identity,'issued_at':BOOT+15,'expires_at':BOOT+915,'source_sha256':manifest,
            'machine_sha256':opaque('machine'),'recorder_config_sha256':opaque('config'),
            'recording_volume_path':'/synthetic-media','receiver_source_sha256':hashlib.sha256(Path(normal.__file__).read_bytes()).hexdigest(),
            'state_root':str(self.state),'disable_file':str(self.marker),
            'unit_name':'bmes-argus-startup-'+uuid.UUID(identity).hex[:12]}
        self.f.p.update(observation_deployment_id=identity,observation_issued_at=BOOT+15,observation_expires_at=BOOT+915,
                        collector_sha256=normal.core.digest(manifest))
        self.config['normal_policy']=self.f.p
        for patcher in (mock.patch.object(engine,'STATE_ROOT',str(self.state)),
                        mock.patch.object(engine,'DISABLE_FILE',str(self.marker)),
                        mock.patch.object(engine,'protected_state_root'),
                        mock.patch.object(engine,'protected_ancestors'),
                        mock.patch.object(engine.recording,'verify_sources')):
            patcher.start();self.addCleanup(patcher.stop)
        self.hooks=Hooks(self)

    def run_case(self):
        return engine.run(self.config,hooks=self.hooks,clock=self.clock.wall,
                          monotonic=self.clock.mono,sleep=self.clock.sleep)

    def ledger(self):
        return sqlite3.connect(self.state/self.config['plan_id']/'ledger.sqlite3')

    def test_engine_runtime_and_disabled_template_have_exact_same_schema(self):
        from recovery import argus_startup_runtime as runtime
        template=json.loads((Path(engine.__file__).parent/'config/argus-startup-disabled.json').read_text())
        self.assertEqual(engine.DEFAULT_CONFIG,runtime.DEFAULT_CONFIG)
        self.assertEqual(template,engine.DEFAULT_CONFIG)
        self.assertFalse(engine.active(template))

    def test_disabled_has_no_runtime_state_or_reads(self):
        with mock.patch.object(engine,'Ledger',side_effect=AssertionError('state')),mock.patch.object(engine,'validate',side_effect=AssertionError('validate')):
            answer=engine.run(engine.DEFAULT_CONFIG,hooks=object())
        self.assertEqual(answer['outcome'],'DISABLED');self.assertEqual(list(self.state.iterdir()),[])

    def test_disabled_control_marker_blocks_state_and_exchange_even_with_approved_config(self):
        self.marker.touch()
        with mock.patch.object(engine,'Ledger',side_effect=AssertionError('state')):
            result=self.run_case()
        self.assertEqual(result['outcome'],'DISABLED');self.assertEqual(self.hooks.calls,[])
        self.assertFalse(self.hooks.armed)

    def test_actual_receiver_fresh_stale_fresh_and_durable_unified_five_reports(self):
        answer=self.run_case()
        self.assertEqual(answer['outcome'],'PASS',answer)
        self.assertTrue(answer['all_views_qualified']);self.assertTrue(answer['receiver_closed'])
        self.assertTrue(self.marker.exists());self.assertTrue(self.hooks.finished)
        self.assertLess(self.clock.wall(),self.config['expires_at'])
        self.assertEqual(answer['evaluations']['stale']['field_state'],'report_stale')
        with self.ledger() as db:
            rows=db.execute('SELECT sequence,kind,status FROM jobs ORDER BY sequence').fetchall()
            self.assertEqual(rows,[(1,'boot_roster','accepted'),(2,'boot_roster','accepted'),
                                   (3,'recording','accepted'),(4,'boot_roster','accepted'),(5,'recording','accepted')])
            claim=json.loads(db.execute("SELECT value FROM metadata WHERE key='claim'").fetchone()[0])
            self.assertEqual(claim['expires_at'],self.config['expires_at'])
        with sqlite3.connect(self.f.module.DB_PATH) as db:
            self.assertEqual(normal.guard(db,normal.SYSTEM,self.f.policy,self.clock.wall())[0],'unknown')
            self.assertEqual(db.execute('SELECT COUNT(*) FROM blue_field_reports').fetchone()[0],5)

    def test_real_baseline_collector_implementation_runs_through_unified_receiver_sequence(self):
        from recovery.tests import test_argus_baseline_recording as real
        cp,_,metadata=real.setup()
        self.hooks.instance=normal.core.digest(metadata['instance'])
        base=self.hooks.collect; calls=[]
        def collect(kind,sequence,state):
            if kind=='boot_roster':return base(kind,sequence,state)
            calls.append(sequence)
            host=real.Host(metadata)
            configured={**cp,'evaluator_policy':self.config['normal_policy'],
                'source_sha256':self.config['source_sha256'],
                'issued_at':self.config['issued_at'],'expires_at':self.config['expires_at']}
            return real.collector.collect_baseline(configured,state,sequence,host=host,
                clock=self.clock.wall,monotonic=self.clock.mono,sleep=self.clock.sleep)
        self.hooks.collect=collect
        result=self.run_case()
        self.assertEqual(result['outcome'],'PASS',result)
        self.assertEqual(calls,[3,5])
        self.assertTrue(result['all_views_qualified'])

    def test_actual_runtime_hooks_and_engine_use_matching_commands_and_receipts(self):
        from recovery import argus_startup_runtime as runtime
        from recovery.tests.test_argus_startup_runtime import FakeLocal
        import types
        self.config['normal_policy']['candidate_commit']='a'*40
        with mock.patch.object(runtime,'BASE',self.root),mock.patch.object(runtime,'CONTROL',self.control):
            local=FakeLocal(self.config)
            def worker_or_sender(argv,raw,timeout,output_limit):
                request=json.loads(raw)
                if '--worker' in argv:
                    result=self.hooks.collect(request['kind'],request['sequence'],request['receiver_state'])
                else:
                    result=self.hooks.exchange(request)
                return types.SimpleNamespace(returncode=0,stdout=json.dumps(result).encode())
            local.run=worker_or_sender
            actual=runtime.Runtime(self.config,local=local,clock=self.clock.wall)
            result=engine.run(self.config,hooks=actual,clock=self.clock.wall,monotonic=self.clock.mono,sleep=self.clock.sleep)
        self.assertEqual(result['outcome'],'PASS',result)
        self.assertTrue(result['runtime_disabled']);self.assertTrue(result['receiver_closed'])
        with self.ledger() as db:
            accounting=json.loads(db.execute("SELECT value FROM audit WHERE kind='runtime_cleanup'").fetchone()[0])
            self.assertTrue(accounting['accounting_complete']);self.assertTrue(accounting['loaded_during_capture'])

    def test_actual_runtime_missing_loaded_memory_metric_cannot_leave_pass(self):
        from recovery import argus_startup_runtime as runtime
        from recovery.tests.test_argus_startup_runtime import FakeLocal
        import types
        self.config['normal_policy']['candidate_commit']='a'*40
        with mock.patch.object(runtime,'BASE',self.root),mock.patch.object(runtime,'CONTROL',self.control):
            local=FakeLocal(self.config)
            local.props['MemoryPeak']='[not set]'
            def worker_or_sender(argv,raw,timeout,output_limit):
                request=json.loads(raw)
                result=(self.hooks.collect(request['kind'],request['sequence'],request['receiver_state'])
                        if '--worker' in argv else self.hooks.exchange(request))
                return types.SimpleNamespace(returncode=0,stdout=json.dumps(result).encode())
            local.run=worker_or_sender
            actual=runtime.Runtime(self.config,local=local,clock=self.clock.wall)
            result=engine.run(self.config,hooks=actual,clock=self.clock.wall,monotonic=self.clock.mono,sleep=self.clock.sleep)
        self.assertEqual(result['outcome'],'INCOMPLETE',result)
        self.assertEqual(result['reason'],'required_resource_verification_incomplete')
        self.assertFalse(result['resource_verification_complete'])
        self.assertTrue(result['runtime_disabled']);self.assertTrue(result['receiver_closed'])
        self.assertIsNone(result['resource_verification']['resources']['MemoryPeak'])

    def test_malformed_runtime_cleanup_cannot_escape_without_unknown_outcome(self):
        self.hooks.finish=lambda:None
        result=self.run_case()
        self.assertEqual(result['outcome'],'UNKNOWN');self.assertIsNone(result['observation_enabled'])
        self.assertEqual(result['resource_verification'],{})
        with self.ledger() as db:
            saved=json.loads(db.execute("SELECT value FROM metadata WHERE key='outcome'").fetchone()[0])
            self.assertEqual(saved,result)

    def test_marker_protection_failure_retains_unknown_durable_outcome(self):
        with mock.patch.object(engine,'protected_ancestors',side_effect=engine.Stop('protection_drift')):
            result=self.run_case()
        self.assertEqual(result['outcome'],'UNKNOWN');self.assertIsNone(result['observation_enabled'])
        self.assertFalse(result['sender_disabled']);self.assertTrue(self.hooks.finished)
        with self.ledger() as db:
            saved=json.loads(db.execute("SELECT value FROM metadata WHERE key='outcome'").fetchone()[0])
            self.assertEqual(saved,result)

    def test_durable_finish_failure_never_returns_success_after_cleanup(self):
        with mock.patch.object(engine.Ledger,'finish',side_effect=OSError('disk-full')):
            with self.assertRaises(OSError):self.run_case()
        self.assertTrue(self.hooks.finished);self.assertTrue(self.marker.exists())

    def test_unknown_report_delivery_consumes_sequence_and_does_not_retry_or_reopen(self):
        def fail(request):
            if request['contract']==normal.CONTRACT:raise TimeoutError('private-credential-do-not-log')
        self.hooks.before_send=fail
        result=self.run_case();self.assertEqual(result['outcome'],'UNKNOWN')
        with self.ledger() as db:
            self.assertEqual(db.execute('SELECT sequence,status FROM jobs').fetchall(),[(1,'sending_unknown')])
            self.assertNotIn('private-credential',json.dumps(list(db.execute('SELECT value FROM audit'))))
        previous=list(self.hooks.calls)
        self.marker.unlink()  # Synthetic operator re-enable must not renew the old claim.
        with self.assertRaisesRegex(engine.Stop,'plan_already_claimed'):self.run_case()
        self.assertEqual(previous,self.hooks.calls)

    def test_clock_bound_failure_retains_measured_terms_without_collection(self):
        base=self.hooks.exchange
        def shifted(request):
            if request['contract']==normal.PREFLIGHT_CONTRACT:
                self.clock.sleep(2.6)
            return base(request)
        self.hooks.exchange=shifted
        answer=self.run_case();self.assertEqual(answer['reason'],'clock_bound_exceeded')
        self.assertFalse(any(c[0]=='collect' for c in self.hooks.calls))
        with self.ledger() as db:
            timing=json.loads(db.execute("SELECT value FROM audit WHERE kind='clock_preflight'").fetchone()[0])
            self.assertGreater(timing['conservative_bound'],2)

    def test_late_boot_cannot_be_backfilled(self):
        self.clock.sleep(130)
        answer=self.run_case();self.assertEqual(answer['reason'],'authentic_boot_capture_window_missed')
        self.assertFalse(any(c[0]=='collect' for c in self.hooks.calls))

    def test_state_drift_during_collection_stops_before_export(self):
        def drift(_):
            with sqlite3.connect(self.f.module.DB_PATH) as db:db.execute("UPDATE operational_state SET state='TRANSIT'")
        self.hooks.collect_change=drift
        answer=self.run_case();self.assertEqual(answer['reason'],'receiver_not_ready')
        with self.ledger() as db:self.assertEqual(db.execute('SELECT status FROM jobs').fetchall(),[('reserved',)])
        self.assertFalse(any(c[1]==normal.CONTRACT for c in self.hooks.calls if c[0]=='exchange'))

    def test_receiver_ack_mismatch_remains_unknown_and_never_uses_local_prediction(self):
        base=self.hooks.exchange
        def corrupted(request):
            value=base(request)
            if request['contract']==normal.CONTRACT:value['state_ack']['state_sha256']='f'*64
            return value
        self.hooks.exchange=corrupted
        answer=self.run_case();self.assertEqual(answer['reason'],'committed_state_disagreement')
        with self.ledger() as db:self.assertEqual(db.execute('SELECT status FROM jobs').fetchall(),[('sending_unknown',)])

    def test_genuine_missing_recording_remains_incomplete_and_can_finish_safely(self):
        def missing(value):
            if value['kind']=='recording':
                for device in value['evidence']['devices']:
                    for sample in device['views']:
                        sample.update(growth_bytes=None,growth_measured=None,decode_verified=None,
                                      decoded_frames=None,recording_now=None,media_observed_at=None)
        self.hooks.collect_change=missing
        answer=self.run_case();self.assertEqual(answer['outcome'],'INCOMPLETE',answer)
        self.assertFalse(answer['all_views_qualified']);self.assertEqual(answer['sampled_transition_views'],[])
        self.assertTrue(answer['receiver_closed'])

    def test_cleanup_unknown_is_retained_and_never_retried(self):
        self.hooks.close_failure=True
        answer=self.run_case();self.assertEqual(answer['outcome'],'UNKNOWN')
        self.assertTrue(answer['closure_unknown']);self.assertTrue(answer['sender_disabled'])
        self.assertIsNone(answer['observation_enabled'])
        self.assertEqual(answer['credential_revocation'],'not_performed_by_observation_supervisor')
        self.assertEqual(sum(c[0]=='exchange' and c[1]==normal.CLOSE_CONTRACT for c in self.hooks.calls),1)

    def test_changed_deadline_does_not_reuse_claim(self):
        self.run_case();self.clock.sleep(1);self.marker.unlink()
        self.config['expires_at']+=100;self.config['normal_policy']['observation_expires_at']+=100
        with self.assertRaisesRegex(engine.Stop,'plan_already_claimed'):self.run_case()

    def test_rejected_manifest_and_nonfinite_receiver_policy_precede_claim(self):
        self.config['normal_policy']['observation_expires_at']=None
        with self.assertRaisesRegex(engine.Stop,'receiver_lease_or_policy_mismatch'):self.run_case()
        self.assertEqual(list(self.state.iterdir()),[])

    def test_report_source_drift_prevents_more_work_and_closes_lease(self):
        calls=0
        def source_check(_):
            nonlocal calls
            calls+=1
            if calls>4:raise ValueError('source-drift')
        with mock.patch.object(engine.recording,'verify_sources',side_effect=source_check):answer=self.run_case()
        self.assertEqual(answer['outcome'],'UNKNOWN');self.assertTrue(answer['receiver_closed'])
        self.assertTrue(self.hooks.finished)


if __name__=='__main__':unittest.main()
