"""Synthetic timing/failure regression; no SSH or production access."""
import copy
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import uuid

from recovery.deploy.activation import clock_check as c,driver

BASE=1_800_000_000*c.NANO


def mark(t,offset=0):
    return {'wall_before_ns':BASE+int((t+offset)*c.NANO),
            'wall_after_ns':BASE+int((t+offset)*c.NANO)+100,
            'monotonic_ns':100*c.NANO+int(t*c.NANO)}


def fixture(offset=.02):
    v=dict(version=1,nonce=str(uuid.uuid4()),local_boot_id='local-test',started=mark(0),finished=mark(6),hosts={})
    for role,start,delta in [('sentry',1,offset),('watchtower',2,0)]:
        ident={'hostname':role,'boot_id':str(uuid.uuid4())}
        h={'ready':{'version':1,'identity':ident,'stamp':mark(start,delta)},
           'connect_started':mark(start-1),'ready_received':mark(start),'samples':[]}
        for seq in range(3):
            t=3+seq+(0 if role=='sentry' else .25)
            h['samples'].append({'sent':mark(t),'received':mark(t+.1),
                'response':{'version':1,'identity':ident,'nonce':v['nonce'],'seq':seq,'stamp':mark(t+.05,delta)}})
        v['hosts'][role]=h
    return v


