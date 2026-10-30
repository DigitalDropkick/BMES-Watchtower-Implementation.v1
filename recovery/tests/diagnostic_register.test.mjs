import test from 'node:test';
import assert from 'node:assert/strict';
import {registrationDelta, checkedReloadPlan, registerDiagnostic, sha256, validateOwnershipProjection, projectWithSdk} from '../diagnostic_register.mjs';

function fixture() {
  const source = {meta:{lastTouchedVersion:'2026.10.1'}, agents:{defaults:{model:{primary:'anthropic/claude-sonnet-5-5',fallbacks:[]},
    heartbeat:{every:'6h',model:'anthropic/claude-haiku-5-5',target:'last'}},entries:{main:{}}},
    gateway:{bind:'loopback',reload:{mode:'hybrid'}}, unrelated:{preserve:true}};
  let raw = Buffer.from(JSON.stringify(source)), claimed = false, recorded, writes = 0;
  const runtime = {
    settings:cfg=>({mode:cfg.gateway.reload.mode}), prefixes:()=>['agents.entries'],
    diff:()=>['agents.entries.main.heartbeat','agents.entries.bmes-diagnostic'],
    plan:()=>({restartGateway:false,restartReasons:[],restartChannels:new Set(),restartServices:new Set(),restartChannelAccounts:new Map(),
      restartHeartbeat:true,reconcileSystemJobs:true,refreshHooksPolicy:true,reloadInternalHooks:true}),
  };
  const options = {system:'argus-ser5',commit:'a'.repeat(40),expectedHash:sha256(raw)};
  const deps = {runtime, configPath:'/synthetic/openclaw.json',clock:()=>1000,guard:()=>{},readRaw:()=>raw,
    claim:()=>{assert.equal(claimed,false);claimed=true;},record:v=>{recorded=v;},
    writer:async(mutator, selectModelRefs, beforeCommit, opts)=>{
      assert.equal(selectModelRefs,undefined);assert.equal(opts.afterWrite.mode,'auto');assert.equal(opts.skipOutputLogs,true);
      assert.equal(opts.ownedConfigPathForWrite,'/synthetic/openclaw.json');
      opts.assertCurrent();const next=await mutator(JSON.parse(raw));
      await opts.preCommitRuntimePreflight(next);beforeCommit();
      raw=Buffer.from(JSON.stringify(next));writes++;opts.assertConfigPathForWrite();opts.assertCurrent();return next;
    }};
  return {source,options,deps,setRaw:v=>{raw=Buffer.from(JSON.stringify(v));},getRaw:()=>raw,
    claimed:()=>claimed,recorded:()=>recorded,writes:()=>writes};
}

async function approve(f) {
  const plan=await registerDiagnostic(f.options,f.deps);
  f.options.mode='register';
  f.options.approval={schema:1,approval:true,scope:'isolated-diagnostic-registration',system:f.options.system,
    candidate_commit:f.options.commit,previous_config_sha256:f.options.expectedHash,
    proposed_config_digest:plan.proposed_config_digest,owner_authorization_sha256:'b'.repeat(64),
    issued_at:990,expires_at:1100,model_calls:false,credentials:false,sessions:false,repairs:false,notifications:false};
}

test('prepare is read-only and preserves all production config outside exact two additions',async()=>{
  const f=fixture(), before=f.getRaw();f.deps.writer=()=>{throw Error('writer used');};
  const result=await registerDiagnostic(f.options,f.deps);
  assert.equal(result.status,'prepared');assert.equal(f.claimed(),false);assert.equal(f.recorded(),undefined);assert.deepEqual(f.getRaw(),before);
  const next=registrationDelta(f.source,'argus-ser5');
  const added=next.agents.entries['bmes-diagnostic'];assert.equal(added.agentDir,'/home/bmesecurity/.openclaw/agents/bmes-diagnostic/agent');
  assert.deepEqual(added.tools,{deny:['*']});assert.deepEqual(added.heartbeat,{every:'0m'});
  delete next.agents.entries['bmes-diagnostic'];delete next.agents.entries.main.heartbeat;assert.deepEqual(next,f.source);
});

