import test from 'node:test';
import assert from 'node:assert/strict';
import {investigate} from '../openclaw_gateway.mjs';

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
