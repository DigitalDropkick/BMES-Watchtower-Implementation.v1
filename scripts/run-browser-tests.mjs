// Isolated loopback Worker with synthetic users. Never reads or overwrites the
// developer's .dev.vars, Cloudflare runtime secrets, or production configuration.
import { spawn } from 'node:child_process';
import { createServer } from 'node:net';
import { request } from 'node:https';
import { randomBytes } from 'node:crypto';
import { mkdirSync, mkdtempSync, readFileSync, writeFileSync, openSync, closeSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { resolve } from 'node:path';
import { once } from 'node:events';

const root = fileURLToPath(new URL('../', import.meta.url));
const runs = resolve(root, '.local/browser-runs');
mkdirSync(runs, { recursive: true, mode: 0o700 });
const run = mkdtempSync(resolve(runs, 'run-'));
const listener = createServer(); listener.listen(0, '127.0.0.1'); await once(listener, 'listening');
const port = listener.address().port; await new Promise(resolve => listener.close(resolve));
const base = `https://127.0.0.1:${port}`;
const vars = {
  APP_ORIGIN: base, TELEGRAM_CLIENT_ID: '123456', SESSION_SECRET: randomBytes(48).toString('base64url'),
  AUTHORIZED_USERS_JSON: JSON.stringify({
    '101': { tenant: 'bmes', role: 'viewer', enabled: true, systems: ['argus', 'sentry', 'ranger'] },
    '102': { tenant: 'bmes', role: 'station', enabled: true, systems: ['sentry'] },
    '104': { tenant: 'bmes', role: 'admin', enabled: true, systems: ['argus', 'sentry', 'ranger'] }
  })
};
const configuration = JSON.parse(readFileSync(resolve(root, 'wrangler.jsonc'), 'utf8'));
configuration.main = resolve(root, configuration.main);
configuration.assets.directory = resolve(root, configuration.assets.directory);
configuration.vars = vars;
delete configuration.$schema;
writeFileSync(resolve(run, 'wrangler.json'), JSON.stringify(configuration), { mode: 0o600 });
writeFileSync(resolve(run, 'browser-env.json'), JSON.stringify(vars), { mode: 0o600 });
const log = openSync(resolve(run, 'wrangler.log'), 'w', 0o600);
const worker = spawn(process.execPath, [resolve(root, 'node_modules/wrangler/bin/wrangler.js'), 'dev', '--config', resolve(run, 'wrangler.json'), '--local', '--ip', '127.0.0.1', '--port', String(port), '--inspector-port', '0', '--local-protocol', 'https', '--log-level', 'warn'], {
  cwd: run, env: { ...process.env, WRANGLER_SEND_METRICS: 'false' }, stdio: ['ignore', log, log]
});
closeSync(log);
const workerStopped = once(worker, 'exit');
const shutdown = () => worker.kill('SIGTERM');
process.once('SIGINT', shutdown); process.once('SIGTERM', shutdown);
try {
  let ready = false;
  for (let attempt = 0; attempt < 100; attempt++) {
    if (worker.exitCode !== null) throw new Error(`Local Worker exited; inspect ${run}/wrangler.log`);
    ready = await new Promise(resolve => {
      // Self-signed TLS exception applies only to this generated loopback test.
      const req = request(base + '/api/config', { rejectUnauthorized: false, timeout: 500 }, res => {
        let body = ''; res.on('data', chunk => { body += chunk; });
        res.on('end', () => { try { resolve(res.statusCode === 200 && JSON.parse(body).signInAvailable === true); } catch { resolve(false); } });
      });
      req.on('error', () => resolve(false)); req.on('timeout', () => { req.destroy(); resolve(false); }); req.end();
    });
    if (ready) break;
    await new Promise(resolve => setTimeout(resolve, 300));
  }
  if (!ready) throw new Error(`Local Worker did not become ready; inspect ${run}/wrangler.log`);
  const tests = spawn(process.execPath, [resolve(root, 'scripts/browser-smoke.mjs')], {
    cwd: root, env: { ...process.env, BMES_BROWSER_ENV: resolve(run, 'browser-env.json'), BMES_BROWSER_OUTPUT: run }, stdio: 'inherit'
  });
  const [code] = await once(tests, 'exit');
  process.exitCode = code ?? 1;
} finally {
  shutdown(); await workerStopped;
  console.log(`Local browser evidence: ${run}`);
}
