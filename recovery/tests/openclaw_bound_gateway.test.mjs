// Synthetic SDK replies through the actual new adapter; zero network/model calls.
import test from 'node:test';
import assert from 'node:assert/strict';
import {investigate} from '../openclaw_bound_gateway.mjs';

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
  return {calls,records,run: () => investigate(client, envelope, x => records.push(x),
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
