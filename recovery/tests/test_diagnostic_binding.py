"""Synthetic credentials/state, actual 10.1 admission and durable worker code."""
import copy
import hashlib
import contextlib
import io
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
import uuid
from unittest.mock import Mock, patch
from recovery import diagnostic_binding as b
from recovery.diagnostic_worker import execute, main as worker_main
from recovery.diagnostic_smoke import run as smoke
from recovery.connection_test import job_for
from recovery.diagnostic_contract import canonical, identity


def fixture():
    binding=json.loads(Path('recovery/config/diagnostic-binding-proposed.json').read_bytes())
    profile={'provider':'anthropic','type':'api_key','key':'SYNTHETIC-NONSECRET-TEST-ONLY'}
    config={'gateway':{'bind':'loopback','port':18789,'auth':{'mode':'token','token':'synthetic-gateway'}},
            'agents':{'defaults':{'heartbeat':{'every':'6h'}},'entries':{'main':{'heartbeat':{}},b.AGENT:{'model':{'primary':'anthropic/claude-sonnet-5-5','fallbacks':[]},'tools':{'deny':['*']},
                'agentDir':str(b.HOME/f'agents/{b.AGENT}/agent'),'workspace':str(b.HOME/'workspace-bmes-diagnostic'),
                'heartbeat':{'every':'0m'}}}}}
    gateway=json.dumps(config).encode()
    binding.update(approval=True,policy_status='APPROVED',session_id=str(uuid.uuid4()),
        lifecycle_revision=str(uuid.uuid4()),credential_sha256=b.digest(profile),
        gateway_config_sha256=hashlib.sha256(gateway).hexdigest(),owner_selection_sha256='a'*64)
    entry=dict(sessionId=binding['session_id'],lifecycleRevision=binding['lifecycle_revision'],
        providerOverride=binding['provider'],modelOverride=binding['model'],modelOverrideSource='user',
        authProfileOverride=binding['profile_id'],authProfileOverrideSource='user',agentRuntimeOverride='openclaw',
        sendPolicy='deny',inheritedToolPolicyVersion=1,inheritedToolDeny=['*'],toolOverrides={'webSearch':False})
    stores=[{'profiles':{binding['profile_id']:profile},'order':{'anthropic':[binding['profile_id']]}},
            {'profiles':{'anthropic:production':dict(profile,key='OTHER-SYNTHETIC-NONSECRET')}}]
    return binding,entry,stores,gateway


