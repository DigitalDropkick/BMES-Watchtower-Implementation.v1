// Create one Argus-local API-key profile through pinned runtime write helpers.
// No provider request, model invocation, Gateway refresh or execution allowance.
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import {spawnSync} from 'node:child_process';
import {fileURLToPath, pathToFileURL} from 'node:url';

export const PROFILE = 'anthropic:bmes-argus-diagnostic';
export const AGENT_DIR = '/home/bmesecurity/.openclaw/agents/bmes-diagnostic/agent';
const PACKAGE = '/home/bmesecurity/.npm-global/lib/node_modules/openclaw';
const invariants = ['system', 'profile_id', 'session_id', 'lifecycle_revision', 'gateway_config_sha256',
  'plan_sha256', 'shared_sha256', 'main_sha256', 'other_local_sha256', 'other_state_sha256', 'session_sha256'];

function require(ok) {if (!ok) throw new Error('profile setup rejected');}
export function sameBaseline(before, after) {
  return invariants.every(k => typeof before[k] === 'string' && before[k] === after[k]);
}

export async function createProfile(key, ops) {
  require(typeof key === 'string' && key.length >= 16 && key.length <= 4096 && !/\s/.test(key));
  const before = await ops.inspect('before');
  require(before.system === 'argus-ser5' && before.profile_id === PROFILE && before.profile_exists === false);
  await ops.reserve(before); // Durable unknown before the first credential mutation.
  let status = 'unknown';
  try {
    require(sameBaseline(before, await ops.inspect('staged')));
    await ops.upsert({agentDir: AGENT_DIR, profileId: PROFILE,
      credential: {type: 'api_key', provider: 'anthropic', key},
      validateCurrentCredential(existing) {require(existing === undefined);}});
    const updated = await ops.order({agentDir: AGENT_DIR, provider: 'anthropic', order: [PROFILE]});
    require(updated !== null && updated !== false && updated !== undefined);
    const after = await ops.inspect('after');
    const expected = crypto.createHash('sha256').update(JSON.stringify({key, provider: 'anthropic', type: 'api_key'})).digest('hex');
    require(sameBaseline(before, after) && after.profile_exists === true && after.profile_valid === true
      && after.order_correct === true && after.credential_sha256 === expected);
    status = 'profile-created-disabled';
    return {status, profile_id: PROFILE};
  } finally {
    // Preserve partial/ambiguous writes and forbid automatic repeat; never delete credentials.
    await ops.finish({status, profile_id: PROFILE, plan_sha256: before.plan_sha256,
      preservation_verified: status === 'profile-created-disabled'});
  }
}

function inspect(root, phase) {
  const p = spawnSync('/usr/bin/python3', ['-B', '-m', 'recovery.diagnostic_profile_setup', '--inspect', phase],
    {cwd: root, encoding: 'utf8', timeout: 15000, maxBuffer: 16384,
      env: {PATH: '/usr/bin:/bin', HOME: '/home/bmesecurity', LANG: 'C.UTF-8'}});
  require(!p.error && p.status === 0);
  return JSON.parse(p.stdout);
}

function writeNew(file, data) {
  const fd = fs.openSync(file, fs.constants.O_CREAT | fs.constants.O_EXCL | fs.constants.O_WRONLY | fs.constants.O_NOFOLLOW, 0o600);
  try {fs.writeFileSync(fd, JSON.stringify(data)+'\n');fs.fsyncSync(fd);} finally {fs.closeSync(fd);}
  const parent = fs.openSync(path.dirname(file), fs.constants.O_RDONLY | fs.constants.O_DIRECTORY);
  try {fs.fsyncSync(parent);} finally {fs.closeSync(parent);}
}

async function main() {
  const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
  inspect(root, 'before'); // Real account, host, source hashes and approval before stdin/import.
  let key = '';
  for await (const chunk of process.stdin) {
    key += chunk;
    require(Buffer.byteLength(key) <= 4096);
  }
  const runtime = await import(pathToFileURL(PACKAGE+'/dist/profiles-BR_uAEzD.mjs').href);
  const result = await createProfile(key, {
    inspect: phase => inspect(root, phase),
    reserve: before => writeNew(root+'/diagnostic-state/PROFILE-SETUP-CLAIM.json',
      {...before, status: 'unknown'}),
    upsert: runtime.u,
    order: runtime.o,
    finish: result => writeNew(root+'/diagnostic-state/PROFILE-SETUP-RESULT.json', result),
  });
  key = null;
  process.stdout.write(JSON.stringify(result)+'\n');
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  console.log = console.info = console.warn = console.error = console.debug = () => {};
  const timeout = setTimeout(() => process.exit(1), 40000);
  main().catch(() => {
    process.stdout.write('{"status":"blocked-or-unknown","profile_id":"anthropic:bmes-argus-diagnostic"}\n');
    process.exitCode = 1;
  }).finally(() => clearTimeout(timeout));
}
