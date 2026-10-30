// Exercises the production CLI orchestration seam, not an unused composition.
import test from 'node:test';
import assert from 'node:assert/strict';
import {executeSetupOperation,SESSION_KEY} from '../diagnostic_session_setup.mjs';
import {snapshotDigest,PROFILE} from '../diagnostic_catalog_preflight.mjs';

const commit='a'.repeat(40),root='/home/bmesecurity/diagnostic-candidates/'+commit;
const identity={session_id:'44c87f98-b1b9-44e8-8199-d89b11826962',lifecycle_revision:'fe1bd290-9bf7-45ce-bf9f-a8cad7ce2d5f'};

function fixture({operation='pin',stale=false}={}) {
  const trace=[];let claimed=false,exists=operation==='pin',connects=0;
  const approval={schema_version:1,system:'argus-ser5',approved:true,operation,candidate_commit:commit,
    setup_id:'23ead405-d792-4bde-b311-b70b79e10a72',gateway_config_sha256:'b'.repeat(64),
    issued_at:999,expires:1100,...(operation==='pin'?identity:{})};
  const snapshot={disabled:true,runtime_version:'2026.10.1',system:'argus-ser5',profile_id:PROFILE,
    profile_exists:true,profile_valid:true,order_correct:true,gateway_config_sha256:approval.gateway_config_sha256,
    ...identity,credential_sha256:'c'.repeat(64),main_sha256:'d'.repeat(64),shared_sha256:'e'.repeat(64)};
  const catalogApproval={...approval,operation:'check',setup_id:'7a067065-c2ac-4d2e-b2e8-e4a6be88652b',
    ...identity,inspection_sha256:snapshotDigest(snapshot)};
  const result=()=>({ok:true,key:SESSION_KEY,sessionId:identity.session_id,runStarted:false,
    resolved:{modelProvider:'anthropic',model:'claude-sonnet-5-5'},entry:{sessionId:identity.session_id,
      lifecycleRevision:identity.lifecycle_revision,providerOverride:'anthropic',modelOverride:'claude-sonnet-5-5',
      modelOverrideSource:'user',agentRuntimeOverride:'openclaw',sendPolicy:'deny',inheritedToolPolicyVersion:1,
      inheritedToolDeny:['*'],toolOverrides:{webSearch:false},...(operation==='pin'?{
        authProfileOverride:PROFILE,authProfileOverrideSource:'user'}:{})}});
  const context={approval:catalogApproval,preflight:async()=>structuredClone(snapshot),
    validateStatus:()=>true,validateRefresh:()=>true};
  const client={async request(method){trace.push(method);
    if(method==='models.authStatus'){
      assert.equal(claimed,false);
      return {ts:1000000,providers:[{provider:'anthropic',authProvider:'anthropic',
        profiles:stale?[]:[{profileId:PROFILE,source:'saved',type:'api_key',status:'static'}],
        profileOrder:[PROFILE],profileOrderStored:true}]};
    }
    assert.equal(claimed,true);
    if(method==='sessions.create'){exists=true;return result();}
    if(method==='sessions.patch')return result();
    assert.equal(method,'tools.effective');return {agentId:'bmes-diagnostic',groups:[]};
  }};
  const setup={root,client,approval,operation,commit,clock:()=>1000,
    store:{claim(){assert.equal(claimed,false);claimed=true;trace.push('pin-or-create-claim');},record(){}},
    preflight:async()=>({disabled:true,gateway_config_sha256:approval.gateway_config_sha256,
      session:exists?{exists:true,...identity}:{exists:false}}),
    validateCreate:()=>true,validatePatch:()=>true,
    connect:async()=>{connects++;trace.push('connect');},
    loadCatalogContext:async(actualRoot,actualOperation)=>{
      assert.equal(actualRoot,root);assert.equal(actualOperation,'check');trace.push('protected-catalog-context');return context;}};
  return {setup,context,snapshot,trace,get claimed(){return claimed;},get connects(){return connects;}};
}

test('actual pin CLI loads protected context, checks catalog, then claims and pins once',async()=>{
  const f=fixture();assert.equal((await executeSetupOperation(f.setup)).profile_pinned,true);
  assert.deepEqual(f.trace,['protected-catalog-context','connect','models.authStatus','pin-or-create-claim','sessions.patch','tools.effective']);
  assert.equal(f.connects,1);
});

test('actual pin CLI stale catalog leaves pin allowance unclaimed and performs no refresh',async()=>{
  const f=fixture({stale:true});await assert.rejects(executeSetupOperation(f.setup),/catalog_not_ready_no_pin_claim/);
  assert.equal(f.claimed,false);assert.deepEqual(f.trace,['protected-catalog-context','connect','models.authStatus']);
});

test('missing protected catalog approval blocks CLI before connection or pin claim',async()=>{
  const f=fixture();f.setup.loadCatalogContext=async()=>{throw Error('missing_root_owned_approval');};
  await assert.rejects(executeSetupOperation(f.setup),/missing_root_owned_approval/);
  assert.deepEqual(f.trace,[]);assert.equal(f.claimed,false);
});

test('wrong catalog approval identity, operation, client or candidate blocks pin',async()=>{
  for(const mutate of [f=>f.context.approval.session_id='7a067065-c2ac-4d2e-b2e8-e4a6be88652b',
    f=>f.context.approval.lifecycle_revision='7a067065-c2ac-4d2e-b2e8-e4a6be88652b',
    f=>f.context.approval.operation='refresh',f=>f.context.approval.candidate_commit='f'.repeat(40),
    f=>f.setup.root='/home/bmesecurity/diagnostic-candidates/'+'f'.repeat(40)]){
    const f=fixture();mutate(f);await assert.rejects(executeSetupOperation(f.setup));assert.equal(f.claimed,false);
    assert.equal(f.connects,0);
  }
});

test('local profile/store drift and actual schema mismatch block CLI before claim',async()=>{
  for(const mutate of [f=>f.snapshot.profile_valid=false,f=>f.snapshot.shared_sha256='f'.repeat(64),
    f=>f.context.validateStatus=()=>false]){
    const f=fixture();mutate(f);await assert.rejects(executeSetupOperation(f.setup));
    assert.equal(f.claimed,false);assert.equal(f.connects,0);
  }
});

test('creation remains supported without a catalog or credential profile existing yet',async()=>{
  const f=fixture({operation:'create'});f.setup.loadCatalogContext=async()=>{throw Error('must_not_load_catalog');};
  const result=await executeSetupOperation(f.setup);assert.equal(result.run_started,false);
  assert.deepEqual(f.trace,['pin-or-create-claim','connect','sessions.create','sessions.patch','tools.effective']);
});

test('pin unknown execution retains original claim; catalog wrapper cannot replenish it',async()=>{
  const f=fixture();const original=f.setup.client.request.bind(f.setup.client);
  f.setup.client.request=async method=>{if(method==='sessions.patch'){f.trace.push(method);throw Error('timeout');}return original(method);};
  await assert.rejects(executeSetupOperation(f.setup),/claim_retained/);assert.equal(f.claimed,true);
  const claimCount=f.trace.filter(v=>v==='pin-or-create-claim').length;
  await assert.rejects(executeSetupOperation(f.setup));
  assert.equal(f.trace.filter(v=>v==='pin-or-create-claim').length,claimCount);
  assert.equal(f.trace.filter(v=>v==='sessions.patch').length,1);
});
