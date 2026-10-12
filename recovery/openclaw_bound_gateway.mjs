// Separately reviewed 2026.10.1 contract. No credential creation or CLI fallback.
import fs from 'node:fs';
import path from 'node:path';
import {spawnSync} from 'node:child_process';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {assertToolFree, runtimeDisabled} from './openclaw_gateway.mjs';

export function checkBinding(config, root) {
  if (config.binding_file !== path.join(root, 'maintenance/diagnostic-binding.json')
      || !/^[a-f0-9]{64}$/.test(config.binding_sha256 ?? '')) throw new Error('binding path');
  const result = spawnSync('/usr/bin/python3', ['-B', '-m', 'recovery.diagnostic_binding',
    '--binding', config.binding_file, '--expected-digest', config.binding_sha256],
  {cwd: root, encoding: 'utf8', timeout: 10000, maxBuffer: 8192,
    env: {PATH: '/usr/bin:/bin', HOME: '/home/bmess-ii', LANG: 'C.UTF-8'}});
  if (result.error || result.status !== 0) throw new Error('binding rejected');
  return JSON.parse(result.stdout);
}

export function assertBinding(b, config, job) {
  if (b?.valid !== true || b.contract !== 'openclaw-2026.10.1-bmes-v1'
      || b.runtime_version !== '2026.10.1' || b.agent_runtime !== 'openclaw'
      || b.agent_id !== 'bmes-diagnostic' || config.agent_id !== b.agent_id
      || b.session_key !== 'agent:bmes-diagnostic:subagent:bmes-recovery-diagnostics'
      || job.session_key !== b.session_key || b.session_id !== config.session_id
      || b.binding_sha256 !== config.binding_sha256
      || !b.lifecycle_revision || !b.provider || !b.model
      || b.profile_id !== b.provider + ':bmes-sentry-diagnostic') throw new Error('binding mismatch');
}

export function assertCompletion(result, binding, job) {
  const body = result?.result, meta = body?.meta, agent = meta?.agentMeta;
  const terminal = agent?.terminalReceipt, trace = meta?.executionTrace;
  if (result?.runId !== job.run_id || result.status !== 'ok' || !meta || meta.error
      || meta.aborted || meta.replayInvalid || meta.yielded || meta.continuationPending
      || (meta.pendingToolCalls?.length ?? 0) !== 0
      || agent?.provider !== binding.provider || agent.model !== binding.model
      || agent.agentHarnessId !== 'openclaw' || agent.providerRefusal || agent.credentialSource?.kind !== 'profile'
      || terminal?.runId !== job.run_id || !agent.sessionId || terminal.sessionId !== agent.sessionId
      || terminal.requested?.provider !== binding.provider || terminal.requested?.model !== binding.model
      || terminal.effective?.provider !== binding.provider || terminal.effective?.model !== binding.model
      || terminal.effective?.responseModel !== binding.model || terminal.rerouted !== false
      || !Array.isArray(terminal.successfulToolNames) || terminal.successfulToolNames.length
      || terminal.sourceReplyDelivered === true || body.sourceReplyDeliveryState === 'delivered'
      || trace?.runner !== 'embedded' || trace.fallbackUsed !== false
      || trace.winnerProvider !== binding.provider || trace.winnerModel !== binding.model
      || !Array.isArray(trace.attempts) || trace.attempts.length !== 1
      || trace.attempts.some(a => a.provider !== binding.provider || a.model !== binding.model || a.result !== 'success')) {
    throw new Error('unverified runtime completion');
  }
  const payloads = body.payloads;
  if (!Array.isArray(payloads) || payloads.length !== 1 || payloads[0].isError
      || payloads[0].isReasoning || typeof payloads[0].text !== 'string'
      || Buffer.byteLength(payloads[0].text) > 4096) throw new Error('invalid payload');
  return JSON.parse(payloads[0].text);
}

