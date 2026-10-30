import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import {catalogPreflight,catalogStore,inspectCatalog,snapshotDigest,validateApproval,statusParams,refreshParams,PROFILE,setupSessionWithCatalog}
  from '../diagnostic_catalog_preflight.mjs';
import {SESSION_KEY} from '../diagnostic_session_setup.mjs';

const COMMIT='a'.repeat(40), ID='2f42aca1-a049-4a8f-9242-8b12cfc5a603';
const SESSION='bb5e3dc7-7b04-43b6-a62c-21b87254302d', REV='713ec572-aa14-47f1-8a52-8e170856f238';
const ready=()=>({ts:1000000,providers:[{provider:'anthropic',authProvider:'anthropic',status:'static',
  profiles:[{profileId:PROFILE,source:'saved',type:'api_key',status:'static'},
    {profileId:'anthropic:manual',source:'inherited',type:'api_key',status:'static'}],
  profileOrder:[PROFILE],profileOrderStored:true}]});
const stale=()=>{const value=ready();value.providers[0].profiles.shift();delete value.providers[0].profileOrder;
  delete value.providers[0].profileOrderStored;return value;};

function fixture(operation='check',responses=[ready()]) {
  const snapshot={disabled:true,runtime_version:'2026.10.1',system:'argus-ser5',profile_id:PROFILE,
    profile_exists:true,profile_valid:true,order_correct:true,gateway_config_sha256:'b'.repeat(64),
    session_id:SESSION,lifecycle_revision:REV,credential_sha256:'c'.repeat(64),
    shared_sha256:'d'.repeat(64),main_sha256:'e'.repeat(64)};
  const approval={schema_version:1,system:'argus-ser5',approved:true,operation,candidate_commit:COMMIT,
    setup_id:ID,gateway_config_sha256:snapshot.gateway_config_sha256,inspection_sha256:snapshotDigest(snapshot),
    session_id:SESSION,lifecycle_revision:REV,issued_at:999,expires:1100};
  const calls=[],records=[], clockState={now:1000};let claimed=false,connected=0;
  const store={assertUnused(){assert.equal(claimed,false,'already claimed');},claim(value){assert.equal(claimed,false);claimed=true;records.push(['claim',value]);},
    record:(kind,value)=>records.push([kind,value])};
  const client={async request(method,params,options){calls.push({method,params,options});const next=responses.shift();
    if(next instanceof Error)throw next;if(typeof next==='function')return next();return next;}};
  return {client,approval,operation,commit:COMMIT,store,preflight:async()=>structuredClone(snapshot),
    validateStatus:value=>JSON.stringify(value)===JSON.stringify(statusParams()),
    validateRefresh:value=>JSON.stringify(value)===JSON.stringify(refreshParams()),
    connect:async()=>{connected++;},clock:()=>clockState.now,snapshot,calls,records,clockState,
    get connected(){return connected;},get claimed(){return claimed;}};
}

test('read-only catalog gate uses exact agent, refresh false, no claim or pin',async()=>{
  const f=fixture();const result=await catalogPreflight(f);
  assert.equal(result.ok,true);assert.equal(f.claimed,false);assert.equal(f.calls.length,1);
  assert.deepEqual(f.calls[0].params,{agentId:'bmes-diagnostic',refresh:false});
  assert.equal(f.calls[0].method,'models.authStatus');assert.equal(result.pin_claim_created,false);
  assert.equal(result.model_calls,0);assert.equal(result.session_mutations,0);
});

test('missing cached dedicated profile blocks before a pin claim without implicit refresh',async()=>{
  const f=fixture('check',[stale()]);const result=await catalogPreflight(f);
  assert.equal(result.ok,false);assert.equal(result.catalog.reason,'dedicated_profile_missing');
  assert.equal(f.calls.length,1);assert.equal(f.claimed,false);
});

test('separately approved refresh claims once and validates returned catalog and preservation',async()=>{
  const f=fixture('refresh',[stale(),{refreshed:true},ready()]);const result=await catalogPreflight(f);
  assert.equal(result.ok,true);assert.equal(result.refreshed,true);
  assert.deepEqual(f.calls.map(c=>c.method),['models.authStatus','models.authRefresh','models.authStatus']);
  assert.deepEqual(f.calls[1].params,{operation:'update',agentId:'bmes-diagnostic'});
  assert.deepEqual(f.records.map(r=>r[0]),['claim','refreshed','result']);
  await assert.rejects(catalogPreflight(f),/already claimed/);
  assert.equal(f.calls.length,3);
});

