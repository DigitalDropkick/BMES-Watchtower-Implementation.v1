// Synthetic SDK seam through actual setup implementation; no real Gateway calls.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import {createParams,patchParams,setupSession,fileStore,validateApproval,SESSION_KEY} from '../diagnostic_session_setup.mjs';

const commit='a'.repeat(40),setupId='afdb5c4f-e35a-401d-b94c-34fa2d48ac59';
const identity={session_id:'34edc0fa-5fcd-4c3d-922d-0405be972fe1',lifecycle_revision:'1688f9b5-5860-42fb-b592-07117152fc4b'};
const base={schema_version:1,system:'argus-ser5',approved:true,operation:'create',candidate_commit:commit,
  setup_id:setupId,issued_at:1000,expires:1900,gateway_config_sha256:'b'.repeat(64)};

function result(pin=false) {
  return {ok:true,key:SESSION_KEY,sessionId:identity.session_id,runStarted:false,
    resolved:{modelProvider:'anthropic',model:'claude-sonnet-5-5'},
    entry:{sessionId:identity.session_id,lifecycleRevision:identity.lifecycle_revision,
      providerOverride:'anthropic',modelOverride:'claude-sonnet-5-5',modelOverrideSource:'user',
      agentRuntimeOverride:'openclaw',sendPolicy:'deny',inheritedToolPolicyVersion:1,inheritedToolDeny:['*'],
      toolOverrides:{webSearch:false},...(pin?{authProfileOverride:'anthropic:bmes-argus-diagnostic',authProfileOverrideSource:'user'}:{})}};
}

function fixture(options={}) {
  const operation=options.operation??'create';let session=operation==='pin'?{exists:true,...identity}:{exists:false};
  const calls=[],records=[];let claimed=false,time=1000,connects=0;
  const approval={...base,operation,...(operation==='pin'?identity:{}),...(options.approval??{})};
  const store={claim(value){if(claimed)throw new Error('claim_exists');claimed=true;records.push(['claim',value]);},
    record(type,value){records.push([type,value]);}};
  const client={async request(method,params,opts){
    calls.push({method,params,opts});assert.ok(claimed);
    if(options.requestError)throw options.requestError;
    if(method==='sessions.create'){
      session={exists:true,...identity};if(options.late)time=1100;
      const value=result();options.createMutation?.(value);return value;
    }
    if(method==='sessions.patch'){
      const value=result(operation==='pin');options.patchMutation?.(value);return value;
    }
    assert.equal(method,'tools.effective');return options.inventory??{agentId:'bmes-diagnostic',groups:[]};
  }};
  const preflight=async()=>options.preflight??{disabled:true,gateway_config_sha256:base.gateway_config_sha256,session};
  const run=()=>setupSession({client,approval,operation,commit,store,preflight,
    clock:()=>time,validateCreate:options.validateCreate??(()=>true),validatePatch:options.validatePatch??(()=>true),
    connect:async()=>{connects++;assert.ok(claimed);if(options.connectError)throw options.connectError;}});
  return {run,calls,records,get connects(){return connects;}};
}

test('create parameters omit every input that could start a turn or background title',()=>{
  assert.deepEqual(createParams(),{key:SESSION_KEY,agentId:'bmes-diagnostic',model:'anthropic/claude-sonnet-5-5',
    agentRuntime:'openclaw',toolOverrides:{webSearch:false},emitCommandHooks:false});
  for(const name of ['task','message','attachments','titleSource','parentSessionKey','fork','idempotencyKey']) {
    assert.equal(Object.hasOwn(createParams(),name),false);
  }
});

test('create then guarded restrict and effective-tool check; zero agent calls',async()=>{
  const f=fixture();const r=await f.run();assert.equal(r.ok,true);assert.equal(r.run_started,false);
  assert.deepEqual(f.calls.map(c=>c.method),['sessions.create','sessions.patch','tools.effective']);
  assert.deepEqual(f.records.map(r=>r[0]),['claim','created','restricted','result']);
  const patch=f.calls[1].params;
  assert.equal(patch.expectedSessionId,identity.session_id);assert.equal(patch.expectedLifecycleRevision,identity.lifecycle_revision);
  assert.equal(patch.sendPolicy,'deny');assert.deepEqual(patch.inheritedToolDeny,['*']);
  assert.equal(r.model_calls,0);assert.equal(r.controls_disabled,true);
});

test('pin only mutates the exact prior session/profile and does not recreate it',async()=>{
  const f=fixture({operation:'pin'});const r=await f.run();assert.equal(r.profile_pinned,true);
  assert.deepEqual(f.calls.map(c=>c.method),['sessions.patch','tools.effective']);
  assert.equal(f.calls[0].params.model,'anthropic/claude-sonnet-5-5@anthropic:bmes-argus-diagnostic');
});

