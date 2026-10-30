"""Bounded read-only SSH orchestration with synthetic root-observer receipts."""
import copy
import hashlib
import json
import types
import unittest
from recovery import argus_window_coordinator as coordinator
from recovery.tests.test_boot_inventory import BOOT, opaque

PLAN='11111111-2222-4333-8444-555555555555'
TOOLS='c'*40
BINDING={'tools_manifest_sha256':'e'*64,'installed_manifest_sha256':'f'*64}


def receipt(role):
    unit='bmes-argus-access-cleanup-'+PLAN.replace('-','')[:12]
    source=coordinator.artifacts.artifacts(PLAN,BOOT,BOOT+900,watchtower_binding={'tools_commit':TOOLS,**BINDING}if role=='watchtower'else None)
    arm={'schema_version':1,'role':role,'plan_id':PLAN,'candidate_commit':coordinator.artifacts.CANDIDATE,
        'access_sha256':opaque(role),'issued_at':BOOT,'expires_at':BOOT+900,'cleanup_due_at':BOOT+870,
        'observed_at':BOOT+20,'timer_unit':unit+'.timer','service_unit':unit+'.service','armed':True,
        'unit_source_sha256':{suffix:hashlib.sha256(source[role+'/'+unit+suffix].encode()).hexdigest()for suffix in ('.timer','.service')},
        'actual_access_verified':True,'actual_current_binding_verified':True}
    return {'schema_version':1,'provenance':'actual_root_read_only_watchdog_observer','tools_commit':TOOLS,
        'hostname':coordinator.HOSTS[role]['hostname'],'effective_uid':0,'service_uid':coordinator.HOSTS[role]['uid'],
        'role':role,'plan_id':PLAN,'receipt':arm,'source_bindings':BINDING}


class PeerAttestationTests(unittest.TestCase):
    def test_two_exact_read_only_routes_keep_metadata_only_and_no_retries(self):
        calls=[]
        def runner(argv,**options):
            calls.append((argv,options));role=argv[argv.index('--role')+1]
            return types.SimpleNamespace(returncode=0,stdout=json.dumps(receipt(role)).encode())
        result=coordinator.collect_arms(PLAN,TOOLS,BOOT,BOOT+900,{role:opaque(role)for role in coordinator.HOSTS},{role:BINDING for role in coordinator.HOSTS},
            runner=runner,clock=lambda:BOOT+20,monotonic=lambda:10)
        self.assertEqual(set(result['roles']),{'argus','watchtower'});self.assertEqual(len(calls),2)
        for argv,options in calls:
            self.assertEqual(argv[0],'/usr/bin/ssh');self.assertIn('StrictHostKeyChecking=yes',argv)
            self.assertIn('ConnectionAttempts=1',argv);self.assertIn('sudo',argv)
            self.assertEqual(options,{'input':b'','timeout':15,'output_limit':16384})
            self.assertNotIn('start',argv);self.assertNotIn('enable',argv)
        self.assertNotIn('public_key',json.dumps(result));self.assertNotIn('hmac_key',json.dumps(result))

    def test_unavailable_peer_stops_once_without_trying_second_host(self):
        calls=[]
        def runner(argv,**kwargs):calls.append(argv);return types.SimpleNamespace(returncode=255,stdout=b'')
        with self.assertRaisesRegex(ValueError,'unavailable_no_retry'):
            coordinator.collect_arms(PLAN,TOOLS,BOOT,BOOT+900,{role:opaque(role)for role in coordinator.HOSTS},{role:BINDING for role in coordinator.HOSTS},
                runner=runner,clock=lambda:BOOT+20,monotonic=lambda:10)
        self.assertEqual(len(calls),1)

    def test_changed_host_scope_source_manifest_or_actual_access_is_rejected(self):
        original=receipt('argus')
        mutations=[lambda r:r.update(hostname='other'),lambda r:r.update(effective_uid=1000),
            lambda r:r['receipt'].update(plan_id='11111111-2222-4333-8444-999999999999'),
            lambda r:r['receipt'].update(access_sha256='f'*64),
            lambda r:r['receipt'].update(actual_access_verified=False),
            lambda r:r['receipt']['unit_source_sha256'].update({'.timer':'f'*64}),
            lambda r:r.update(secret='must-not-export')]
        for mutate in mutations:
            value=copy.deepcopy(original);mutate(value)
            with self.assertRaises(ValueError):
                coordinator.checked_attestation(value,'argus',PLAN,TOOLS,opaque('argus'),BOOT,BOOT+900,BOOT+20,BOOT+20,0,BINDING)

    def test_original_raw_clock_terms_reject_over_two_seconds_without_clamping(self):
        value=receipt('argus');value['receipt']['observed_at']=BOOT+22.01
        with self.assertRaisesRegex(ValueError,'clock_bound_exceeded'):
            coordinator.checked_attestation(value,'argus',PLAN,TOOLS,opaque('argus'),BOOT,BOOT+900,BOOT+20,BOOT+20.1,.1,BINDING)
        self.assertEqual(value['receipt']['observed_at'],BOOT+22.01)

    def test_clock_step_inconsistent_wall_and_monotonic_is_rejected(self):
        with self.assertRaisesRegex(ValueError,'probe_inconsistent'):
            coordinator.checked_attestation(receipt('argus'),'argus',PLAN,TOOLS,opaque('argus'),BOOT,BOOT+900,BOOT+20,BOOT+21,0,BINDING)

    def test_expiry_never_renews_observation_or_attempt_budget(self):
        value=receipt('argus');value['receipt']['observed_at']=BOOT+880
        with self.assertRaisesRegex(ValueError,'expired'):
            coordinator.checked_attestation(value,'argus',PLAN,TOOLS,opaque('argus'),BOOT,BOOT+900,BOOT+880,BOOT+880,0,BINDING)


if __name__=='__main__':unittest.main()
