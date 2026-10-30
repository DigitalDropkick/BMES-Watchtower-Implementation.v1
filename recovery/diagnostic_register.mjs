// Disabled-root registration preparation. No Gateway RPC, model, key or session.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import {createHash, randomUUID} from 'node:crypto';
import {isDeepStrictEqual} from 'node:util';
import {fileURLToPath, pathToFileURL} from 'node:url';

const VERSION = '2026.10.1';
const HOSTS = {
  'argus-ser5': {user:'bmesecurity', hostname:'bmesecurity-SER'},
  'sentry-ser5': {user:'bmess-ii', hostname:'bmess2'},
};
const require = (ok, reason) => {if (!ok) throw new Error(reason);};
export const sha256 = value => createHash('sha256').update(value).digest('hex');
const canonical = value => JSON.stringify(value, function (key, item) {
  return item && typeof item === 'object' && !Array.isArray(item)
    ? Object.fromEntries(Object.keys(item).sort().map(k => [k, item[k]])) : item;
});
const model = {primary:'anthropic/claude-sonnet-5-5', fallbacks:[]};

function hostFor(system) {
  require(Object.hasOwn(HOSTS, system), 'unsupported_registration_host');
  return {...HOSTS[system], system, home:'/home/'+HOSTS[system].user};
}

export function registrationDelta(current, system) {
  const host = hostFor(system), agents = current?.agents;
  require(agents && !Object.hasOwn(agents, 'list') && isDeepStrictEqual(Object.keys(agents.entries ?? {}), ['main']), 'roster_scope_drift');
  require(agents.defaults?.heartbeat?.every === '6h' && !Object.hasOwn(agents.entries.main, 'heartbeat'), 'heartbeat_scope_drift');
  require(isDeepStrictEqual(agents.entries.main.model ?? agents.defaults?.model, model), 'production_provider_model_drift');
  require(current.meta?.lastTouchedVersion === VERSION, 'config_metadata_contract_drift');
  // Includes/source substitutions need a separate writer review; do not project
  // a flattened config over a source tree containing another owner.
  const inspect = item => {
    if (item && typeof item === 'object') for (const [key, value] of Object.entries(item)) {
      require(key !== '$include', 'included_config_not_supported'); inspect(value);
    }
  };
  inspect(current);
  const next = structuredClone(current);
  next.agents.entries.main.heartbeat = {};
  next.agents.entries['bmes-diagnostic'] = {
    agentDir:host.home+'/.openclaw/agents/bmes-diagnostic/agent',
    workspace:host.home+'/.openclaw/workspace-bmes-diagnostic',
    model:structuredClone(model), tools:{deny:['*']}, heartbeat:{every:'0m'},
  };
  return next;
}

export function validateOwnershipProjection(current, authored, projected, mainWorkspace) {
  // A first multi-agent roster makes the previous sole agent's implicit roles
  // explicit. Accept only those exact preservation additions, never arbitrary
  // normalization or a route to the diagnostic agent.
  const restored = structuredClone(projected);
  const take = (parts, expected) => {
    let actual=restored, original=authored;
    for (const part of parts.slice(0,-1)) {
      actual=actual?.[part]; original=original?.[part];
    }
    const key=parts.at(-1);
    if (!actual || !Object.hasOwn(actual,key)) return;
    if (original && Object.hasOwn(original,key)) {
      require(isDeepStrictEqual(actual[key],original[key]),'sdk_changed_existing_owner'); return;
    }
    require(isDeepStrictEqual(actual[key],expected),'sdk_unexpected_owner'); delete actual[key];
  };
  take(['agents','ownership'],'explicit');
  take(['agents','entries','main','workspace'],mainWorkspace);
  take(['agents','defaults','systemAgent'],{agentId:'main'});
  take(['agents','defaults','authInheritance'],{agentId:'main'});
  take(['agents','defaults','sessionStore'],{agentId:'main'});
  take(['talk','agentId'],'main');
  take(['meta','migrations','modelPolicyAllowlist'],true);
  take(['meta','migrations','utilityModelSeparation'],true);
  if (restored.bindings !== undefined && !isDeepStrictEqual(restored.bindings,authored.bindings)) {
    const old=authored.bindings ?? [];
    require(Array.isArray(restored.bindings) && Array.isArray(old)
      && isDeepStrictEqual(restored.bindings.slice(0,old.length),old),'sdk_changed_existing_bindings');
    for (const binding of restored.bindings.slice(old.length)) {
      require(binding?.agentId==='main' && isDeepStrictEqual(Object.keys(binding).sort(),['agentId','match'])
        && (isDeepStrictEqual(Object.keys(binding.match ?? {}).sort(),['channel'])
          || (isDeepStrictEqual(Object.keys(binding.match ?? {}).sort(),['accountId','channel']) && binding.match.accountId==='*'))
        && Object.hasOwn(current.channels ?? {},binding.match.channel)
        && current.channels[binding.match.channel]?.enabled!==false,'sdk_unexpected_channel_binding');
    }
    if (authored.bindings === undefined) delete restored.bindings; else restored.bindings=old;
  }
  // Remove only empty containers created by the exact additions above.
  if (restored.talk && !Object.keys(restored.talk).length && !Object.hasOwn(authored,'talk')) delete restored.talk;
  if (restored.meta?.migrations && !Object.keys(restored.meta.migrations).length
      && !Object.hasOwn(authored.meta ?? {},'migrations')) delete restored.meta.migrations;
  require(isDeepStrictEqual(restored,authored),'sdk_extra_config_changes');
  return projected;
}