test('already-ready catalog avoids an unnecessary approved refresh',async()=>{
  const f=fixture('refresh');const result=await catalogPreflight(f);
  assert.equal(result.ok,true);assert.equal(result.refreshed,false);assert.equal(f.claimed,false);
  assert.deepEqual(f.calls.map(c=>c.method),['models.authStatus']);
});

test('unavailable prepared snapshot can be separately refreshed',async()=>{
  const f=fixture('refresh',[{ts:1000000,providers:[],unavailable:{code:'PREPARED_MODEL_AUTH_UNAVAILABLE'}},
    {refreshed:true},ready()]);
  assert.equal((await catalogPreflight(f)).ok,true);
});

test('profile/provider/order ambiguity, inheritance, fallback and malformed status fail closed',()=>{
  const mutations=[s=>s.providers[0].profiles[0].source='inherited',s=>s.providers[0].profiles[0].type='oauth',
    s=>s.providers[0].profiles[0].status='expired',s=>s.providers[0].profiles[0].reasonCode='setup_inactive',
    s=>s.providers[0].profileOrder.push('anthropic:manual'),s=>s.providers[0].profileOrderStored=false,
    s=>s.providers[0].profileOrderLocked='auth-config',s=>s.providers[0].authProvider='xai',
    s=>s.providers.push(structuredClone(s.providers[0])),s=>s.providers[0].profiles.push(s.providers[0].profiles[0]),
    s=>s.ts=1002000,s=>s.ts=900000];
  for(const mutate of mutations){const status=ready();mutate(status);assert.equal(inspectCatalog(status,1000).ready,false);}
  assert.equal(inspectCatalog(null,1000).ready,false);
});

test('contradictory catalog never triggers automatic repair by refresh',async()=>{
  const value=ready();value.providers[0].profileOrder=['anthropic:manual'];
  const f=fixture('refresh',[value]);await assert.rejects(catalogPreflight(f),/contradiction/);
  assert.equal(f.claimed,false);assert.equal(f.calls.length,1);
});

test('saved profile/order, host, config or credential drift blocks before connection',async()=>{
  for(const change of [{disabled:false},{runtime_version:'2026.9.3'},{system:'sentry-ser5'},
    {profile_valid:false},{order_correct:false},{profile_exists:false},{credential_sha256:'f'.repeat(64)},
    {gateway_config_sha256:'f'.repeat(64)},{main_sha256:'f'.repeat(64)}]){
    const f=fixture();f.preflight=async()=>({...f.snapshot,...change});
    await assert.rejects(catalogPreflight(f),/binding_or_preservation_drift/);
    assert.equal(f.connected,0);assert.equal(f.calls.length,0);
  }
});

test('unsupported schema is rejected before connection or durable allowance',async()=>{
  const f=fixture('refresh');f.validateRefresh=()=>false;
  await assert.rejects(catalogPreflight(f),/schema_mismatch/);assert.equal(f.connected,0);assert.equal(f.claimed,false);
});

test('timeout or auth failure on refresh retains unknown claim and never retries',async()=>{
  for(const message of ['timeout secret-placeholder','authentication secret-placeholder']){
    const f=fixture('refresh',[stale(),new Error(message)]);
    await assert.rejects(catalogPreflight(f),error=>error.message==='catalog_refresh_unverified_claim_retained');
    assert.deepEqual(f.records.map(r=>r[0]),['claim','unknown']);
    assert.equal(f.calls.length,2);assert.ok(!JSON.stringify(f.records).includes('secret-placeholder'));
    await assert.rejects(catalogPreflight(f),/already claimed/);assert.equal(f.calls.length,2);
  }
});

test('read-only status failure makes no claim and never invokes refresh',async()=>{
  const f=fixture('refresh',[new Error('auth unavailable')]);
  await assert.rejects(catalogPreflight(f));assert.equal(f.claimed,false);assert.equal(f.calls.length,1);
});

test('post-refresh still-missing status, malformed receipt or drift remains unknown',async()=>{
  for(const responses of [[stale(),{refreshed:true},stale()],[stale(),{refreshed:false}],
    [stale(),{refreshed:true,unexpected:true}]]){
    const f=fixture('refresh',responses);await assert.rejects(catalogPreflight(f),/claim_retained/);
    assert.equal(f.records.at(-1)[0],'unknown');assert.equal(f.claimed,true);
  }
  const f=fixture('refresh',[stale(),()=>{f.snapshot.shared_sha256='f'.repeat(64);return {refreshed:true};}]);
  await assert.rejects(catalogPreflight(f),/claim_retained/);assert.equal(f.calls.length,2);
});