export async function investigate(client, envelope, emit, bindingCheck, clock = () => Date.now()/1000) {
  const {job, config, prompt} = envelope;
  const remaining = () => Math.floor((Math.min(job.expires, job.deadline) - clock())*1000);
  if (remaining() < 2000) throw new Error('expired');
  const first = await bindingCheck();
  assertBinding(first, config, job);
  const inventory = await client.request('tools.effective', {
    sessionKey: job.session_key, agentId: config.agent_id,
  }, {timeoutMs: Math.min(5000, remaining())});
  if (inventory && 'notices' in inventory && !Array.isArray(inventory.notices)) throw new Error('unknown inventory notices');
  assertToolFree(inventory, job, config.agent_id);
  const verify = async () => {
    const current = await bindingCheck();
    assertBinding(current, config, job);
    if (JSON.stringify(current) !== JSON.stringify(first)) throw new Error('binding changed');
    if (remaining() < 1000) throw new Error('expired');
  };
  await verify();
  let accepted = false, acceptanceFailed = false;
  const result = await client.request('agent', {
    message: prompt, agentId: config.agent_id, sessionKey: job.session_key,
    expectedExistingSessionId: first.session_id,
    expectedExistingSessionLifecycleRevision: first.lifecycle_revision,
    idempotencyKey: job.run_id, timeout: Math.max(1, Math.floor(remaining()/1000)-1),
    deliver: false, disableMessageTool: true, sessionEffects: 'internal', modelRun: true, promptMode: 'none',
    // No admin-only per-request model override: supported user session pins plus
    // dedicated agent-local singleton auth order supply the exact selection.
  }, {expectFinal: true, timeoutMs: remaining(), onAccepted: receipt => {
    if (accepted || receipt?.status !== 'accepted' || receipt.runId !== job.run_id
        || receipt.sessionKey !== job.session_key || receipt.agentId !== config.agent_id) {
      acceptanceFailed = true; throw new Error('acceptance mismatch');
    }
    accepted = true;
    emit({type: 'accepted', job: job.id, incident: job.incident, run_id: job.run_id, session_key: job.session_key});
  }});
  if (!accepted || acceptanceFailed || remaining() <= 0) throw new Error('unknown execution');
  const completion = assertCompletion(result, first, job);
  await verify();
  emit({type: 'result', result: completion}); // Python enforces the closed BMES schema.
}

async function main() {
  const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
  if (runtimeDisabled(root)) return;
  let input = '';
  for await (const chunk of process.stdin) {
    input += chunk;
    if (Buffer.byteLength(input) > 8192) throw new Error('input too large');
  }
  const envelope = JSON.parse(input), {config, job} = envelope;
  if (config.mode !== 'pilot' || config.approval !== true || config.tool_free_session_approved !== true) return;
  const pkg = '/home/bmess-ii/.npm-global/lib/node_modules/openclaw';
  if (config.package_root !== pkg || config.package_version !== '2026.10.1'
      || config.gateway_config !== '/home/bmess-ii/.openclaw/openclaw.json') throw new Error('unsupported installation');
  const verify = () => {
    if (runtimeDisabled(root)) throw new Error('disabled');
    return checkBinding(config, root);
  };
  assertBinding(verify(), config, job);
  // Gateway token stays in memory. No provider key is serialized into the job.
  const gateway = JSON.parse(fs.readFileSync(config.gateway_config, 'utf8')).gateway;
  const {GatewayClient} = await import(pathToFileURL(pkg+'/dist/plugin-sdk/gateway-runtime.js').href);
  let resolve, reject;
  const ready = new Promise((yes, no) => {resolve = yes; reject = no;});
  const client = new GatewayClient({url: 'ws://127.0.0.1:18789', token: gateway.auth.token,
    clientName: 'gateway-client', mode: 'backend', role: 'operator',
    scopes: ['operator.read', 'operator.write'], sharedStateMode: 'read-only', deviceIdentity: null,
    hostDeps: {logDebug() {}, logError() {}}, onHelloOk: resolve, onConnectError: reject});
  const timeout = setTimeout(() => {client.stop(); process.exit(1);}, Math.max(1, Math.min(job.expires, job.deadline)*1000-Date.now()));
  try {
    client.start(); await ready;
    await investigate(client, envelope, item => process.stdout.write(JSON.stringify(item)+'\n'), verify);
  } finally {
    clearTimeout(timeout); await client.stopAndWait({timeoutMs: 500});
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  console.log = console.info = console.warn = console.error = console.debug = () => {};
  main().catch(() => {process.exitCode = 1;});
}