class BindingTests(unittest.TestCase):
    def setUp(self):
        self.b,self.entry,self.stores,self.gateway=fixture()

    def test_supported_contract_with_isolated_order_excludes_production_profile(self):
        result=b.verify_snapshot(self.b,self.entry,self.stores,self.gateway)
        self.assertEqual(result['profile_id'],'anthropic:bmes-sentry-diagnostic')
        self.assertNotIn('credential_sha256',result)
        self.assertNotIn('SYNTHETIC',json.dumps(result))

    def test_unsupported_missing_and_wrong_binding_rejected(self):
        for key,value in [('approval',False),('runtime_version','2026.9.3'),('contract','unknown'),
                          ('provider',None),('profile_id','anthropic:production'),('agent_id','main'),
                          ('credential_sha256','b'*64),('model_fallbacks',['xai/grok']),('owner_selection_sha256',None)]:
            with self.subTest(key=key),self.assertRaises((ValueError,TypeError)):
                b.verify_snapshot({**self.b,key:value},self.entry,self.stores,self.gateway)

    def test_duplicate_json_cannot_hide_an_ambiguous_binding(self):
        for raw in ['{"provider":"xai","provider":"anthropic"}', '[]', 'null']:
            with self.assertRaises(ValueError):b.decode(raw)

    def test_registration_delta_preserves_main_and_other_config(self):
        from recovery.diagnostic_registration import proposed_config
        original={'agents':{'defaults':{'heartbeat':{'every':'6h','prompt':'synthetic'}},
                    'entries':{'main':{'model':{'primary':'production','fallbacks':[]}}}},'unrelated':{'kept':True}}
        saved=copy.deepcopy(original);result=proposed_config(original)
        self.assertEqual(original,saved)
        self.assertEqual(result['agents']['entries'][b.AGENT]['heartbeat'],{'every':'0m'})
        del result['agents']['entries'][b.AGENT];self.assertEqual(result['agents']['entries']['main'].pop('heartbeat'),{})
        self.assertEqual(result,original)
        for bad in [{'agents':{'entries':{'main':{},'other':{}}}}, {'agents':{'entries':{'main':{}}}}]:
            with self.assertRaises(ValueError):proposed_config(bad)

    def test_lost_restrictions_pin_identity_or_provenance_rejected(self):
        for key,value in [('inheritedToolDeny',[]),('sendPolicy','allow'),('toolOverrides',{}),
                          ('authProfileOverrideSource','auto'),('modelOverrideSource','auto'),
                          ('authProfileOverride','anthropic:production'),('providerOverride','xai'),
                          ('agentRuntimeOverride','codex'),('lifecycleRevision',str(uuid.uuid4()))]:
            with self.subTest(key=key),self.assertRaises(ValueError):
                b.verify_snapshot(self.b,{**self.entry,key:value},self.stores,self.gateway)

    def test_profile_fallback_missing_duplicate_and_credential_changes_rejected(self):
        for mutate in [lambda s:s[0].pop('order'),lambda s:s[0]['order']['anthropic'].append('anthropic:production'),
                       lambda s:s[0]['profiles'].clear(),lambda s:s[1]['profiles'].update(s[0]['profiles']),
                       lambda s:s[0]['profiles'][self.b['profile_id']].update(provider='xai'),
                       lambda s:s[0]['profiles'][self.b['profile_id']].update(key='CHANGED-SYNTHETIC-KEY'),
                       lambda s:s[0]['profiles'][self.b['profile_id']].update(keyRef={'source':'env'})]:
            stores=copy.deepcopy(self.stores);mutate(stores)
            with self.assertRaises(ValueError):b.verify_snapshot(self.b,self.entry,stores,self.gateway)

    def test_config_fallbacks_direct_route_and_changed_gateway_rejected(self):
        for mutate in [lambda c:c['agents']['entries'][b.AGENT]['model']['fallbacks'].append('xai/grok'),
                       lambda c:c['agents']['entries']['main'].pop('heartbeat'),
                       lambda c:c['agents']['entries'][b.AGENT].pop('heartbeat'),
                       lambda c:c.update(models={'providers':{'anthropic':{'apiKey':'synthetic'}}}),
                       lambda c:c['gateway'].update(bind='lan')]:
            config=json.loads(self.gateway);mutate(config);raw=json.dumps(config).encode()
            binding={**self.b,'gateway_config_sha256':hashlib.sha256(raw).hexdigest()}
            with self.assertRaises(ValueError):b.verify_snapshot(binding,self.entry,self.stores,raw)
        with self.assertRaises(ValueError):b.verify_snapshot(self.b,self.entry,self.stores,self.gateway+b' ')

    def test_actual_sqlite_reader_and_runtime_hashes_are_read_only(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);agent=root/'agents'/b.AGENT/'agent';agent.mkdir(parents=True)
            (root/'state').mkdir();(root/'openclaw.json').write_bytes(self.gateway)
            adb=agent/'openclaw-agent.sqlite';sdb=root/'state/openclaw.sqlite'
            with sqlite3.connect(adb) as db:
                db.executescript('CREATE TABLE session_nodes(session_key,current_session_id,entry_valid,entry_json);CREATE TABLE session_windows(session_id,session_key);CREATE TABLE auth_profile_store(store_key,store_json);CREATE TABLE auth_profile_state(state_key,state_json);')
                db.execute('INSERT INTO session_nodes VALUES(?,?,1,?)',(b.SESSION,self.b['session_id'],json.dumps(self.entry)))
                db.execute('INSERT INTO session_windows VALUES(?,?)',(self.b['session_id'],b.SESSION))
                db.execute('INSERT INTO auth_profile_store VALUES(?,?)',('primary',json.dumps({'profiles':self.stores[0]['profiles']})))
                db.execute('INSERT INTO auth_profile_state VALUES(?,?)',('primary',json.dumps({'order':self.stores[0]['order']})))
            with sqlite3.connect(sdb) as db:
                db.execute('CREATE TABLE config_machine_state(state_key,value_json)')
                db.executemany('INSERT INTO config_machine_state VALUES(?,?)',[('auth.sharedStore','{"location":"state-db"}'),('authProfiles.store',json.dumps(self.stores[1]))])
            package=root/'pkg';package.mkdir();(package/'package.json').write_text('{"version":"2026.10.1"}')
            (package/'sdk.js').write_text('synthetic contract')
            contract={'contract':b.CONTRACT,'version':b.VERSION,'files':{'sdk.js':hashlib.sha256((package/'sdk.js').read_bytes()).hexdigest()}}
            before={p:p.read_bytes() for p in (adb,sdb)}
            result=b.inspect(self.b,root,package,contract)
            self.assertTrue(result['valid']);self.assertEqual(result['binding_sha256'],b.digest(self.b))
            self.assertEqual(before,{p:p.read_bytes() for p in before})
            (package/'sdk.js').write_text('drift')
            with self.assertRaisesRegex(ValueError,'source_drift'):b.inspect(self.b,root,package,contract)
            (package/'package.json').write_text('{"version":"2026.10.2"}')
            with self.assertRaisesRegex(ValueError,'version_drift'):b.inspect(self.b,root,package,contract)


class BoundWorkerTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.state=Path(self.tmp.name)/'state'
        self.now=1000.;binding,entry,stores,gateway=fixture()
        self.config=json.loads(Path('recovery/config/diagnostic-smoke-disabled.json').read_bytes())
        self.config.update(mode='pilot',approval=True,tool_free_session_approved=True,smoke_approved=True,
            smoke_approval_expires=1200.,connection_test_approved=True,deployment=str(uuid.uuid4()),
            controller_policy='synthetic-smoke-policy',session_id=binding['session_id'],binding_file='/synthetic/binding.json',
            binding_sha256=b.digest(binding))
        self.checked={**b.verify_snapshot(binding,entry,stores,gateway),'valid':True,'binding_sha256':b.digest(binding)}
        self.check=Mock(return_value=self.checked);self.job=job_for(self.config,self.now)
        self.records=[]

    def transport(self,argv,raw,timeout,emit):
        self.assertTrue(argv[1].endswith('/openclaw_bound_gateway.mjs'))
        env=json.loads(raw);self.assertEqual(env['config']['binding_sha256'],self.config['binding_sha256'])
        self.assertNotIn('credential_sha256',raw);self.assertNotIn('SYNTHETIC-NONSECRET',raw)
        job=env['job'];emit(canonical({'type':'accepted',**identity(job)}))
        # Match the real closed result schema, not prose from a model.
        result=dict(schema=1,**identity(job),classification='connection_test',proposed_action=None,
                    evidence=[{k:job['snapshot'][k] for k in ('ref','digest','observed_at')}])
        emit(canonical({'type':'result','result':result}));return 0

    def call(self,transport=None):
        return execute(self.job,self.config,self.state,self.records.append,transport or self.transport,
                       lambda:self.now,binding_check=self.check)

    def test_bound_worker_durable_duplicate_and_new_identity_does_not_reset(self):
        transport=Mock(side_effect=self.transport)
        self.assertEqual(self.call(transport),'success');self.assertEqual(self.call(transport),'success')
        self.job=job_for(self.config,self.now);self.assertEqual(self.call(transport),'blocked');self.assertEqual(transport.call_count,1)

    def test_auth_failure_timeout_malformed_and_unknown_consume_once(self):
        for problem in ('auth','timeout','malformed','unavailable'):
            with self.subTest(problem=problem):
                self.state=Path(self.tmp.name)/problem
                def failure(argv,raw,timeout,emit):
                    if problem=='timeout':raise TimeoutError()
                    if problem=='malformed':emit('{')
                    return 1
                transport=Mock(side_effect=failure)
                self.assertEqual(self.call(transport),'unknown');self.assertEqual(self.call(transport),'unknown')
                self.assertEqual(transport.call_count,1)

    def test_missing_binding_blocks_before_reservation_and_disabled_skips_inspection(self):
        self.check.side_effect=ValueError('wrong profile');transport=Mock()
        self.assertEqual(self.call(transport),'blocked');self.assertFalse(self.state.exists());transport.assert_not_called()
        self.config['mode']='disabled';self.check.reset_mock()
        self.assertEqual(self.call(transport),'disabled');self.check.assert_not_called()

    def test_real_python_node_adapter_pipeline_with_mock_gateway(self):
        from recovery.bounded_process import lines
        script=Path(__file__).with_name('fixtures')/'bound_gateway_fixture.mjs'
        for mode,expected in [('success','success'),('auth','unknown'),('bad-schema','unknown')]:
            self.state=Path(self.tmp.name)/mode
            def transport(argv,raw,timeout,emit):
                return lines(['/usr/bin/node',str(script),canonical(self.checked),mode],raw,timeout,emit)
            self.assertEqual(self.call(transport),expected)
            # Replay the same reservation after simulated process restart: no Node call.
            no_repeat=Mock(side_effect=AssertionError('must never repeat'))
            self.assertEqual(self.call(no_repeat),expected);no_repeat.assert_not_called()

    def test_smoke_separate_allowance_closes_and_never_reopens(self):
        worker=lambda j,c,s,e,clock:execute(j,c,s,e,self.transport,clock,binding_check=self.check)
        result=smoke(self.config,self.state,worker=worker,clock=lambda:self.now)
        self.assertEqual(result['status'],'success');self.assertTrue((self.state/'DISABLED').exists())
        self.assertFalse(result['recording_or_repair_proven'])
        (self.state/'DISABLED').unlink()
        self.assertEqual(smoke(self.config,self.state,worker=Mock(),clock=lambda:self.now)['status'],'already-reserved')

    def test_smoke_unknown_is_closed_no_operational_input_or_delivery(self):
        worker=Mock(side_effect=TimeoutError())
        with self.assertRaises(TimeoutError):smoke(self.config,self.state,worker=worker,clock=lambda:self.now)
        self.assertTrue((self.state/'DISABLED').exists())
        self.assertEqual(json.loads((self.state/'SMOKE-RESULT.json').read_bytes())['status'],'unknown')
        for field,value in [('allowed_actions',['start_camera1_recording']),('notification_routes',['owner']),('smoke_approved',False)]:
            result=smoke({**self.config,field:value},Path(self.tmp.name)/field,worker=Mock(),clock=lambda:self.now)
            self.assertEqual(result['status'],'blocked')

    def test_enabled_handshake_cannot_claim_ready_with_rejected_binding(self):
        config=Path(self.tmp.name)/'config.json';config.write_text(json.dumps(self.config))
        incoming=io.TextIOWrapper(io.BytesIO(b'{"type":"handshake","protocol":"bmes-diagnostic-v1"}'))
        output=io.StringIO()
        with patch('sys.argv',['worker','--config',str(config),'--state',str(self.state)]),\
             patch('sys.stdin',incoming),patch('recovery.diagnostic_binding.check_file',side_effect=ValueError('wrong profile')),\
             contextlib.redirect_stdout(output):
            self.assertEqual(worker_main(),1)
        self.assertEqual(output.getvalue(),'');self.assertFalse(self.state.exists())


if __name__=='__main__':unittest.main()