test('absolute deadline and approval expiry never extend during refresh',async()=>{
  const f=fixture('refresh',[stale(),()=>{f.clockState.now=1046;return {refreshed:true};}]);
  await assert.rejects(catalogPreflight(f),/claim_retained/);
  assert.equal(f.records[0][1].deadline,1045);assert.equal(f.calls.length,2);
  for(const change of [{expires:1000},{issued_at:1001},{expires:2000},{system:'sentry-ser5'},
    {candidate_commit:'b'.repeat(40)},{operation:'pin'}]){
    const g=fixture();Object.assign(g.approval,change);assert.throws(()=>validateApproval(g.approval,g.operation,COMMIT,1000));
  }
});

test('output strips unrelated provider identity/account/secret metadata',async()=>{
  const status=ready();status.providers[0].apiKey={value:'secret-placeholder'};
  status.providers[0].profiles[0].email='private@example.invalid';
  const result=await catalogPreflight(fixture('check',[status]));
  assert.ok(!JSON.stringify(result).includes('secret-placeholder'));assert.ok(!JSON.stringify(result).includes('private@'));
});

test('file claims survive restart, refuse symlinks and remain private',()=>{
  const root=fs.mkdtempSync(path.join(os.tmpdir(),'bmes-catalog-test-'));fs.chmodSync(root,0o700);
  try{
    const store=catalogStore(root,ID);store.assertUnused();store.claim({outcome:'unknown'});
    const reloaded=catalogStore(root,ID);assert.throws(()=>reloaded.assertUnused(),/already_claimed/);
    assert.throws(()=>reloaded.claim({outcome:'new'}));
    assert.equal(fs.statSync(path.join(root,'catalog-'+ID+'.claim.json')).mode&0o777,0o600);
    fs.symlinkSync(root,path.join(root,'linked'));assert.throws(()=>catalogStore(path.join(root,'linked'),ID),/unprotected/);
  }finally{fs.rmSync(root,{recursive:true});}
});

test('actual pin implementation cannot claim before the catalog passes',async()=>{
  const f=fixture('check',[stale()]);let pinClaims=0;
  const setup={client:f.client,commit:COMMIT,operation:'pin',approval:{...f.approval,operation:'pin'},
    store:{claim(){pinClaims++;},record(){}},validateCreate:()=>true,validatePatch:()=>true,clock:f.clock,
    preflight:async()=>({disabled:true,gateway_config_sha256:f.approval.gateway_config_sha256,
      session:{exists:true,session_id:SESSION,lifecycle_revision:REV}})};
  await assert.rejects(setupSessionWithCatalog({catalog:f,setup}),/catalog_not_ready_no_pin_claim/);
  assert.equal(pinClaims,0);assert.deepEqual(f.calls.map(c=>c.method),['models.authStatus']);
});

test('successful catalog composes with the original restricted pin and tool proof',async()=>{
  const patched={ok:true,key:SESSION_KEY,resolved:{modelProvider:'anthropic',model:'claude-sonnet-5-5'},
    entry:{sessionId:SESSION,lifecycleRevision:REV,providerOverride:'anthropic',modelOverride:'claude-sonnet-5-5',
      modelOverrideSource:'user',agentRuntimeOverride:'openclaw',sendPolicy:'deny',inheritedToolPolicyVersion:1,
      inheritedToolDeny:['*'],toolOverrides:{webSearch:false},authProfileOverride:PROFILE,authProfileOverrideSource:'user'}};
  const f=fixture('check',[ready(),patched,{agentId:'bmes-diagnostic',groups:[]}]);const pinRecords=[];
  const setup={client:f.client,commit:COMMIT,operation:'pin',approval:{...f.approval,operation:'pin'},
    store:{claim(value){assert.equal(f.calls.length,1);pinRecords.push(['claim',value]);},record:(kind,value)=>pinRecords.push([kind,value])},
    validateCreate:()=>true,validatePatch:()=>true,clock:f.clock,
    preflight:async()=>({disabled:true,gateway_config_sha256:f.approval.gateway_config_sha256,
      session:{exists:true,session_id:SESSION,lifecycle_revision:REV}})};
  assert.equal((await setupSessionWithCatalog({catalog:f,setup})).profile_pinned,true);
  assert.deepEqual(f.calls.map(c=>c.method),['models.authStatus','sessions.patch','tools.effective']);
  assert.equal(f.connected,1);assert.deepEqual(pinRecords.map(r=>r[0]),['claim','restricted','result']);
  const changed={...setup,approval:{...setup.approval,session_id:ID}};
  await assert.rejects(setupSessionWithCatalog({catalog:f,setup:changed}),/scope_mismatch/);
});