test('duplicate and unknown operations retain the claim and never reconnect or resubmit',async()=>{
  for(const options of [{},{requestError:new Error('synthetic timeout')},{connectError:new Error('synthetic authentication failure')}]) {
    const f=fixture(options);try{await f.run();}catch{}
    const count=f.calls.length,connects=f.connects;
    await assert.rejects(f.run(),/claim_exists|session_already_exists/);
    assert.equal(f.calls.length,count);assert.equal(f.connects,connects);
    assert.equal(f.records.filter(r=>r[0]==='claim').length,1);
    if(options.requestError||options.connectError)assert.equal(f.records.at(-1)[0],'unknown');
  }
});

for(const [name,change] of Object.entries({
  turn:r=>{r.runStarted=true;}, wrongKey:r=>{r.key='agent:main:main';},
  wrongProvider:r=>{r.resolved.modelProvider='xai';},malformed:r=>{delete r.entry;},
  mismatchedSession:r=>{r.sessionId='7e646a48-aac2-4c1f-bee5-f1dcd8af91a6';},
  runError:r=>{r.runError={message:'synthetic error'};},
})) test('unverified create stops before patch: '+name,async()=>{
  const f=fixture({createMutation:change});await assert.rejects(f.run());
  assert.deepEqual(f.calls.map(c=>c.method),['sessions.create']);assert.equal(f.records.at(-1)[0],'unknown');
});

for(const [name,change] of Object.entries({
  delivery:r=>{r.entry.sendPolicy='allow';},tools:r=>{r.entry.inheritedToolDeny=[];},
  web:r=>{r.entry.toolOverrides.webSearch=true;},session:r=>{r.entry.sessionId='7e646a48-aac2-4c1f-bee5-f1dcd8af91a6';},
  lifecycle:r=>{r.entry.lifecycleRevision='7e646a48-aac2-4c1f-bee5-f1dcd8af91a6';},
  provider:r=>{r.entry.providerOverride='xai';},model:r=>{r.entry.modelOverride='other';},
  runtime:r=>{r.entry.agentRuntimeOverride='other';},profile:r=>{r.entry.authProfileOverride='anthropic:manual';},
})) test('restriction proof rejects '+name,async()=>{
  const f=fixture({patchMutation:change});await assert.rejects(f.run());
  assert.deepEqual(f.calls.map(c=>c.method),['sessions.create','sessions.patch']);assert.equal(f.records.at(-1)[0],'unknown');
});

test('late create does not extend deadline or dispatch restriction after expiry',async()=>{
  const f=fixture({late:true});await assert.rejects(f.run());
  assert.deepEqual(f.calls.map(c=>c.method),['sessions.create']);
  assert.equal(f.records[0][1].deadline,1045);assert.equal(f.records.at(-1)[0],'unknown');
});

for(const options of [
  {preflight:{disabled:false,gateway_config_sha256:base.gateway_config_sha256,session:{exists:false}}},
  {preflight:{disabled:true,gateway_config_sha256:'c'.repeat(64),session:{exists:false}}},
  {preflight:{disabled:true,gateway_config_sha256:base.gateway_config_sha256,session:{exists:true,...identity}}},
  {validateCreate:()=>false},{validatePatch:()=>false},{approval:{expires:999}},{approval:{system:'sentry-ser5'}},
]) test('failed preflight consumes no setup claim and makes no RPC '+JSON.stringify(options),async()=>{
  const f=fixture(options);await assert.rejects(f.run());assert.equal(f.records.length,0);
  assert.equal(f.calls.length,0);assert.equal(f.connects,0);
});

for(const inventory of [{agentId:'bmes-diagnostic',groups:[{tools:['exec']}]},
  {agentId:'bmes-diagnostic',groups:[],notices:['unknown']},{agentId:'bmes-diagnostic',groups:[],notices:{}}]) {
  test('effective tool restrictions are independently required '+JSON.stringify(inventory),async()=>{
    const f=fixture({inventory});await assert.rejects(f.run());assert.equal(f.records.at(-1)[0],'unknown');
  });
}

test('durable file claim survives a new store instance and records no model allowance',()=>{
  const dir=fs.mkdtempSync(path.join(os.tmpdir(),'bmes-session-setup-'));
  try {
    const first=fileStore(dir,setupId,'create');first.claim({outcome:'unknown'});first.record('unknown',{reason:'synthetic timeout'});
    const second=fileStore(dir,setupId,'create');assert.throws(()=>second.claim({outcome:'unknown'}),/EEXIST/);
    const names=fs.readdirSync(dir);assert.equal(names.length,2);
    assert.ok(names.every(n=>n.startsWith('session-setup-'+setupId+'-create.')));
    assert.ok(names.every(n=>(fs.statSync(path.join(dir,n)).mode&0o777)===0o600));
  } finally {fs.rmSync(dir,{recursive:true,force:true});}
});

test('approval does not permit arbitrary operation, host, or extended duration',()=>{
  for(const change of [{approved:false},{setup_id:'bad'},{candidate_commit:'c'.repeat(40)},
    {expires:1901},{issued_at:1001},{gateway_config_sha256:'bad'},{operation:'repair'}]) {
    assert.throws(()=>validateApproval({...base,...change},'create',commit,1000));
  }
  assert.throws(()=>patchParams({session_id:'bad',lifecycle_revision:identity.lifecycle_revision}));
});
