// Synthetic SDK replies through the actual new adapter; zero network/model calls.
import test from 'node:test';
import assert from 'node:assert/strict';
import {investigate, checkBinding, installationProfile} from '../openclaw_bound_gateway.mjs';

const binding = {valid: true, contract: 'openclaw-2026.10.1-bmes-v1', runtime_version: '2026.10.1',
  agent_runtime: 'openclaw', agent_id: 'bmes-diagnostic',
  session_key: 'agent:bmes-diagnostic:subagent:bmes-recovery-diagnostics', session_id: 'session',
  lifecycle_revision: 'revision', provider: 'anthropic', model: 'claude-sonnet-5-5',
  profile_id: 'anthropic:bmes-sentry-diagnostic', binding_sha256: 'a'.repeat(64)};
const envelope = {config: {agent_id: binding.agent_id, session_id: binding.session_id, binding_sha256: binding.binding_sha256},
  job: {id: 'job', run_id: 'job', incident: 'incident', session_key: binding.session_key, expires: 1060, deadline: 1100},
  prompt: 'synthetic only'};
function completion() {
  const ref = {provider: binding.provider, model: binding.model};
  return {runId: 'job', status: 'ok', result: {payloads: [{text: '{"synthetic":true}'}],
    meta: {agentMeta: {...ref, sessionId: 'internal-ephemeral-session', agentHarnessId: 'openclaw',
      credentialSource: {kind: 'profile'}, terminalReceipt: {runId: 'job', sessionId: 'internal-ephemeral-session',
        requested: {...ref}, effective: {...ref, responseModel: binding.model}, rerouted: false, successfulToolNames: []}},
    executionTrace: {runner: 'embedded', winnerProvider: binding.provider, winnerModel: binding.model,
      fallbackUsed: false, attempts: [{...ref, result: 'success', stage: 'assistant'}]}}}};
}
function setup(overrides={}) {
  const calls=[], records=[];
  const client={async request(method, params, options) {
    calls.push({method,params,options});
    if (overrides.error) throw overrides.error;
    if (method==='tools.effective') return overrides.inventory ?? {agentId: binding.agent_id, groups: []};
    const receipt = overrides.receipt ?? {status: 'accepted', runId: 'job', sessionKey: binding.session_key, agentId: binding.agent_id};
    if (!overrides.noAcceptance) options.onAccepted(receipt);
    if (overrides.duplicate) options.onAccepted(receipt);
    return overrides.result ?? completion();
  }};
  return {calls,records,run: () => investigate(client, overrides.envelope ?? envelope, x => records.push(x),
    overrides.check ?? (() => structuredClone(binding)), overrides.clock ?? (()=>1000))};
}
test('10.1 correlated no-tool no-delivery request and runtime attestation',async()=>{
  const s=setup(); await s.run(); assert.equal(s.calls.length,2);
  const p=s.calls[1].params;
  assert.deepEqual([p.deliver,p.disableMessageTool,p.modelRun,p.promptMode,p.sessionEffects], [false,true,true,'none','internal']);
  assert.equal(p.expectedExistingSessionLifecycleRevision,'revision'); assert.equal(p.expectedExistingSessionId,'session');
  assert.equal(p.timeout,59); assert.equal(p.idempotencyKey,'job');
  assert.equal('model' in p,false); assert.equal('provider' in p,false); assert.equal('authProfileId' in p,false);
  assert.deepEqual(s.records.map(r=>r.type),['accepted','result']);
});
for (const [field,value] of [['valid',false],['runtime_version','2026.9.3'],['contract','unreviewed'],
  ['profile_id','anthropic:manual'],['session_id','another'],['agent_id','main'],['binding_sha256','b'.repeat(64)]]) {
  test('reject binding '+field+' before Gateway',async()=>{
    const s=setup({check:()=>({...binding,[field]:value})});await assert.rejects(s.run());assert.equal(s.calls.length,0);
  });
}
for (const inventory of [{agentId: binding.agent_id,groups:[{tools:['exec']}]},
  {agentId:binding.agent_id,groups:[],notices:['unverified']},{agentId:'main',groups:[]},
  {agentId:binding.agent_id,groups:[],notices:{}}]) {
  test('lost effective restrictions block agent dispatch '+JSON.stringify(inventory),async()=>{
    const s=setup({inventory});await assert.rejects(s.run());assert.equal(s.calls.length,1);
  });
}
const mutations = {
  wrongProvider:r=>{r.result.meta.agentMeta.provider='xai';},
  wrongModel:r=>{r.result.meta.agentMeta.model='other';},
  credentialFallback:r=>{r.result.meta.agentMeta.credentialSource={kind:'direct',evidence:'environment'};},
  profileRotation:r=>{r.result.meta.executionTrace.fallbackUsed=true;},
  hiddenAttempt:r=>{r.result.meta.executionTrace.attempts.unshift({provider:'xai',model:'other',result:'fallback_model'});},
  rerouted:r=>{r.result.meta.agentMeta.terminalReceipt.rerouted=true;},
  modelAlias:r=>{r.result.meta.agentMeta.terminalReceipt.effective.responseModel='unapproved-alias';},
  tools:r=>{r.result.meta.agentMeta.terminalReceipt.successfulToolNames=['exec'];},
  delivered:r=>{r.result.sourceReplyDeliveryState='delivered';},
  missingProof:r=>{delete r.result.meta;},
  authenticationFailure:r=>{r.status='error';r.result.meta.error={kind:'auth'};},
  timeout:r=>{r.result.meta.aborted=true;},
  refusal:r=>{r.result.meta.agentMeta.providerRefusal=true;},
  malformed:r=>{r.result.payloads[0].text='{';},
  mismatchedRun:r=>{r.runId='another';},
};
for(const [name,mutate] of Object.entries(mutations)) test('completion rejects '+name,async()=>{
  const result=completion();mutate(result);const s=setup({result});await assert.rejects(s.run());
  assert.deepEqual(s.records.map(x=>x.type),['accepted']);assert.equal(s.calls.length,2);
});
for(const overrides of [{noAcceptance:true},{duplicate:true},{error:new Error('401')},{error:new Error('timeout')}]) {
  test('unknown execution never automatically resubmits '+JSON.stringify(overrides),async()=>{
    const s=setup(overrides);await assert.rejects(s.run());assert.ok(s.calls.filter(c=>c.method==='agent').length<=1);
    assert.equal(s.records.some(r=>r.type==='result'),false);
  });
}
test('drift between inventory and dispatch blocks, no late result accepted',async()=>{
  let count=0;const s=setup({check:()=>({...binding,valid:++count<2})});await assert.rejects(s.run());assert.equal(s.calls.length,1);
  count=0;const late=setup({check:()=>{count++;return {...binding};},clock:()=>count>=3?1061:1000});
  await assert.rejects(late.run());assert.equal(late.records.some(r=>r.type==='result'),false);
});

