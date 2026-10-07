import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
import uuid
from recovery.adapters import OpenClawDiagnostic
from recovery.core import Engine
from recovery.diagnostic_contract import canonical, identity
from recovery.diagnostic_worker import execute
from test_core import policy, make_event


class Phase3ControlsTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.p=policy(diagnostics_enabled=True,diagnostic_seconds=20,repairs_paused=True,
                      diagnostic_session_key='agent:synthetic:subagent:bmes-recovery-diagnostics', diagnostic_agent='synthetic')
        self.e=Engine(self.root/'controller', self.p, lambda:1000)
        self.e.ingest(make_event());self.job=self.e.claim('diagnose')
        self.job['snapshot']={'ref':'receiver','digest':'a'*64,'observed_at':1000,'health':'healthy','camera_count':4}
        self.cfg={'mode':'pilot','approval':True,'tool_free_session_approved':True,'package_version':'2026.9.3',
                  'system':'sentry-ser5','deployment':self.job['deployment'],'controller_policy':self.p.digest,
                  'agent_id':'synthetic','session_key':self.job['session_key'],'session_id':'synthetic',
                  'package_root':'synthetic','gateway_config':'synthetic','one_shot':True}

    def success(self, argv, raw, timeout, emit):
        job=json.loads(raw)['job']
        emit(canonical({'type':'accepted',**identity(job)}))
        emit(canonical({'type':'result','result':{'schema':1,**identity(job),'classification':'no_fault_observed',
             'proposed_action':None,'evidence':[{k:job['snapshot'][k] for k in ['ref','digest','observed_at']}]}}))
        return 0

    def test_existing_subagent_session_is_preserved(self):
        self.assertEqual(self.job['session_key'],'agent:synthetic:subagent:bmes-recovery-diagnostics')
        with self.assertRaises(ValueError):policy(diagnostic_agent='synthetic',diagnostic_session_key='agent:synthetic:main')

    def test_one_shot_relay_survives_restart_and_new_job_ids(self):
        target=self.root/'relay'
        self.assertEqual(execute(self.job,self.cfg,target,lambda _:None,self.success,lambda:1000),'success')
        job={**self.job,'id':str(uuid.uuid4())};job['run_id']=job['id']
        transport=Mock()
        self.assertEqual(execute(job,self.cfg,target,lambda _:None,transport,lambda:1000),'blocked')
        transport.assert_not_called()

    def test_unknown_relay_result_is_never_retried(self):
        target=self.root/'relay';transport=Mock(return_value=1)
        self.assertEqual(execute(self.job,self.cfg,target,lambda _:None,transport,lambda:1000),'unknown')
        self.assertEqual(execute(self.job,self.cfg,target,lambda _:None,transport,lambda:1000),'unknown')
        self.assertEqual(transport.call_count,1)

    def test_controller_budget_reserved_before_transport_even_on_exception(self):
        state=self.root/'invocations';state.mkdir()
        p=policy(diagnostics_enabled=True,diagnostic_transport='phase3-forced-command',invocation_state=str(state),
                 ssh_destination='ddropkick@100.122.49.102')
        p.data['mode']='pilot'  # Synthetic fixture; no live transport used.
        adapter=OpenClawDiagnostic(p)
        with patch.object(adapter,'snapshot',return_value=self.job['snapshot']), \
             patch('recovery.adapters.IndependentVerifier.verify',return_value={'digest':'a'*64}), \
             patch('recovery.bounded_process.lines',side_effect=TimeoutError) as transport:
            with self.assertRaises(TimeoutError): adapter.execute(self.job,lambda _:True)
            before=(state/'invocation.json').read_bytes()
            with self.assertRaises(FileExistsError):adapter.execute(self.job,lambda _:True)
            self.assertEqual(transport.call_count,1)
            self.assertEqual(before,(state/'invocation.json').read_bytes())
            command=transport.call_args.args[0]
            self.assertIn('/opt/ddk-watchtower/bmes-phase3/ssh/id_ed25519_diagnostic',command)
            self.assertIn('IdentityAgent=none',command)

    def test_baseline_changed_prevents_invocation_without_consuming_budget(self):
        state=self.root/'invocations';state.mkdir()
        p=policy(diagnostic_transport='phase3-forced-command',invocation_state=str(state),ssh_destination='ddropkick@100.122.49.102')
        p.data['mode']='pilot';adapter=OpenClawDiagnostic(p)
        with patch.object(adapter,'snapshot',return_value=self.job['snapshot']), \
             patch('recovery.adapters.IndependentVerifier.verify',return_value=None), \
             patch('recovery.bounded_process.lines') as transport:
            self.assertIsNone(adapter.execute(self.job,lambda _:True))
            self.assertFalse((state/'invocation.json').exists());transport.assert_not_called()

    def test_new_allowance_preserves_prior_reservation_and_uses_separate_key(self):
        old=self.root/'previous';old.mkdir();(old/'invocation.json').write_text('consumed-unknown')
        state=self.root/'new';state.mkdir()
        p=policy(diagnostic_transport='phase31-forced-command',invocation_state=str(state),
                 ssh_destination='ddropkick@100.122.49.102')
        p.data['mode']='pilot';adapter=OpenClawDiagnostic(p)
        with patch.object(adapter,'snapshot',return_value=self.job['snapshot']), \
             patch('recovery.adapters.IndependentVerifier.verify',return_value={'digest':'a'*64}), \
             patch('recovery.bounded_process.lines',return_value=1) as transport:
            self.assertIsNone(adapter.execute(self.job,lambda _:True))
            self.assertTrue((state/'invocation.json').exists())
            self.assertEqual((old/'invocation.json').read_text(),'consumed-unknown')
            argv=transport.call_args.args[0]
            self.assertIn('/opt/ddk-watchtower/bmes-phase31/ssh/id_ed25519_diagnostic',argv)
            self.assertEqual(argv[-1],'bmes-phase31-diagnostic-v1')
            with self.assertRaises(FileExistsError):adapter.execute(self.job,lambda _:True)
            self.assertEqual(transport.call_count,1)


if __name__=='__main__':unittest.main()

class Phase3WindowTests(unittest.TestCase):
    def test_cleanup_and_consumed_budget_on_both_hosts(self):
        from recovery.deploy.phase3_window import window
        for sentry in (True,False):
            with tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp);state=root/('diagnostic-state' if sentry else 'pilot-state');state.mkdir()
                (root/'DISABLED').touch();(state/'DISABLED').touch();(state/'PAUSE_REPAIRS').touch()
                (root/'RELEASE.json').write_text(json.dumps({'files':{}}))
                cfg={'mode':'disabled','repairs_paused':True,'allowed_actions':[],'primary_routes':[],
                     'escalation_routes':[],'one_shot':True,'connection_test_approved':False}
                path=root/('diagnostic.json' if sentry else 'pilot.json');path.write_text(json.dumps(cfg))
                with self.assertRaises(RuntimeError):
                    with window(root,sentry):
                        self.assertFalse((root/'DISABLED').exists())
                        (state/'reservation').write_text('uncertain')
                        raise RuntimeError('simulated interrupted connection')
                self.assertTrue((root/'DISABLED').exists());self.assertTrue((state/'DISABLED').exists())
                self.assertEqual(json.loads(path.read_text())['mode'],'disabled')
                with self.assertRaises(ValueError):
                    with window(root,sentry): self.fail('consumed state enabled')
                self.assertEqual((state/'reservation').read_text(),'uncertain')
