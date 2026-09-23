// The deployed JS signing adapter talks to the real Python HTTP server and
// original Watchtower operations, using only disposable test databases/users.
import { spawn } from 'node:child_process';
import { once } from 'node:events';
import { createInterface } from 'node:readline';
import assert from 'node:assert/strict';
import { watchtower } from '../src/watchtower.js';

const child = spawn('python3', ['bridge/tests/start_fixture.py'], { stdio: ['pipe', 'pipe', 'inherit'] });
const ended = once(child, 'exit');
const lines = createInterface({ input: child.stdout });
try {
  const [line] = await Promise.race([once(lines, 'line'), ended.then(() => { throw new Error('Fixture stopped before ready'); })]);
  const { port } = JSON.parse(line);
  const transport = (_url, options) => fetch(`http://127.0.0.1:${port}/controls/v1/rpc`, options);
  const env = { WATCHTOWER_BRIDGE_SECRET: 'synthetic-bridge-test-key-never-used-in-production-12345', WATCHTOWER_BRIDGE_URL: 'https://watchtower.digital-dropkick.com/controls/v1/rpc' };
  const admin = { id: '101', tenant: 'bmes', role: 'admin', systems: ['argus', 'sentry', 'ranger'] };
  const invoke = input => watchtower(env, admin, input, transport);
  const catalog = await invoke({ command: 'describe' }); assert.equal(catalog.service, 'bmes-watchtower-bridge');
  const before = (await invoke({ command: 'system_status', system: 'sentry' })).data.system;
  const command = { command: 'begin_setup', system: 'sentry', requestId: crypto.randomUUID(), confirmed: true, expected: { state: before.state, cycleId: before.cycleId, revision: before.revision } };
  const result = await invoke(command); assert.equal(result.data.system.state, 'SETUP'); assert.equal(result.data.system.checks.length, 10);
  assert.deepEqual(await invoke(command), result, 'Retry must return the original result without repeating the operation');
  const review = await invoke({ command: 'review_setup', system: 'sentry' }); assert.equal(review.data.review.recordingVerified, false);
  await assert.rejects(invoke({ command: 'deploy', system: 'sentry', requestId: crypto.randomUUID(), confirmed: true, expected: { state: 'SETUP', cycleId: result.data.system.cycleId, revision: result.data.system.revision } }), { status: 409, code: 'fresh_recording_evidence_required' });
  const viewer = { ...admin, id: '102', role: 'viewer', systems: ['sentry'] };
  const overview = await watchtower(env, viewer, { command: 'overview' }, transport);
  assert.deepEqual(overview.data.systems.map(s => s.id), ['sentry']);
  console.log('PASS: real JS HMAC → Python HTTP → existing Watchtower functions; scoped reads, setup, idempotent retry and unsafe approval denial. Synthetic users/database only.');
} finally { lines.close(); child.stdin.end('stop\n'); await ended; }
