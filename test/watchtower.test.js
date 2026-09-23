import test from 'node:test';
import assert from 'node:assert/strict';
import { createHmac } from 'node:crypto';
import { watchtower } from '../src/watchtower.js';
import app, { createApp } from '../src/index.js';
import { settings, signLocal, SESSION_COOKIE } from '../src/auth.js';

const url = 'https://watchtower.digital-dropkick.com/controls/v1/rpc';
const env = { WATCHTOWER_BRIDGE_SECRET: 'synthetic-test-bridge-key-not-production-12345', WATCHTOWER_BRIDGE_URL: url };
const user = { id: '101', tenant: 'bmes', role: 'viewer', systems: ['sentry'] };
const response = value => new Response(JSON.stringify({ observedAt: new Date().toISOString(), ...value }), { headers: { 'Content-Type': 'application/json' } });

test('bridge request signs the exact body and uses only server-verified identity', async () => {
  await watchtower(env, user, { command: 'system_status', system: 'sentry', actor: { id: '999', role: 'admin' }, url: 'https://evil.example' }, async (target, request) => {
    assert.equal(target, url); assert.equal(request.redirect, 'manual');
    const body = JSON.parse(request.body); assert.deepEqual(body.actor, user); assert.equal(body.url, undefined);
    const h = request.headers;
    const expected = createHmac('sha256', env.WATCHTOWER_BRIDGE_SECRET).update(`POST\n/controls/v1/rpc\n${h['X-BMES-Time']}\n${h['X-BMES-Nonce']}\n${request.body}`).digest('hex');
    assert.equal(h['X-BMES-Signature'], expected);
    return response({ command: 'system_status', data: {} });
  });
});

test('unconfigured transport, wrong target, out-of-scope and staff mutations fail before network', async () => {
  let requests = 0; const transport = async () => { requests++; return response({}); };
  for (const config of [{}, { ...env, WATCHTOWER_BRIDGE_URL: 'https://other.example/' }]) await assert.rejects(watchtower(config, user, { command: 'overview' }, transport), { status: 503 });
  await assert.rejects(watchtower(env, user, { command: 'system_status', system: 'argus' }, transport), { status: 403 });
  for (const command of ['deploy', 'teardown', 'set_check', 'delivery']) await assert.rejects(watchtower(env, user, { command, system: 'sentry' }, transport), { status: 403 });
  assert.equal(requests, 0);
});

test('backend faults, stale results and unexpected service identity are not presented as connected', async () => {
  await assert.rejects(watchtower(env, user, { command: 'describe' }, async () => response({ service: 'wrong', protocol: 1, commands: [] })), { status: 502 });
  await assert.rejects(watchtower(env, user, { command: 'overview' }, async () => new Response(JSON.stringify({ observedAt: '2020-01-01T00:00:00Z' }))), { status: 502 });
  await assert.rejects(watchtower(env, user, { command: 'overview' }, async () => { throw new Error('network unreachable'); }), { status: 503 });
  await assert.rejects(watchtower(env, { ...user, role: 'admin' }, { command: 'deploy', system: 'sentry' }, async () => new Response(JSON.stringify({ error: 'fresh_recording_evidence_required' }), { status: 409 })), { status: 409, code: 'fresh_recording_evidence_required' });
});

test('new Worker endpoints require session and reject cross-origin commands', async () => {
  const origin = 'https://control.example.test';
  const config = { ...env, APP_ORIGIN: origin, SESSION_SECRET: 'synthetic-session-key-at-least-32-bytes', TELEGRAM_CLIENT_ID: '123456', AUTHORIZED_USERS_JSON: JSON.stringify({ '101': { ...user, enabled: true } }) };
  for (const path of ['/api/watchtower', '/api/watchtower/actions']) assert.equal((await app.fetch(new Request(origin + path), config)).status, 401);
  const token = await signLocal(settings(config), 'bmes-session', { sub: '101' }, 1800);
  const result = await app.fetch(new Request(origin + '/api/watchtower/actions', { method: 'POST', headers: { Cookie: `${SESSION_COOKIE}=${token}`, Origin: 'https://evil.example', 'Content-Type': 'application/json' }, body: JSON.stringify({ command: 'overview' }) }), config);
  assert.equal(result.status, 403);
});

test('case cards show only scoped real backend reports and clear status when the connection fails', async () => {
  const origin = 'https://control.example.test';
  const config = { ...env, APP_ORIGIN: origin, SESSION_SECRET: 'synthetic-session-key-at-least-32-bytes', TELEGRAM_CLIENT_ID: '123456', AUTHORIZED_USERS_JSON: JSON.stringify({ '101': { ...user, enabled: true } }) };
  const token = await signLocal(settings(config), 'bmes-session', { sub: '101' }, 1800);
  const request = () => new Request(origin + '/api/systems', { headers: { Cookie: `${SESSION_COOKIE}=${token}` } });
  const report = { command: 'overview', data: { systems: [{ id: 'sentry', state: 'SETUP', recording: { verified: false, observedAt: null } }] } };
  let unavailable = false;
  const worker = createApp(undefined, async () => { if (unavailable) throw new Error('disconnected'); return response(report); });
  let result = await (await worker.fetch(request(), config)).json();
  assert.equal(result.backend.state, 'connected'); assert.equal(result.systems[0].status.label, 'Recorded: setup');
  assert.equal(result.systems[0].recording, 'Not verified'); assert.equal(result.systems[0].overnight, 'Not verified');
  report.data.systems.push({ id: 'argus', state: 'DEPLOYED', recording: { verified: true } });
  result = await (await worker.fetch(request(), config)).json();
  assert.equal(result.backend.state, 'not_connected'); assert.equal(result.systems.length, 1);
  unavailable = true;
  result = await (await worker.fetch(request(), config)).json();
  assert.equal(result.backend.state, 'not_connected'); assert.equal(result.systems[0].status.state, 'not_verified');
  const revoked = createApp(undefined, async () => new Response(JSON.stringify({ error: 'not_authorized' }), { status: 403 }));
  assert.equal((await revoked.fetch(request(), config)).status, 403);
});