export async function projectWithSdk(current, authored, sdk) {
  const snapshot=await sdk.readSnapshot({observe:false,isolateEnv:true,recoverSuspicious:false,
    allowSuspiciousRecovery:false,prepareValidation:true});
  require(snapshot.snapshot.valid && sha256(snapshot.snapshot.raw)===sdk.expectedHash, 'projection_snapshot_drift');
  const projected=sdk.prepareTopology({...snapshot,nextConfig:authored,options:{inputBase:'source',explicitSetPaths:[]},
    unsetPaths:[],env:sdk.env,homedir:sdk.homedir});
  return {config:sdk.stampMetadata(projected.authoredConfig,VERSION,current),
    mainWorkspace:sdk.resolveWorkspace(snapshot.snapshot.config,'main',sdk.env)};
}

export function checkedReloadPlan(current, next, runtime) {
  require(['hybrid','hot'].includes(runtime.settings(current).mode), 'gateway_hot_reload_unavailable');
  const changed = runtime.diff(current, next, runtime.prefixes());
  const ownerPaths=new Set(['agents.ownership','agents.defaults.systemAgent','agents.defaults.authInheritance',
    'agents.defaults.sessionStore','talk','talk.agentId','bindings','meta.migrations',
    'meta.migrations.modelPolicyAllowlist','meta.migrations.utilityModelSeparation']);
  require(changed.length > 0 && changed.every(p => p.startsWith('agents.entries.')
    || ownerPaths.has(p) || [...ownerPaths].some(a=>p.startsWith(a+'.'))), 'broader_config_delta');
  const plan = runtime.plan(changed, {previousConfig:current, candidateConfig:next});
  require(plan.restartGateway === false && plan.restartReasons?.length === 0
    && plan.restartChannels?.size === 0 && (plan.restartServices?.size ?? 0) === 0
    && (plan.restartChannelAccounts?.size ?? 0) === 0
    && !plan.reloadPlugins && !plan.restartCron && !plan.restartGmailWatcher
    && !plan.reloadHooks && !plan.disposeMcpRuntimes, 'broader_reload_required');
  const actions = ['restartHeartbeat','reconcileSystemJobs','refreshHooksPolicy','reloadInternalHooks'];
  require(actions.every(key => plan[key] === true), 'unexpected_roster_reload_plan');
  return {changed_paths:changed, gateway_restart:false, hot_reload_actions:actions};
}

export function checkApproval(approval, {system, commit, expectedHash, proposedHash, now}) {
  require(approval?.schema === 1 && approval.approval === true
    && approval.scope === 'isolated-diagnostic-registration' && approval.system === system
    && approval.candidate_commit === commit && approval.previous_config_sha256 === expectedHash
    && approval.proposed_config_digest === proposedHash
    && /^[0-9a-f]{64}$/.test(approval.owner_authorization_sha256 ?? '')
    && typeof approval.issued_at === 'number' && Number.isFinite(approval.issued_at)
    && typeof approval.expires_at === 'number' && Number.isFinite(approval.expires_at)
    && approval.issued_at <= now && now < approval.expires_at
    && approval.expires_at - approval.issued_at <= 900
    && approval.model_calls === false && approval.credentials === false
    && approval.sessions === false && approval.repairs === false && approval.notifications === false,
  'registration_not_approved');
}

