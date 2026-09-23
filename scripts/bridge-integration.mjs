// The deployed JS signing adapter talks to the real Python HTTP server and
// original Watchtower operations, using only disposable test databases/users.
import { spawn } from 'node:child_process';
import { once } from 'node:events';
import { createInterface } from 'node:readline';
import assert from 'node:assert/strict';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';
import { Miniflare } from 'miniflare';

const child = spawn('python3', ['bridge/tests/start_fixture.py'], { stdio: ['pipe', 'pipe', 'inherit'] });
const ended = once(child, 'exit');
const lines = createInterface({ input: child.stdout });
let runtime;
try {
  const [line] = await Promise.race([once(lines, 'line'), ended.then(() => { throw new Error('Fixture stopped before ready'); })]);
  const { port } = JSON.parse(line);
  const env = { WATCHTOWER_BRIDGE_SECRET: 'synthetic-bridge-test-key-never-used-in-production-12345', WATCHTOWER_BRIDGE_URL: 'https://watchtower.digital-dropkick.com/controls/v1/rpc' };
  const bundle = await build({ write: false, bundle: true, format: 'esm', platform: 'browser', target: 'es2022', stdin: {
    resolveDir: fileURLToPath(new URL('../', import.meta.url)),
    contents: `import { watchtower } from './src/watchtower.js';
      export default { async fetch(request) {
        const { actor, input } = await request.json();
        try { return Response.json(await watchtower(${JSON.stringify(env)}, actor, input,
          (_url, options) => fetch('http://127.0.0.1:${port}/controls/v1/rpc', options))); }
        catch (error) { return Response.json({ error: error.code }, { status: error.status || 500 }); }
      }};`
  }});
  runtime = new Miniflare({ workers: [{ config: {
    name: 'bridge-native-integration', compatibilityDate: '2026-09-23',
    manifest: { mainModule: 'index.js', modules: { 'index.js': { type: 'esm', contents: bundle.outputFiles[0].text } } }
  } }] });
  const watchtower = async (_env, actor, input) => {
    const response = await runtime.dispatchFetch('http://localhost', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ actor, input }) });
    const data = await response.json();
    if (!response.ok) throw Object.assign(new Error(data.error), { status: response.status, code: data.error });
    return data;
  };
  const admin = { id: '101', tenant: 'bmes', role: 'admin', systems: ['argus', 'sentry', 'ranger'] };
  const invoke = input => watchtower(env, admin, input);
  const catalog = await invoke({ command: 'describe' }); assert.equal(catalog.service, 'bmes-watchtower-bridge');
  const before = (await invoke({ command: 'system_status', system: 'sentry' })).data.system;
  const command = { command: 'begin_setup', system: 'sentry', requestId: crypto.randomUUID(), confirmed: true, expected: { state: before.state, cycleId: before.cycleId, revision: before.revision } };
  const result = await invoke(command); assert.equal(result.data.system.state, 'SETUP'); assert.equal(result.data.system.checks.length, 10);
  assert.deepEqual(await invoke(command), result, 'Retry must return the original result without repeating the operation');
  const review = await invoke({ command: 'review_setup', system: 'sentry' }); assert.equal(review.data.review.recordingVerified, false);
  await assert.rejects(invoke({ command: 'deploy', system: 'sentry', requestId: crypto.randomUUID(), confirmed: true, expected: { state: 'SETUP', cycleId: result.data.system.cycleId, revision: result.data.system.revision } }), { status: 409, code: 'fresh_recording_evidence_required' });
  const viewer = { ...admin, id: '102', role: 'viewer', systems: ['sentry'] };
  const overview = await watchtower(env, viewer, { command: 'overview' });
  assert.deepEqual(overview.data.systems.map(s => s.id), ['sentry']);
  console.log('PASS: Cloudflare workerd JS HMAC → Python HTTP → existing Watchtower functions; scoped reads, setup, idempotent retry and unsafe approval denial. Synthetic users/database only.');
} finally { if (runtime) await runtime.dispose(); lines.close(); child.stdin.end('stop\n'); await ended; }
