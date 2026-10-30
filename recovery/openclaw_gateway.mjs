// Sentry-local OpenClaw 2026.9.3 SDK bridge. No dependency installation or CLI fallback.
import fs from 'node:fs';
import { pathToFileURL, fileURLToPath } from 'node:url';
import path from 'node:path';

export function assertToolFree(inventory, job, agentId) {
  if (!inventory || inventory.agentId !== agentId
      || !Array.isArray(inventory.groups) || (inventory.notices?.length ?? 0) !== 0) {
    throw new Error('unverified tool inventory');
  }
  // Fail closed on unrecognized inventory shapes and even a single exposed tool.
  for (const group of inventory.groups) {
    if (!Array.isArray(group.tools) || group.tools.length !== 0) throw new Error('tools available');
  }
}

export function runtimeDisabled(releaseRoot, exists = fs.existsSync) {
  const state = /^\/home\/(?:bmess-ii\/(?:repair|diagnostic)|bmesecurity\/diagnostic)-candidates\/[0-9a-f]{40}$/.test(releaseRoot)
    ? 'diagnostic-state' : new Map([
    ['/home/bmess-ii/bmes-recovery-diagnostic', 'state'],
    ['/home/bmess-ii/bmes-phase3', 'diagnostic-state'],
    ['/home/bmess-ii/bmes-phase31', 'diagnostic-state'],
    ['/home/bmess-ii/bmes-repair-pilot', 'diagnostic-state'],
  ]).get(releaseRoot);
  if (!state) throw new Error('unapproved relay installation');
  return exists(path.join(releaseRoot, 'DISABLED'))
    || exists(path.join(releaseRoot, state, 'DISABLED'));
}

export async function investigate(client, envelope, emit, clock = () => Date.now() / 1000) {
  const {job, config, prompt} = envelope;
  const remaining = () => Math.floor((Math.min(job.expires, job.deadline) - clock()) * 1000);
  if (remaining() < 1000) throw new Error('expired');
  const inventory = await client.request('tools.effective', {
    sessionKey: job.session_key, agentId: config.agent_id,
  }, {timeoutMs: Math.min(5000, remaining())});
  assertToolFree(inventory, job, config.agent_id);
  if (remaining() < 2000) throw new Error('expired');
  let accepted = false;
  const result = await client.request('agent', {
    message: prompt, agentId: config.agent_id, sessionKey: job.session_key,
    expectedExistingSessionId: config.session_id, idempotencyKey: job.run_id,
    timeout: Math.max(1, Math.floor(remaining() / 1000) - 1), deliver: false,
    disableMessageTool: true, sessionEffects: 'internal',
    // Installed 2026.9.3 builtin harness treats this as a raw model turn:
    // no tools, workspace bootstrap, or historical staff instructions. Inventory
    // checks alone have a race; the per-request restriction is also mandatory.
    modelRun: true, promptMode: 'none',
  }, {
    expectFinal: true, timeoutMs: remaining(),
    onAccepted: receipt => {
      if (accepted || receipt?.status !== 'accepted' || receipt.runId !== job.run_id
          || receipt.sessionKey !== job.session_key || receipt.agentId !== config.agent_id) {
        throw new Error('unmatched acceptance');
      }
      accepted = true;
      emit({type: 'accepted', job: job.id, incident: job.incident,
        run_id: job.run_id, session_key: job.session_key});
    },
  });
  if (!accepted || remaining() <= 0 || result?.runId !== job.run_id || result.status !== 'ok') {
    throw new Error('unmatched completion');
  }
  const payloads = result.result?.payloads;
  if (!Array.isArray(payloads) || payloads.length !== 1 || typeof payloads[0]?.text !== 'string'
      || payloads[0].text.length > 4096) throw new Error('unexpected result');
  // Python relay validates the closed schema before any model text crosses SSH.
  emit({type: 'result', result: JSON.parse(payloads[0].text)});
}

async function main() {
  const releaseRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
  if (runtimeDisabled(releaseRoot)) return;
  let input = '';
  for await (const chunk of process.stdin) {
    input += chunk;
    if (input.length > 8192) throw new Error('oversized input');
  }
  const envelope = JSON.parse(input);
  const {config, job} = envelope;
  if (config.mode !== 'pilot' || config.approval !== true || config.tool_free_session_approved !== true) return;
  const expectedRoot = '/home/bmess-ii/.npm-global/lib/node_modules/openclaw';
  if (config.package_root !== expectedRoot || config.package_version !== '2026.9.3'
      || config.gateway_config !== '/home/bmess-ii/.openclaw/openclaw.json'
      || typeof config.session_id !== 'string' || !config.session_id) throw new Error('unapproved installation');
  const pkg = JSON.parse(fs.readFileSync(`${expectedRoot}/package.json`, 'utf8'));
  if (pkg.version !== config.package_version) throw new Error('version changed');
  // Credential stays only in memory on Sentry. Never serialize it or put it in argv.
  const gateway = JSON.parse(fs.readFileSync(config.gateway_config, 'utf8')).gateway;
  if (gateway.bind !== 'loopback' || gateway.port !== 18789 || gateway.auth?.mode !== 'token'
      || typeof gateway.auth.token !== 'string' || !gateway.auth.token) throw new Error('unsupported authentication');
  const {GatewayClient} = await import(pathToFileURL(`${expectedRoot}/dist/plugin-sdk/gateway-runtime.js`).href);
  let readyResolve, readyReject;
  const ready = new Promise((resolve, reject) => {readyResolve = resolve; readyReject = reject;});
  const client = new GatewayClient({
    url: 'ws://127.0.0.1:18789', token: gateway.auth.token,
    clientName: 'gateway-client', mode: 'backend', role: 'operator',
    scopes: ['operator.read', 'operator.write'], sharedStateMode: 'read-only',
    deviceIdentity: null, hostDeps: {logDebug() {}, logError() {}},
    onHelloOk: readyResolve, onConnectError: readyReject,
  });
  const timeout = setTimeout(() => {client.stop(); process.exit(1);},
    Math.max(1, Math.min(job.expires, job.deadline) * 1000 - Date.now()));
  try {
    client.start();
    await ready;
    await investigate(client, envelope, item => process.stdout.write(`${JSON.stringify(item)}\n`));
  } finally {
    clearTimeout(timeout);
    await client.stopAndWait({timeoutMs: 500});
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  // Suppress SDK diagnostics; only protocol records are allowed on stdout.
  console.log = console.info = console.warn = console.error = console.debug = () => {};
  main().catch(() => {process.exitCode = 1;});
}
