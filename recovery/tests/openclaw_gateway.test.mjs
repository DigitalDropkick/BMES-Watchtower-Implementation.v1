import test from 'node:test';
import assert from 'node:assert/strict';
import {investigate, runtimeDisabled} from '../openclaw_gateway.mjs';

test('Phase 3 respects its own controls while the consumed Phase 2 test remains disabled', () => {
  const old = '/home/bmess-ii/bmes-recovery-diagnostic';
  const current = '/home/bmess-ii/bmes-phase3';
  const markers = new Set([`${old}/DISABLED`, `${old}/state/DISABLED`]);
  const exists = name => markers.has(name);
  assert.equal(runtimeDisabled(old, exists), true);
  assert.equal(runtimeDisabled(current, exists), false);
  markers.add(`${current}/diagnostic-state/DISABLED`);
  assert.equal(runtimeDisabled(current, exists), true);
  markers.delete(`${current}/diagnostic-state/DISABLED`);
  markers.add(`${current}/DISABLED`);
  assert.equal(runtimeDisabled(current, exists), true);
  assert.throws(() => runtimeDisabled('/tmp/arbitrary-relay', exists));
});

test('Phase 3.1 uses only its own stops while both consumed pilots remain disabled', () => {
  const prior = ['/home/bmess-ii/bmes-recovery-diagnostic', '/home/bmess-ii/bmes-phase3'];
  const current = '/home/bmess-ii/bmes-phase31';
  const markers = new Set(prior.flatMap(root => [root+'/DISABLED', root+'/state/DISABLED', root+'/diagnostic-state/DISABLED']));
  const exists = name => markers.has(name);
  assert.equal(runtimeDisabled(current, exists), false);
  for (const marker of [current+'/DISABLED', current+'/diagnostic-state/DISABLED']) {
    markers.add(marker);
    assert.equal(runtimeDisabled(current, exists), true);
    markers.delete(marker);
  }
  assert.throws(() => runtimeDisabled('/home/bmess-ii/bmes-phase32', exists));
});

test('Repair pilot root has separate stops and cannot change consumed Phase 3.1', () => {
  const old = '/home/bmess-ii/bmes-phase31', root = '/home/bmess-ii/bmes-repair-pilot';
  const stops = new Set([old+'/DISABLED', old+'/diagnostic-state/DISABLED']);
  assert.equal(runtimeDisabled(old, p => stops.has(p)), true);
  assert.equal(runtimeDisabled(root, p => stops.has(p)), false);
  stops.add(root+'/diagnostic-state/DISABLED');
  assert.equal(runtimeDisabled(root, p => stops.has(p)), true);
  assert.equal(runtimeDisabled(old, p => stops.has(p)), true);
});

const envelope = {job: {id: 'job', incident: 'incident', run_id: 'job',
  session_key: 'agent:synthetic:bmes-recovery-diagnostics', expires: 1060, deadline: 1100},
config: {agent_id: 'synthetic', session_id: 'session'}, prompt: 'synthetic diagnostic'};

function client(overrides = {}) {
  const calls = [];
  return {calls, async request(method, params, opts) {
    calls.push({method, params, opts});
    if (method === 'tools.effective') return overrides.inventory ?? {agentId: 'synthetic', profile: 'full', groups: []};
    opts.onAccepted(overrides.receipt ?? {status: 'accepted', runId: 'job',
      sessionKey: envelope.job.session_key, agentId: 'synthetic'});
    return overrides.result ?? {status: 'ok', runId: 'job', result: {payloads: [{text: '{"synthetic":true}'}]}};
  }};
}

test('authenticated SDK seam dispatches bounded no-delivery agent job, acceptance then result', async () => {
  const c = client(), emitted = [];
  await investigate(c, envelope, x => emitted.push(x), () => 1000);
  assert.deepEqual(c.calls.map(x => x.method), ['tools.effective', 'agent']);
  const p = c.calls[1].params;
  assert.equal(p.deliver, false);
  assert.equal(p.disableMessageTool, true);
  assert.equal(p.promptMode, 'none');
  assert.equal(p.modelRun, true);
  assert.equal(p.expectedExistingSessionId, 'session');
  assert.equal(p.idempotencyKey, 'job');
  assert.equal(p.timeout, 59);
  assert.deepEqual(emitted.map(x => x.type), ['accepted', 'result']);
});

for (const inventory of [{}, {agentId: 'other', groups: []}, {agentId: 'synthetic', groups: [{}]},
  {agentId: 'synthetic', groups: [{tools: [{id: 'exec'}]}]},
  {agentId: 'synthetic', groups: [], notices: [{id: 'mcp-not-yet-connected'}]}]) {
  test(`tool boundary rejects ${JSON.stringify(inventory)}`, async () => {
    const c = client({inventory});
    await assert.rejects(investigate(c, envelope, () => assert.fail('must not emit'), () => 1000));
    assert.equal(c.calls.length, 1);
  });
}

test('unmatched acceptance cannot emit a result', async () => {
  await assert.rejects(investigate(client({receipt: {status: 'accepted', runId: 'wrong'}}),
    envelope, () => assert.fail('must not emit'), () => 1000));
});

test('unmatched final completion rejected after acceptance', async () => {
  const emitted = [];
  await assert.rejects(investigate(client({result: {status: 'ok', runId: 'wrong'}}),
    envelope, x => emitted.push(x), () => 1000));
  assert.equal(emitted.length, 1);
});

test('expired request makes no gateway call', async () => {
  const c = client();
  await assert.rejects(investigate(c, envelope, () => {}, () => 1060));
  assert.equal(c.calls.length, 0);
});

test('new pinned candidate uses its own diagnostic stops and refuses a guessed path', () => {
  const root = '/home/bmess-ii/repair-candidates/' + 'a'.repeat(40);
  assert.equal(runtimeDisabled(root, p => p === root + '/DISABLED'), true);
  assert.equal(runtimeDisabled(root, p => p === root + '/diagnostic-state/DISABLED'), true);
  assert.equal(runtimeDisabled(root, p => p.includes('bmes-phase31')), false);
  assert.throws(() => runtimeDisabled('/home/bmess-ii/repair-candidates/arbitrary', () => false));
});

test('Argus diagnostic candidate has independent stop markers without accepting repair roots',()=>{
  const root='/home/bmesecurity/diagnostic-candidates/'+'a'.repeat(40);
  const old='/home/bmess-ii/diagnostic-candidates/'+'a'.repeat(40);
  const markers=new Set([old+'/DISABLED',old+'/diagnostic-state/DISABLED']);
  assert.equal(runtimeDisabled(root,p=>markers.has(p)),false);
  for(const marker of [root+'/DISABLED',root+'/diagnostic-state/DISABLED']) {
    markers.add(marker);assert.equal(runtimeDisabled(root,p=>markers.has(p)),true);markers.delete(marker);
  }
  for(const bad of ['/home/bmesecurity/repair-candidates/'+'a'.repeat(40),
    '/home/bmesecurity/bmes-phase31','/home/bmesecurity/diagnostic-candidates/../'+'a'.repeat(40),
    '/home/bmesecurity/diagnostic-candidates/arbitrary']) assert.throws(()=>runtimeDisabled(bad,()=>false));
  assert.equal(runtimeDisabled(old,p=>markers.has(p)),true);
});