test('approved registration uses SDK writer guards and exact post-commit comparison',async()=>{
  const f=fixture();await approve(f);const result=await registerDiagnostic(f.options,f.deps);
  assert.equal(result.status,'registered-config');assert.equal(result.runtime_application_verified,false);
  assert.equal(f.writes(),1);assert.equal(f.claimed(),true);assert.deepEqual(f.recorded(),result);
  assert.equal(result.model_calls,0);assert.equal(result.credentials_created,false);
});

for (const [label,mutate] of [
  ['missing approval',o=>{delete o.approval;}],['wrong host',o=>{o.approval.system='sentry-ser5';}],
  ['expired',o=>{o.approval.expires_at=1000;}],['future issue',o=>{o.approval.issued_at=1001;}],
  ['overlong approval',o=>{o.approval.expires_at=2000;}],['wrong candidate',o=>{o.approval.candidate_commit='c'.repeat(40);}],
  ['wrong proposal',o=>{o.approval.proposed_config_digest='c'.repeat(64);}],['model authority mixed in',o=>{o.approval.model_calls=true;}],
]) test('rejects '+label+' before reservation or writer',async()=>{
  const f=fixture();await approve(f);mutate(f.options);
  await assert.rejects(registerDiagnostic(f.options,f.deps));assert.equal(f.claimed(),false);assert.equal(f.writes(),0);
});

test('source drift is rejected before reservation',async()=>{
  const f=fixture();await approve(f);f.setRaw({...f.source,unrelated:{preserve:false}});
  await assert.rejects(registerDiagnostic(f.options,f.deps),/source_config_drift/);assert.equal(f.claimed(),false);
});

test('drift after mutator is rejected by the actual beforeCommit callback',async()=>{
  const f=fixture();await approve(f);f.deps.writer=async(mutator,refs,beforeCommit)=>{
    await mutator(f.source);f.setRaw({...f.source,unrelated:{changed:true}});beforeCommit();
  };
  await assert.rejects(registerDiagnostic(f.options,f.deps),/source_config_drift/);
  assert.equal(f.claimed(),true);assert.equal(f.recorded().status,'unknown');assert.equal(f.writes(),0);
});

test('unexpected SDK projection is blocked before commit',async()=>{
  const f=fixture();await approve(f);f.deps.writer=async(mutator,refs,beforeCommit,opts)=>{
    const next=await mutator(f.source);next.unrelated.preserve=false;await opts.preCommitRuntimePreflight(next);
  };
  await assert.rejects(registerDiagnostic(f.options,f.deps),/sdk_extra_config_changes/);
  assert.equal(f.recorded().status,'unknown');assert.equal(f.writes(),0);
});

test('uncertain writer exception retains unknown and is not retried',async()=>{
  const f=fixture();await approve(f);let calls=0;f.deps.writer=async()=>{calls++;throw Error('synthetic timeout');};
  await assert.rejects(registerDiagnostic(f.options,f.deps));assert.equal(f.recorded().status,'unknown');
  await assert.rejects(registerDiagnostic(f.options,f.deps));assert.equal(calls,1);
});

test('off reload, gateway restart and service restart fail during prepare',async()=>{
  for (const bad of ['off','gateway','service']) {
    const f=fixture();
    if (bad==='off') f.deps.runtime.settings=()=>({mode:'off'});
    else {const plan=f.deps.runtime.plan();if(bad==='gateway')plan.restartGateway=true;else plan.restartServices.add('unrelated');f.deps.runtime.plan=()=>plan;}
    await assert.rejects(registerDiagnostic(f.options,f.deps));assert.equal(f.claimed(),false);
  }
});

test('roster, provider, heartbeat, metadata and include drift fail without editing config',()=>{
  for (const mutate of [c=>{c.agents.entries.other={};},c=>{c.agents.defaults.model.fallbacks=['xai/other'];},
    c=>{c.agents.entries.main.heartbeat={};},c=>{c.agents.defaults.heartbeat.every='1h';},
    c=>{c.meta.lastTouchedVersion='other';},c=>{c.extra={$include:'other.json'};}]) {
    const f=fixture();mutate(f.source);assert.throws(()=>registrationDelta(f.source,'argus-ser5'));
  }
});

