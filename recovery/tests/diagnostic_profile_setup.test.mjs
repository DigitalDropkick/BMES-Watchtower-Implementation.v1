import test from 'node:test';
import assert from 'node:assert/strict';
import crypto from 'node:crypto';
import {createProfile, sameBaseline, PROFILE, AGENT_DIR} from '../diagnostic_profile_setup.mjs';

const key = 'SYNTHETIC-KEY-ONLY';
function fixture() {
  const before = {system:'argus-ser5', profile_id:PROFILE, session_id:'session', lifecycle_revision:'revision',
    gateway_config_sha256:'config', plan_sha256:'plan', shared_sha256:'shared', main_sha256:'main',
    other_local_sha256:'local', other_state_sha256:'state', session_sha256:'sessionhash', profile_exists:false};
  const after = {...before, profile_exists:true, profile_valid:true, order_correct:true,
    credential_sha256:crypto.createHash('sha256').update(JSON.stringify({key,provider:'anthropic',type:'api_key'})).digest('hex')};
  const calls = [];
  const ops = {inspect:async phase => phase==='after'?after:before,
    reserve:async()=>calls.push('reserved'),
    upsert:async params=>{calls.push('write'); assert.equal(params.agentDir,AGENT_DIR);assert.equal(params.profileId,PROFILE);params.validateCurrentCredential(undefined);},
    order:async params=>{calls.push('order');assert.equal(params.agentDir,AGENT_DIR);assert.deepEqual(params.order,[PROFILE]);return {};},
    finish:async result=>calls.push(result)};
  return {before,after,calls,ops};
}

test('actual setup function creates only fixed local profile and records disabled result',async()=>{
  const {ops,calls}=fixture();const result=await createProfile(key,ops);
  assert.deepEqual(result,{status:'profile-created-disabled',profile_id:PROFILE});
  assert.deepEqual(calls.slice(0,3),['reserved','write','order']);
  assert.equal(calls[3].status,'profile-created-disabled');assert.ok(!JSON.stringify(calls).includes(key));
});
test('existing profile collision rejects under writer lock and retains unknown',async()=>{
  const {ops,calls}=fixture();ops.upsert=async p=>p.validateCurrentCredential({type:'api_key'});
  await assert.rejects(createProfile(key,ops));assert.equal(calls.at(-1).status,'unknown');assert.ok(!calls.includes('order'));
});
test('wrong host or already provisioned profile rejects before reservation',async()=>{
  for(const change of [{system:'sentry-ser5'},{profile_exists:true}]){
    const {ops,calls,before}=fixture();ops.inspect=async()=>({...before,...change});
    await assert.rejects(createProfile(key,ops));assert.deepEqual(calls,[]);
  }
});
test('global config/shared credentials/main state drift never reports success',async()=>{
  for(const field of ['gateway_config_sha256','shared_sha256','main_sha256','session_sha256']){
    const {ops,calls,after}=fixture();after[field]='changed';
    await assert.rejects(createProfile(key,ops));assert.equal(calls.at(-1).status,'unknown');
  }
});
test('partial write or order failure remains unknown without retry',async()=>{
  const {ops,calls}=fixture();let writes=0;ops.upsert=async()=>{writes++;};ops.order=async()=>{throw new Error(key);};
  await assert.rejects(createProfile(key,ops));assert.equal(writes,1);assert.equal(calls.at(-1).status,'unknown');
  assert.ok(!JSON.stringify(calls).includes(key));
});
test('wrong stored secret and lost singleton order reject completion',async()=>{
  for(const change of [{credential_sha256:'wrong'},{order_correct:false}]){
    const {ops,after}=fixture();Object.assign(after,change);await assert.rejects(createProfile(key,ops));
  }
});
test('concurrent registration drift blocks before any SDK mutation',async()=>{
  const {ops,before,calls}=fixture();ops.inspect=async phase=>phase==='staged'?{...before,plan_sha256:'changed'}:before;
  await assert.rejects(createProfile(key,ops));assert.equal(calls[0],'reserved');assert.equal(calls[1].status,'unknown');
  assert.ok(!calls.includes('write'));assert.equal(sameBaseline(before,{...before,system:'sentry-ser5'}),false);
});