const argusBinding = {...binding, system: 'argus-ser5', user: 'bmesecurity', home: '/home/bmesecurity',
  profile_id: 'anthropic:bmes-argus-diagnostic'};
const argusRoot = '/home/bmesecurity/diagnostic-candidates/' + 'a'.repeat(40);
const argusEnvelope = {config: {...envelope.config, system: 'argus-ser5', package_version: '2026.10.1',
    package_root: '/home/bmesecurity/.npm-global/lib/node_modules/openclaw',
    gateway_config: '/home/bmesecurity/.openclaw/openclaw.json',
    binding_file: argusRoot + '/maintenance/diagnostic-binding.json'},
  job: {...envelope.job, system: 'argus-ser5'}, prompt: envelope.prompt};

test('Argus uses its own Anthropic identity with unchanged no-tool no-delivery protocol', async()=>{
  const s=setup({envelope:argusEnvelope,check:()=>structuredClone(argusBinding)});
  await s.run();assert.equal(s.calls.length,2);
  assert.deepEqual(s.records.map(r=>r.type),['accepted','result']);
  assert.equal(s.calls[1].params.deliver,false);assert.equal(s.calls[1].params.modelRun,true);
});

test('Argus checker runs under its fixed account home and rejects cross-host checker output',()=>{
  let call;
  const run=(...args)=>{call=args;return {status:0,stdout:JSON.stringify(argusBinding)};};
  assert.deepEqual(checkBinding(argusEnvelope.config,argusRoot,run),argusBinding);
  assert.equal(call[0],'/usr/bin/python3');assert.equal(call[2].cwd,argusRoot);
  assert.deepEqual(call[2].env,{PATH:'/usr/bin:/bin',HOME:'/home/bmesecurity',LANG:'C.UTF-8'});
  assert.equal(call[2].timeout,10000);
  assert.throws(()=>checkBinding(argusEnvelope.config,argusRoot,
    ()=>({status:0,stdout:JSON.stringify(binding)})));
});

for(const mutate of [
  x=>{x.system='sentry-ser5';}, x=>{delete x.system;},
  x=>{x.profile_id='anthropic:bmes-sentry-diagnostic';}, x=>{x.profile_id='anthropic:manual';},
  x=>{x.user='bmess-ii';},x=>{x.home='/home/bmess-ii';},x=>{delete x.user;},x=>{delete x.home;},
  x=>{x.provider='xai';x.profile_id='xai:bmes-argus-diagnostic';},
]) test('Argus rejects a missing or cross-host binding '+mutate.toString(),async()=>{
  const b=structuredClone(argusBinding);mutate(b);
  const s=setup({envelope:argusEnvelope,check:()=>b});
  await assert.rejects(s.run());assert.equal(s.calls.length,0);
});

for(const [configSystem,jobSystem,b] of [
  ['argus-ser5','sentry-ser5',argusBinding], ['argus-ser5',undefined,argusBinding],
  ['sentry-ser5','argus-ser5',binding], [undefined,'argus-ser5',binding],
  ['ranger-ser5','ranger-ser5',argusBinding],
]) test('diagnostic system agreement precedes Gateway '+configSystem+'/'+jobSystem,async()=>{
  const e={...envelope,config:{...envelope.config,system:configSystem},job:{...envelope.job,system:jobSystem}};
  const s=setup({envelope:e,check:()=>b});await assert.rejects(s.run());assert.equal(s.calls.length,0);
});

test('Argus installation selection rejects arbitrary paths, versions, repair roots and cross-host roots',()=>{
  const c=argusEnvelope.config;
  assert.equal(installationProfile(c,argusRoot).package_root,c.package_root);
  for(const [field,value] of [['package_root','/home/bmess-ii/.npm-global/lib/node_modules/openclaw'],
    ['gateway_config','/home/bmess-ii/.openclaw/openclaw.json'],['package_root','/tmp/openclaw'],
    ['package_version','2026.9.3'],['system','ranger-ser5'],['system',null]]) {
    assert.throws(()=>installationProfile({...c,[field]:value},argusRoot));
  }
  for(const root of ['/home/bmess-ii/diagnostic-candidates/'+'a'.repeat(40),
    '/home/bmesecurity/repair-candidates/'+'a'.repeat(40),'/tmp/diagnostic','/home/bmesecurity/diagnostic-candidates/arbitrary']) {
    assert.throws(()=>installationProfile(c,root));
  }
});