export async function registerDiagnostic({system, commit, expectedHash, mode='prepare', approval}, deps) {
  require(['prepare','register'].includes(mode), 'unknown_registration_mode');
  require(/^[0-9a-f]{40}$/.test(commit) && /^[0-9a-f]{64}$/.test(expectedHash), 'invalid_registration_identity');
  deps.guard();
  const originalRaw = deps.readRaw();
  require(sha256(originalRaw) === expectedHash, 'source_config_drift');
  const current = JSON.parse(originalRaw), authored = registrationDelta(current, system);
  const projection=deps.project ? await deps.project(current,authored) : {config:authored,mainWorkspace:undefined};
  const next=validateOwnershipProjection(current,authored,projection.config,projection.mainWorkspace);
  const reload = checkedReloadPlan(current, next, deps.runtime);
  const proposedHash = sha256(canonical(next));
  const summary = {system, candidate_commit:commit, previous_config_sha256:expectedHash,
    proposed_config_digest:proposedHash, ...reload, model_calls:0, credentials_created:false,
    sessions_created:false, repairs:false, notifications:false};
  if (mode === 'prepare') return {status:'prepared', written:false, ...summary};
  const guard = () => {
    deps.guard();
    checkApproval(approval, {system, commit, expectedHash, proposedHash, now:deps.clock()});
    require(sha256(deps.readRaw()) === expectedHash, 'source_config_drift');
  };
  // The SDK rechecks write ownership after its commit. That guard must accept
  // the exact intended new config; the mutator and beforeCommit still require
  // the exact old bytes, so another writer cannot become our preflight baseline.
  const ownershipGuard = () => {
    deps.guard();
    checkApproval(approval, {system, commit, expectedHash, proposedHash, now:deps.clock()});
    const raw = deps.readRaw();
    require(sha256(raw) === expectedHash || isDeepStrictEqual(JSON.parse(raw), next), 'source_config_drift');
  };
  guard();
  deps.claim(summary); // Exclusive durable registration receipt, not a model allowance.
  let outcome = {status:'unknown', written:'unknown', ...summary};
  try {
    let mutationChecked = false, commitChecked = false, runtimeChecked = false;
    const beforeCommit = () => {guard(); commitChecked = true;};
    await deps.writer((source) => {
      guard(); require(isDeepStrictEqual(source, current), 'sdk_source_projection_drift');
      mutationChecked = true; return structuredClone(next);
    }, undefined, beforeCommit, {
      // Supplying selectModelRefs would enter provider runtime preparation.
      ownedConfigPathForWrite:deps.configPath, expectedConfigPath:deps.configPath,
      assertConfigPathForWrite:ownershipGuard, assertCurrent:ownershipGuard,
      afterWrite:{mode:'auto'}, skipOutputLogs:true,
      preCommitRuntimePreflight:(candidate) => {
        guard(); require(isDeepStrictEqual(candidate, next), 'sdk_extra_config_changes'); runtimeChecked = true;
      },
    });
    require(mutationChecked && commitChecked && runtimeChecked, 'writer_guard_not_observed');
    const after = deps.readRaw();
    require(isDeepStrictEqual(JSON.parse(after), next), 'post_write_config_differs');
    outcome = {status:'registered-config', written:true, ...summary,
      installed_config_sha256:sha256(after), runtime_application_verified:false};
  } finally {
    // Never automatically retry/rollback an uncertain committed mutation.
    deps.record(outcome);
  }
  return outcome;
}

function protectedFile(file, expectedOwner=0) {
  const st = fs.lstatSync(file);
  require(st.isFile() && !st.isSymbolicLink() && st.uid === expectedOwner && !(st.mode & 0o022), 'unprotected_registration_file');
  return fs.readFileSync(file);
}

function durableExclusive(file, value) {
  const fd = fs.openSync(file, fs.constants.O_WRONLY | fs.constants.O_CREAT | fs.constants.O_EXCL | fs.constants.O_NOFOLLOW, 0o600);
  try {fs.writeFileSync(fd, JSON.stringify(value)+'\n'); fs.fsyncSync(fd);} finally {fs.closeSync(fd);}
  const dir = fs.openSync(path.dirname(file), fs.constants.O_RDONLY | fs.constants.O_DIRECTORY);
  try {fs.fsyncSync(dir);} finally {fs.closeSync(dir);}
}

