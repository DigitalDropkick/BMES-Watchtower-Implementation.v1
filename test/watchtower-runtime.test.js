import test from 'node:test';
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { once } from 'node:events';
import { createHmac } from 'node:crypto';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';
import { Miniflare } from 'miniflare';

test('Cloudflare runtime sends signed bridge reads and never follows redirects', async () => {
  const secret = 'synthetic-runtime-test-key-never-used-in-production-12345';
  const received = [];
  const server = createServer(async (request, response) => {
    let raw = '';
    for await (const chunk of request) raw += chunk;
    received.push({ path: request.url, raw, headers: request.headers });
    if (request.url.startsWith('/redirect/')) {
      response.writeHead(Number(request.url.split('/').pop()), { Location: '/must-not-receive-credentials' });
      response.end();
    } else {
      response.setHeader('Content-Type', 'application/json');
      response.end(JSON.stringify({ service: 'bmes-watchtower-bridge', protocol: 1, commands: [], observedAt: new Date().toISOString() }));
    }
  });
  server.listen(0, '127.0.0.1'); await once(server, 'listening');
  const port = server.address().port;
  let runtime;
  try {
    const bundle = await build({ write: false, bundle: true, format: 'esm', platform: 'browser', target: 'es2022', stdin: {
      resolveDir: fileURLToPath(new URL('../', import.meta.url)),
      contents: `import { watchtower } from './src/watchtower.js';
        export default { async fetch(request) {
          const path = new URL(request.url).pathname;
          const env = { WATCHTOWER_BRIDGE_SECRET: ${JSON.stringify(secret)}, WATCHTOWER_BRIDGE_URL: 'https://watchtower.digital-dropkick.com/controls/v1/rpc' };
          const user = { id: '101', tenant: 'bmes', role: 'viewer', systems: ['sentry'] };
          try {
            const result = await watchtower(env, user, { command: path === '/forbidden' ? 'deploy' : 'describe', system: 'sentry' },
              (_url, options) => fetch('http://127.0.0.1:${port}' + path, options));
            return Response.json(result);
          } catch (error) { return Response.json({ error: error.code }, { status: error.status || 500 }); }
        }};`
    }});
    runtime = new Miniflare({ workers: [{ config: {
      name: 'bridge-runtime-regression', compatibilityDate: '2026-09-23',
      manifest: { mainModule: 'index.js', modules: { 'index.js': { type: 'esm', contents: bundle.outputFiles[0].text } } }
    } }] });
    const result = await runtime.dispatchFetch('http://localhost/ok');
    assert.equal(result.status, 200, await result.clone().text());
    assert.equal((await result.json()).service, 'bmes-watchtower-bridge');
    assert.equal(received.length, 1);
    const { raw, headers } = received[0];
    const expected = createHmac('sha256', secret).update(`POST\n/controls/v1/rpc\n${headers['x-bmes-time']}\n${headers['x-bmes-nonce']}\n${raw}`).digest('hex');
    assert.equal(headers['x-bmes-signature'], expected);
    assert.deepEqual(JSON.parse(raw).actor, { id: '101', tenant: 'bmes', role: 'viewer', systems: ['sentry'] });
    for (const status of [301, 302, 303, 307, 308]) {
      const redirected = await runtime.dispatchFetch(`http://localhost/redirect/${status}`);
      assert.equal(redirected.status, 502);
      assert.equal((await redirected.json()).error, 'watchtower_redirect_refused');
    }
    assert.equal(received.length, 6, 'Redirect targets must receive no follow-up request');
    assert.ok(received.every(item => item.path !== '/must-not-receive-credentials'));
    assert.equal((await runtime.dispatchFetch('http://localhost/forbidden')).status, 403);
    assert.equal(received.length, 6, 'Viewer mutations must fail before transport');
  } finally {
    if (runtime) await runtime.dispose();
    await new Promise(resolve => server.close(resolve));
  }
});
