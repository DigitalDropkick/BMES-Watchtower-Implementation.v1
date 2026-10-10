"""Synthetic accounting lifecycle; optional actual local user-unit rehearsal is separate."""
import copy
import subprocess
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
from recovery.deploy.activation import resource_capture as r,steps

UNIT='bmes-rp-aaaaaaaaaaaa-sample-1'
ARGV=['systemd-run','--unit='+UNIT,'--property=Type=oneshot','--property=RemainAfterExit=yes','/bin/true']
GOOD={'LoadState':'loaded','ActiveState':'activating','SubState':'start','Result':'success','ExecMainStatus':'0',
      'CPUUsageNSec':'4000000','MemoryPeak':'1000000','MemoryCurrent':'0','CPUQuotaPerSecUSec':'400ms',
      'MemoryMax':'536870912','TimeoutStartUSec':'1min 30s','TimeoutStopUSec':'2s','User':'bmess-ii',
      'Type':'oneshot','RemainAfterExit':'yes','NoNewPrivileges':'yes','ProtectSystem':'strict',
      'ProtectHome':'read-only','KillMode':'control-group'}


class ResourceCaptureTests(unittest.TestCase):
    def simulate(self,properties=None,start_error=None,query_error=None,persist_error=None):
        calls=[];saved=[]
        class Process:
            returncode=None
            def poll(self):return self.returncode
            def wait(self,timeout):self.returncode=0;return 0
            def terminate(self):self.returncode=-15
            def kill(self):self.returncode=-9
        def launch(argv,**kw):
            calls.append('start')
            if start_error:raise start_error
            return Process()
        def run(argv,**kw):
            name='show' if 'show' in argv else 'stop' if 'stop' in argv else 'reset-failed' if 'reset-failed' in argv else 'start'
            calls.append(name)
            if name=='start' and start_error:raise start_error
            if name=='show' and query_error:raise query_error
            return subprocess.CompletedProcess(argv,0,'\n'.join(k+'='+v for k,v in (properties or GOOD).items()) if name=='show' else '')
        def persist(v):
            calls.append('persist');saved.append(copy.deepcopy(v))
            if persist_error:raise persist_error
        return run,persist,calls,saved,launch

    def test_loaded_final_accounting_is_persisted_before_explicit_unit_stop(self):
        run,persist,calls,saved,launch=self.simulate()
        v=r.capture(UNIT,ARGV,persist,lambda:{'returncode':0,'completed_at':1.0},runner=run,launcher=launch)
        self.assertEqual(calls,['start','show','persist','show','stop'])
        self.assertTrue(v['accounting_complete']);self.assertTrue(v['caps_verified'])
        self.assertNotIn('stop_returncode',saved[0]);self.assertEqual(v['stop_returncode'],0)

    def test_unloaded_missing_counters_infinity_and_cap_drift_are_not_healthy(self):
        for key,value in [('LoadState','not-found'),('CPUUsageNSec','[not set]'),('MemoryPeak','18446744073709551615'),('MemoryPeak','0'),('CPUUsageNSec','-1')]:
            p={**GOOD,key:value};self.assertFalse(r.accounting_complete(p))
        for key,value in [('CPUQuotaPerSecUSec','infinity'),('MemoryMax','infinity'),('User','root'),('RemainAfterExit','no')]:
            self.assertFalse(r.caps_verified({**GOOD,key:value}))

    def test_start_timeout_and_query_timeout_retained_and_stop_still_runs(self):
        for where in ['start','query']:
            kwargs={where+'_error':subprocess.TimeoutExpired('synthetic',1)}
            run,persist,calls,saved,launch=self.simulate(**kwargs);v=r.capture(UNIT,ARGV,persist,lambda:{'returncode':0,'completed_at':1.0},runner=run,launcher=launch)
            self.assertTrue(v['errors']);self.assertEqual(calls[-1],'stop');self.assertEqual(len(saved),1)
            self.assertEqual(calls.count('start'),1)

    def test_failed_unit_metrics_saved_before_scoped_stop_and_reset(self):
        run,persist,calls,saved,launch=self.simulate({**GOOD,'ActiveState':'failed','Result':'exit-code','ExecMainStatus':'1'})
        v=r.capture(UNIT,ARGV,persist,lambda:{'returncode':0,'completed_at':1.0},runner=run,launcher=launch)
        self.assertEqual(calls,['start','show','persist','show','stop','reset-failed'])
        self.assertEqual(saved[0]['resources']['ExecMainStatus'],'1')

    def test_persistence_failure_does_not_leave_collection_running(self):
        run,persist,calls,saved,launch=self.simulate(persist_error=OSError('full'))
        with self.assertRaises(OSError):r.capture(UNIT,ARGV,persist,lambda:{'returncode':0,'completed_at':1.0},runner=run,launcher=launch)
        self.assertEqual(calls[-1],'stop')

    def test_wait_collect_or_unscoped_units_rejected_before_any_execution(self):
        for argv in [ARGV+['--wait'],ARGV+['--collect'],[x for x in ARGV if 'RemainAfterExit' not in x]]:
            with self.assertRaises(ValueError):r.capture(UNIT,argv,lambda x:None,lambda:None,runner=lambda *a,**k:self.fail('executed'))
        with self.assertRaises(ValueError):r.capture('agentdvr.service',ARGV,lambda x:None,lambda:None)

    def test_actual_collection_entrypoint_cannot_accept_missing_accounting(self):
        calls=[]
        def remote(role,code,**kwargs):
            return {'returncode':0,'result':{'delivered':True},'resources':GOOD,'accounting_complete':False,'caps_verified':True,'stop_returncode':0,'errors':[]}
        with patch.object(steps,'status',return_value={}),patch.object(steps,'remote',side_effect=remote),patch.object(steps,'save',side_effect=lambda *a:calls.append(a)):
            with self.assertRaisesRegex(RuntimeError,'resource accounting'):steps.collection(1)
        self.assertEqual(len(calls),1)

    def test_wrapper_receipt_then_release_preserves_child_exit_without_filesystem_write(self):
        seen=[]
        with tempfile.TemporaryDirectory() as tmp:
            release=Path(tmp)/'released'
            def emit(value):seen.append(value);release.touch()
            runner=lambda *a,**k:subprocess.CompletedProcess(a,7)
            self.assertEqual(r.held_command(['fixed'],release,runner=runner,emit=emit),7)
            self.assertEqual(seen[0]['returncode'],7)

    def test_wrapper_without_accounting_release_is_finite_failure(self):
        seen=[]
        with tempfile.TemporaryDirectory() as tmp,patch.object(r.time,'monotonic',side_effect=[1,7]):
            code=r.held_command(['fixed'],Path(tmp)/'absent',runner=lambda *a,**k:subprocess.CompletedProcess(a,0),emit=seen.append)
        self.assertEqual(code,124);self.assertEqual(len(seen),1)

    def test_release_is_not_created_until_metric_persistence_succeeds(self):
        with patch('recovery.observation_window.write_new',side_effect=OSError('disk full')) as write:
            with self.assertRaises(OSError):r.persist_accounting('metrics','ack',{'saved':True})
            write.assert_called_once_with('metrics',{'saved':True})
        with patch('recovery.observation_window.write_new') as write:
            r.persist_accounting('metrics','ack',{'saved':True})
            self.assertEqual([c.args[0] for c in write.call_args_list],['metrics','ack'])

    def test_cleanup_only_stops_this_candidates_finite_sample_units(self):
        calls=[]
        def run(argv,**kw):
            calls.append(argv)
            return subprocess.CompletedProcess(argv,0,UNIT+'.service loaded failed failed synthetic\n' if 'list-units' in argv else '')
        self.assertEqual(r.cleanup_samples('a'*40,runner=run),[UNIT+'.service'])
        self.assertEqual(calls[1],['systemctl','stop',UNIT+'.service'])
        def foreign(argv,**kw):return subprocess.CompletedProcess(argv,0,'agentdvr.service loaded active running recorder\n')
        with self.assertRaises(ValueError):r.cleanup_samples('a'*40,runner=foreign)


if __name__=='__main__':unittest.main()