async function main() {
  const flags = process.argv.slice(2), options = {};
  for (let i=0; i<flags.length; i+=2) {
    require(['--system','--mode','--expected-config-sha256','--approval'].includes(flags[i])
      && flags[i+1] && !Object.hasOwn(options,flags[i]), 'invalid_registration_arguments');
    options[flags[i]]=flags[i+1];
  }
  const system=options['--system'], host=hostFor(system), mode=options['--mode'] ?? 'prepare';
  const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..'), commit=path.basename(root);
  const configPath=host.home+'/.openclaw/openclaw.json', pkg=host.home+'/.npm-global/lib/node_modules/openclaw';
  require(root === host.home+'/diagnostic-candidates/'+commit && /^[0-9a-f]{40}$/.test(commit), 'wrong_registration_root');
  require(process.getuid() === 1000 && os.userInfo().username === host.user
    && os.userInfo().homedir === host.home && os.hostname() === host.hostname
    && process.env.HOME === host.home, 'wrong_registration_account');
  for (const key of ['OPENCLAW_CONFIG_PATH','OPENCLAW_STATE_DIR','OPENCLAW_HOME','OPENCLAW_AGENT_DIR','NODE_OPTIONS']) {
    require(!process.env[key], 'unreviewed_runtime_environment');
  }
  let approval, approvalRaw;
  const approvalPath=path.join(root,'maintenance/REGISTRATION-APPROVAL.json');
  if (mode === 'register') {
    require(options['--approval'] === approvalPath, 'wrong_registration_approval_path');
    approvalRaw=protectedFile(approvalPath); approval=JSON.parse(approvalRaw);
  } else require(!options['--approval'], 'unexpected_approval_in_prepare');
  const guard = () => {
    const manifest=JSON.parse(protectedFile(path.join(root,'RELEASE.json')));
    require(manifest.commit === commit && manifest.target === 'diagnostic' && manifest.mode === 'disabled', 'wrong_diagnostic_release');
    for (const [name, expected] of Object.entries(manifest.files)) {
      require(!path.isAbsolute(name) && !name.split('/').includes('..'), 'invalid_release_path');
      require(sha256(protectedFile(path.join(root,name))) === expected, 'candidate_source_drift');
    }
    protectedFile(path.join(root,'DISABLED'));
    require(fs.existsSync(path.join(root,'diagnostic-state/DISABLED')), 'diagnostic_state_enabled');
    require(JSON.parse(fs.readFileSync(path.join(pkg,'package.json'))).version === VERSION, 'runtime_version_drift');
    for (const name of ['openclaw-2026.10.1-contract.json','registration-runtime-contract.json']) {
      const contract=JSON.parse(protectedFile(path.join(root,'recovery/config',name)));
      require(contract.version === VERSION, 'runtime_contract_drift');
      for (const [file, expected] of Object.entries(contract.files)) {
        require(!path.isAbsolute(file) && !file.split('/').includes('..'), 'invalid_runtime_contract_path');
        require(sha256(fs.readFileSync(path.join(pkg,file))) === expected, 'runtime_source_drift');
      }
    }
    if (approvalRaw) require(sha256(protectedFile(approvalPath)) === sha256(approvalRaw), 'registration_approval_drift');
  };
  guard();
  const planner=await import(pathToFileURL(pkg+'/dist/config-reload-plan-DY7HTW4r.mjs'));
  const settings=await import(pathToFileURL(pkg+'/dist/config-reload-settings-McXSFzXR.mjs'));
  const io=await import(pathToFileURL(pkg+'/dist/io.runtime-BW6Cx2l1.mjs'));
  const topology=await import(pathToFileURL(pkg+'/dist/io.write-topology-BzE5xVlH.mjs'));
  const metadata=await import(pathToFileURL(pkg+'/dist/io.warnings-CLWsWoMQ.mjs'));
  const scope=await import(pathToFileURL(pkg+'/dist/agent-scope-config-CDYpzA0r.mjs'));
  let writer;
  if (mode === 'register') writer=(await import(pathToFileURL(pkg+'/dist/shared-B2lw4v_T.mjs'))).u;
  const state=path.join(root,'diagnostic-state');
  const result=await registerDiagnostic({system, commit, mode, approval, expectedHash:options['--expected-config-sha256']}, {
    guard, configPath, clock:()=>Date.now()/1000, readRaw:()=>protectedFile(configPath,1000), writer,
    project:(current,authored)=>projectWithSdk(current,authored,{readSnapshot:io.d,prepareTopology:topology.t,
      stampMetadata:metadata.T,resolveWorkspace:scope.d,expectedHash:options['--expected-config-sha256'],
      env:process.env,homedir:os.homedir}),
    runtime:{settings:settings.t, diff:planner.s, prefixes:planner.r, plan:planner.t},
    claim:value=>durableExclusive(path.join(state,'REGISTRATION-RESERVATION.json'), {registration_id:randomUUID(), outcome:'unknown', ...value}),
    record:value=>durableExclusive(path.join(state,'REGISTRATION-RESULT.json'),value),
  });
  process.stdout.write(JSON.stringify(result)+'\n');
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  console.log=console.info=console.warn=console.error=console.debug=()=>{};
  main().catch(()=>{process.stdout.write('{"status":"blocked_or_unknown","written":"unknown"}\n'); process.exitCode=1;});
}