test('Sentry delta uses only Sentry diagnostic paths',()=>{
  const f=fixture();const next=registrationDelta(f.source,'sentry-ser5');
  assert.equal(next.agents.entries['bmes-diagnostic'].agentDir,'/home/bmess-ii/.openclaw/agents/bmes-diagnostic/agent');
});


test('SDK first-multiagent projection preserves implicit main ownership and rejects broader changes',()=>{
  const f=fixture(),authored=registrationDelta(f.source,'argus-ser5'),next=structuredClone(authored);
  next.agents.ownership='explicit';next.agents.entries.main.workspace='/synthetic/workspace';
  for(const key of ['systemAgent','authInheritance','sessionStore'])next.agents.defaults[key]={agentId:'main'};
  next.meta.migrations={modelPolicyAllowlist:true,utilityModelSeparation:true};next.talk={agentId:'main'};
  assert.deepEqual(validateOwnershipProjection(f.source,authored,next,'/synthetic/workspace'),next);
  for(const mutate of [c=>{c.talk.agentId='bmes-diagnostic';},c=>{c.agents.defaults.systemAgent.agentId='bmes-diagnostic';},
    c=>{c.agents.entries.main.workspace='/different';},c=>{c.agents.defaults.heartbeat.every='0m';},
    c=>{c.agents.entries['bmes-diagnostic'].tools={};},c=>{c.unrelated.preserve=false;}]){
    const bad=structuredClone(next);mutate(bad);assert.throws(()=>validateOwnershipProjection(f.source,authored,bad,'/synthetic/workspace'));
  }
});

test('SDK ownership projection retains existing explicit values and only pins enabled channels to main',()=>{
  const f=fixture();f.source.channels={telegram:{enabled:true},disabled:{enabled:false}};
  f.source.talk={agentId:'main',voice:'keep'};f.source.agents.entries.main.workspace='/already';
  const authored=registrationDelta(f.source,'argus-ser5'),next=structuredClone(authored);
  next.bindings=[{agentId:'main',match:{channel:'telegram',accountId:'*'}}];
  validateOwnershipProjection(f.source,authored,next,'/already');
  for(const mutate of [c=>{c.bindings[0].agentId='bmes-diagnostic';},c=>{c.bindings[0].match.channel='disabled';},
    c=>{c.bindings[0].match.channel='unconfigured';},c=>{c.bindings[0].match.accountId='other';},c=>{c.talk.voice='changed';},c=>{c.agents.entries.main.workspace='/new';}]){
    const bad=structuredClone(next);mutate(bad);assert.throws(()=>validateOwnershipProjection(f.source,authored,bad,'/already'));
  }
});

test('SDK projector validates exact source bytes and disables read-side recovery',async()=>{
  const f=fixture(),authored=registrationDelta(f.source,'argus-ser5');let gotOptions,topologyCalls=0;
  const sdk={expectedHash:sha256(f.getRaw()),env:{SYNTHETIC:'only'},homedir:()=>'/synthetic',
    readSnapshot:async options=>{gotOptions=options;return {snapshot:{valid:true,raw:f.getRaw(),config:f.source}};},
    prepareTopology:options=>{topologyCalls++;assert.deepEqual(options.options,{inputBase:'source',explicitSetPaths:[]});return {authoredConfig:options.nextConfig};},
    stampMetadata:(config,version,previous)=>{assert.equal(version,'2026.10.1');assert.deepEqual(previous,f.source);return config;},
    resolveWorkspace:(config,id,env)=>{assert.equal(id,'main');assert.deepEqual(env,sdk.env);return '/synthetic/workspace';}};
  const result=await projectWithSdk(f.source,authored,sdk);assert.deepEqual(result.config,authored);assert.equal(result.mainWorkspace,'/synthetic/workspace');
  assert.equal(gotOptions.observe,false);assert.equal(gotOptions.recoverSuspicious,false);assert.equal(gotOptions.allowSuspiciousRecovery,false);
  for(const change of [s=>{s.snapshot.valid=false;},s=>{s.snapshot.raw=Buffer.from('{}');}]){
    sdk.readSnapshot=async()=>{const s={snapshot:{valid:true,raw:f.getRaw(),config:f.source}};change(s);return s;};
    await assert.rejects(projectWithSdk(f.source,authored,sdk),/projection_snapshot_drift/);
  }
  assert.equal(topologyCalls,1);
});
