"""Synthetic demo regressions. Real loopback HTTP; no production I/O."""
import fcntl
import json
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from recovery import adapters
from recovery.adapters import OpenClawDiagnostic
from recovery.diagnostic_contract import validate_snapshot
from recovery.demo.harness import Harness, Clock, report
from recovery.demo import cleanup
from recovery.demo.scenarios import observation, recovery_scenarios, controller_policy
from recovery.normal_evidence import ts
from recovery.recording_evidence import stamp


class ObservationDemoTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)

    def test_real_http_fresh_stale_resume_and_negative_walkthrough(self):
        result=observation(self.root,progress=lambda _:None)
        self.assertTrue(result['passed'])
        events={x['stage']:x for x in result['events']}
        for name,status in [('missing','PENDING'),('fresh','PASS'),('stale','PENDING'),('fresh-resumed','PASS')]:
            self.assertEqual(set(events[name]['checklist'].values()),{status})
        self.assertGreater(events['stale']['latest']['age_seconds'],180)
        self.assertEqual(events['fresh']['accepted_reports'],events['stale']['accepted_reports'])
        self.assertFalse((self.root/'synthetic-auth/sentry-ser5').exists())

    def test_receiver_method_preserves_audited_source_plus_window_binding(self):
        with Harness(self.root) as h:
            recorded=json.loads((Path(__file__).parents[1]/'docs/SSH-FAILURE-EVIDENCE.json').read_text())
            # Historical audit stays historical. The sole intentional handler
            # change supplies policy to the transaction's new window check.
            import ast,hashlib
            source=(self.root/'source-derived-receiver-method.py').read_text()
            self.assertEqual(source.count('normal.reject_regression(conn, payload, normal_policy)'),1)
            prior=source.replace('normal.reject_regression(conn, payload, normal_policy)',
                                 'normal.reject_regression(conn, payload)')
            node=next(n for n in ast.walk(ast.parse(prior)) if isinstance(n,ast.FunctionDef) and n.name=='do_POST')
            self.assertEqual(hashlib.sha256(ast.dump(node,include_attributes=False).encode()).hexdigest(),
                             recorded['live_baseline']['receiver_do_POST_ast_sha256'])
            self.assertEqual(h.server.server_address[0],'127.0.0.1')
        self.assertFalse(h.thread.is_alive())
        self.assertEqual(h.server.fileno(),-1)

    def test_logical_clock_and_serialized_receipt_have_identical_resolution(self):
        clock=Clock()
        for value in [1791500000.1234562,1791500000.1234567]:
            clock.value=value
            self.assertEqual(clock(),ts(stamp(clock())))

    def test_replay_and_forgery_cannot_replace_valid_current_report(self):
        with Harness(self.root) as h:
            value=report(h.clock()-.125)
            self.assertEqual(h.post(value)[0],202)
            first=h.snapshot('first')
            self.assertEqual(h.post(value)[0],409)
            self.assertEqual(h.post(value,forged=True)[0],401)
            final=h.snapshot('after')
            self.assertEqual(first['latest'],final['latest'])
            self.assertEqual(final['accepted_reports'],1)

    def test_unknown_bytes_and_old_video_do_not_prove_health(self):
        with Harness(self.root) as h:
            value=report(h.clock()-.125)
            value['cameras'][0]['media_sample']['recording_started_at']=stamp(h.clock()-3600)
            value['cameras'][3].update(growth_bytes=None,growing=None,growth_reason='permission_denied',media_sample=None)
            self.assertEqual(h.post(value)[0],202)
            s=h.snapshot('partial')
            self.assertEqual(s['cameras'],{1:'unknown',2:'recording',3:'recording',4:'unknown'})
            self.assertEqual(s['evaluator'],'degraded')

    def test_disabling_observation_withdraws_cached_pass(self):
        with Harness(self.root) as h:
            self.assertEqual(h.post(report(h.clock()-.125))[0],202)
            h.snapshot('fresh')
            h.policy['mode']='disabled'
            h.policy_path.write_text(json.dumps({'normal_recording':h.policy}))
            self.assertEqual(h.post(report(h.clock()-.01))[0],403)
            self.assertEqual(set(h.snapshot('disabled')['checklist'].values()),{'PENDING'})

    def test_cycle_drift_withdraws_confidence_without_human_approval(self):
        with Harness(self.root) as h:
            h.post(report(h.clock()-.125));h.snapshot('fresh')
            with h.connect() as db:
                db.execute('INSERT INTO blue_setup_cycles VALUES (2,?,?,NULL)',('sentry-ser5','different-synthetic-cycle'))
                # Mirror the four technical rows of a newly created synthetic cycle.
                db.execute("UPDATE blue_readiness_checks SET cycle_id='different-synthetic-cycle' WHERE check_key LIKE 'recording_%'")
            s=h.snapshot('cycle-drift')
            self.assertEqual(set(s['checklist'].values()),{'PENDING'})
            self.assertEqual(set(s['cameras'].values()),{'unknown'})

    def test_complete_recovery_controller_scenarios(self):
        result=recovery_scenarios(self.root,progress=lambda _:None)
        self.assertEqual(len(result),6)
        self.assertTrue(all(r['passed'] and r['deadline_preserved'] and r['restart_preserved'] for r in result))
        outcomes={r['scenario']:r for r in result}
        self.assertEqual(outcomes['verified-recovery']['pilot_outcomes'][0]['outcome'],'PASS')
        self.assertEqual(outcomes['false-success-old-clip']['escalation'],'deadline_expired')
        self.assertEqual(outcomes['unknown-action']['pilot_outcomes'][0]['outcome'],'UNKNOWN')
        self.assertEqual(outcomes['cancelled']['incident_state'],'cancelled')

    def test_normal_diagnostic_contains_four_conservative_camera_summaries(self):
        with Harness(self.root) as h, patch.object(adapters,'time',SimpleNamespace(time=lambda:h.clock())):
            value=report(h.clock()-.125)
            value['cameras'][0].update(growing=False,growth_bytes=0,recording_now=False,recording_fresh=False)
            value['cameras'][3]['media_sample']['recording_started_at']=stamp(h.clock()-3600)
            h.post(value)
            p=controller_policy(h,'00000000-0000-4000-8000-000000000001')
            snapshot=OpenClawDiagnostic(p).snapshot();validate_snapshot(snapshot)
            self.assertEqual(len(snapshot['checks']['cameras']),4)
            a,b,c,d=snapshot['checks']['cameras']
            self.assertFalse(a['growing']);self.assertIsNone(a['playback_verified'])
            self.assertTrue(b['growing']);self.assertTrue(c['playback_verified'])
            self.assertIsNone(d['growing']);self.assertIsNone(d['playback_verified'])
            self.assertNotIn('clip_ref',json.dumps(snapshot));self.assertNotIn('raw_mkv',json.dumps(snapshot))

    def test_stale_normal_snapshot_does_not_copy_old_positive_flags(self):
        with Harness(self.root) as h, patch.object(adapters,'time',SimpleNamespace(time=lambda:h.clock())):
            h.post(report(h.clock()-.125));h.clock.advance(181)
            p=controller_policy(h,'00000000-0000-4000-8000-000000000001')
            snapshot=OpenClawDiagnostic(p).snapshot()
            self.assertTrue(all(c['growing'] is None and c['playback_verified'] is None for c in snapshot['checks']['cameras']))

    def test_cleanup_refuses_other_paths_symlinks_and_active_runs(self):
        run=self.root/'.local/observation-demo/20261009T010000Z-abcdef12'
        run.mkdir(parents=True)
        (run/'DEMO_ONLY').write_text('synthetic BMES demonstration; not a production installation\n')
        (run/'run.lock').touch()
        (run/'result').write_text('synthetic')
        with patch.object(cleanup,'ROOT',self.root):
            with self.assertRaises(ValueError):cleanup.clean(self.root)
            (run/'unexpected').symlink_to(self.root/'outside')
            with self.assertRaises(ValueError):cleanup.clean(run)
            (run/'unexpected').unlink()
            with (run/'run.lock').open() as lock:
                fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
                with self.assertRaises(ValueError):cleanup.clean(run)
            result=cleanup.clean(run)
            self.assertFalse(result['production_touched']);self.assertFalse(run.exists())

if __name__=='__main__':unittest.main()