class ClockCheckTests(unittest.TestCase):
    def test_midpoint_uncertainty_and_bound_are_distinct_and_conservative(self):
        v=c.analyze(fixture())
        self.assertAlmostEqual(v['midpoint_estimate_seconds'],.02,places=6)
        self.assertAlmostEqual(v['half_width_seconds'],.14,places=6)
        self.assertAlmostEqual(v['absolute_bound_seconds'],.16,places=6)
        self.assertEqual(v['limit_seconds'],2)

    def test_large_connection_setup_is_retained_but_not_in_exchange_bound(self):
        v=fixture();v['hosts']['sentry']['connect_started']=mark(-20)
        v['started']=mark(-20)
        a=c.analyze(v);self.assertEqual(a['hosts']['sentry']['setup_seconds'],21)
        self.assertAlmostEqual(a['absolute_bound_seconds'],.16,places=6)

    def test_slow_sample_is_not_discarded_for_faster_samples(self):
        v=fixture();s=v['hosts']['sentry']['samples'][0];s['sent']=mark(2.6)
        result=c.analyze(v)
        self.assertGreater(result['absolute_bound_seconds'],.5)
        self.assertGreater(result['hosts']['sentry']['half_width_seconds'],.25)

    def test_contradictory_intervals_fail_even_with_small_stable_clock_change(self):
        v=fixture()
        for role in v['hosts']:
            for seq,s in enumerate(v['hosts'][role]['samples']):
                t=3+seq+(0 if role=='sentry' else .25)
                s['received']=mark(t+.002)
                s['response']['stamp']=mark(t+.001,.02 if role=='sentry' else 0)
        v['hosts']['sentry']['samples'][1]['response']['stamp']=mark(4.001,.03)
        with self.assertRaisesRegex(c.ProbeError,'contradictory'):c.analyze(v)

    def test_remote_step_local_step_and_reboot_fail(self):
        for change in ['remote','local','boot']:
            v=fixture();s=v['hosts']['sentry']['samples'][1]
            if change=='remote':s['response']['stamp']=mark(4.05,1.02)
            elif change=='local':s['received']=mark(4.1,1)
            else:s['response']['identity']={'hostname':'sentry','boot_id':str(uuid.uuid4())}
            with self.subTest(change=change),self.assertRaises(c.ProbeError):c.analyze(v)

    def test_missing_invalid_future_sequence_and_oversized_bound_rejected(self):
        for change in ['missing','nonfinite','seq','nonce','negative_rtt']:
            v=fixture();s=v['hosts']['sentry']['samples'][1]
            if change=='missing':v['hosts']['sentry']['samples'].pop()
            elif change=='nonfinite':s['response']['stamp']['wall_before_ns']=float('nan')
            elif change=='seq':s['response']['seq']=90
            elif change=='nonce':s['response']['nonce']=str(uuid.uuid4())
            else:s['received']=mark(3.9)
            with self.subTest(change=change),self.assertRaises(c.ProbeError):c.analyze(v)
        v=fixture(2);v.update(outcome='PASS',analysis=c.analyze(v))
        with self.assertRaisesRegex(c.ProbeError,'changed'):c.require_fresh(v)

    def test_excessive_transport_delay_and_total_duration_fail(self):
        v=fixture();v['hosts']['sentry']['samples'][0]['received']=mark(8)
        with self.assertRaisesRegex(c.ProbeError,'reply_timeout'):c.analyze(v)
        v=fixture();v['finished']=mark(41)
        with self.assertRaisesRegex(c.ProbeError,'total_timeout'):c.analyze(v)

    def test_stale_or_tampered_receipt_cannot_authorize_stop(self):
        v=fixture();v.update(outcome='PASS',analysis=c.analyze(v))
        with patch.object(c,'boot_id',return_value='local-test'),patch.object(c,'stamp',return_value=mark(7)):
            self.assertLess(c.require_fresh(v),2)
        for when in [mark(17),mark(7,1)]:
            with patch.object(c,'boot_id',return_value='local-test'),patch.object(c,'stamp',return_value=when),self.assertRaises(c.ProbeError):c.require_fresh(v)
        v['analysis']['absolute_bound_seconds']=0
        with self.assertRaises(c.ProbeError):c.require_fresh(v)

    def test_fault_checks_freshness_before_any_intent_or_remote_effect(self):
        with patch.object(c,'require_fresh',side_effect=c.ProbeError('stale')),patch.object(driver,'save') as save,patch.object(driver,'remote') as remote:
            with self.assertRaises(c.ProbeError):driver.fault_once({}, {})
            save.assert_not_called();remote.assert_not_called()

    def test_clock_failure_is_saved_before_before_claim_gate_raises(self):
        v={'outcome':'FAIL','failure':'transport_timeout','raw':'retained'};saved=[]
        with patch.object(c,'measure',return_value=v),self.assertRaises(c.ProbeError):c.checked(lambda k,x:saved.append((k,x)),'preclaim')
        self.assertEqual(saved,[('preclaim',v)])

    def test_transport_failure_has_explicit_receipt_without_reconnect(self):
        instances=[]
        class Failed:
            def __init__(self,*args):instances.append(self);self.closed=False
            def read(self,*args):raise c.ProbeError('transport_timeout')
            def close(self):self.closed=True
        v=c.measure(factory=Failed)
        self.assertEqual(v['outcome'],'FAIL');self.assertEqual(v['failure'],'transport_timeout')
        self.assertEqual(len(instances),1);self.assertTrue(instances[0].closed)
        self.assertIn('finished',v)

    def test_malformed_protocol_preserved_with_failure_and_no_retry(self):
        instances=[]
        class Malformed:
            buffer=b''
            def __init__(self,*a):instances.append(self)
            def read(self,*a):return 'not-json'
            def close(self):pass
        v=c.measure(factory=Malformed)
        self.assertEqual(v['outcome'],'FAIL');self.assertEqual(len(instances),1)
        self.assertEqual(v['hosts']['sentry']['ready_raw'],'not-json')

    def test_preclaim_clock_failure_cannot_start_a_lease(self):
        from recovery.deploy.activation import preflight
        with patch.object(preflight,'prepare',return_value={'pilot_id':'new'}),\
                patch.object(c,'checked',side_effect=c.ProbeError('clock_failed')),patch.object(driver,'arm_and_provision') as arm:
            with self.assertRaises(c.ProbeError):driver.before_clock({})
            arm.assert_not_called()

    def test_actual_in_memory_worker_protocol_is_finite(self):
        nonce=str(uuid.uuid4());requests=''.join(json.dumps(dict(nonce=nonce,seq=i))+'\n' for i in range(3))
        proc=subprocess.run([sys.executable,'-u','-B','-c',c.WORKER],input=requests,capture_output=True,text=True,timeout=3)
        self.assertEqual(proc.returncode,0)
        replies=[json.loads(line) for line in proc.stdout.splitlines()];self.assertEqual(len(replies),4)
        for i,r in enumerate(replies[1:]):
            self.assertEqual(r['seq'],i);self.assertEqual(r['nonce'],nonce);c.check_stamp(r['stamp'])


if __name__=='__main__':unittest.main()
