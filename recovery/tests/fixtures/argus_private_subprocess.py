"""Synthetic endpoint using real provisioning/framing; never import on a host."""
import base64
import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import time
import types
from unittest import mock

sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
from recovery import argus_private_provisioning as private
from recovery.tests import test_argus_report_provision as argus_tests
from recovery.tests import test_argus_watchtower_provision as wt_tests
from recovery.tests.test_boot_inventory import BOOT

role,shared,behavior=sys.argv[1:]
shared=Path(shared);public=json.loads((shared/'public-context.json').read_text());plan_id=public['config']['plan_id']
private.ENDPOINT_SECONDS=.35 if behavior=='endpoint-hang' else 30
if role=='argus':
    test=argus_tests.ProvisionTests();test.setUp()
    request=test.r;request['plan_id']=plan_id;request['issued_at']=BOOT;request['expires_at']=BOOT+900
    c=request['startup_config'];c.update(plan_id=plan_id,issued_at=BOOT,expires_at=BOOT+900,
        unit_name='bmes-argus-startup-'+plan_id.replace('-','')[:12],source_sha256=public['source_sha256'])
    c['normal_policy']=copy.deepcopy(public['normal_policy']);request['source_sha256']=public['source_sha256']
    class Crypto(argus_tests.Crypto):
        def generate(self,plan):
            self.calls+=1
            encoded=base64.b64encode(b'\x00\x00\x00\x0bssh-ed25519\x00\x00\x00\x20'+b'X'*32)
            return b'-----BEGIN OPENSSH PRIVATE KEY-----\nSYNTHETIC-NOT-A-KEY\n',b'ssh-ed25519 '+encoded+b' bmes-argus-observation:'+plan.encode()+b'\n',b'ab'*32+b'\n'
    crypto=Crypto()
    if behavior=='partial':test.host.fail_write=2
    def prepare(value,**kwargs):
        if behavior=='endpoint-hang':time.sleep(60)
        return argus_tests.provision.prepare(value,host=test.host,crypto=crypto,clock=lambda:BOOT+20,**kwargs)
    provider=types.SimpleNamespace(prepare=prepare,cleanup=argus_tests.provision.cleanup)
    modules={'argus_report_provision':provider,'argus_window_artifacts':argus_tests.provision.watchdog}
    try:exitcode=private.endpoint(role,plan_id,modules,plan=request,arm=lambda _:None)
    finally:test.doCleanups()
else:
    class FixedTemporary:
        def __init__(self):self.name=str(shared/'watchtower-fixture');Path(self.name).mkdir(exist_ok=True)
        def cleanup(self):pass
    test=wt_tests.WatchtowerProvisionTests()
    with mock.patch.object(wt_tests.tempfile,'TemporaryDirectory',FixedTemporary):test.setUp()
    private.WATCHTOWER_ADMIN_RUNTIME=str(wt_tests.provision.admin.MIRROR)
    test.planid=plan_id;test.plan['plan_id']=plan_id;test.p=copy.deepcopy(public['normal_policy'])
    test.now=BOOT+20
    def prepare(bundle,plan,*,bootstrap_receipt):
        test.bundle=copy.deepcopy(bundle)
        if behavior=='delay':time.sleep(.35)
        if behavior=='hang':time.sleep(60)
        if behavior=='fail':return {'prepared':False,'plan_id':plan_id,'outcome':'unknown'}
        result=wt_tests.provision.prepare(bundle,plan,host=test.host,clock=lambda:test.now,
            bootstrap_receipt=bootstrap_receipt)
        if behavior=='wrong-receipt':result['hmac_sha256']='c'*64
        return result
    provider=types.SimpleNamespace(prepare=prepare)
    modules={'argus_report_provision':types.SimpleNamespace(cleanup=wt_tests.provision.cleanup),
             'argus_watchtower_provision':provider}
    if behavior=='disabled':test.plan['mode']='disabled'
    try:exitcode=private.endpoint(role,plan_id,modules,plan=test.plan,bootstrap_receipt=test.bootstrap_receipt)
    finally:test.doCleanups()
raise SystemExit(exitcode)
