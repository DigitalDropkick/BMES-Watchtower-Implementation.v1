// Separately authorized administrative provisioning only. Never runs an agent turn.
// sessions.create is create-or-adopt, not atomic create-if-absent. This helper
// refuses an existing fixed key, claims once, then checks returned identity.
// The dedicated namespace must have no competing writer during setup.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import {createHash} from 'node:crypto';
import {spawnSync} from 'node:child_process';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {assertToolFree} from './openclaw_gateway.mjs';

export const SESSION_KEY = 'agent:bmes-diagnostic:subagent:bmes-recovery-diagnostics';
const AGENT = 'bmes-diagnostic', MODEL = 'anthropic/claude-sonnet-5-5';
const PROFILE = 'anthropic:bmes-argus-diagnostic';
const HOME = '/home/bmesecurity', PACKAGE = HOME+'/.npm-global/lib/node_modules/openclaw';
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;
const HASH = /^[0-9a-f]{64}$/;
const require = (ok, reason) => {if (!ok) throw new Error(reason);};
const sha = value => createHash('sha256').update(value).digest('hex');
const same = (a,b) => JSON.stringify(a) === JSON.stringify(b);

export function validateApproval(approval, operation, commit, now) {
  require(approval?.schema_version === 1 && approval.system === 'argus-ser5'
    && approval.approved === true && approval.candidate_commit === commit
    && /^[0-9a-f]{40}$/.test(commit) && UUID.test(approval.setup_id ?? '')
    && HASH.test(approval.gateway_config_sha256 ?? ''), 'unapproved_session_setup');
  require(['create','pin'].includes(operation) && approval.operation === operation
    && Number.isFinite(now) && Number.isFinite(approval.issued_at) && Number.isFinite(approval.expires)
    && approval.issued_at <= now && now < approval.expires
    && approval.expires-approval.issued_at <= 900, 'expired_or_wrong_setup_operation');
  if (operation === 'pin') require(UUID.test(approval.session_id ?? '')
    && UUID.test(approval.lifecycle_revision ?? ''), 'missing_pin_identity');
  return approval;
}

export function createParams() {
  // Optional idempotencyKey requires a different Gateway principal/device grant.
  // The supported explicit-key form is combined with our durable local claim;
  // uncertain execution is inspected, never resubmitted.
  return {key:SESSION_KEY,agentId:AGENT,model:MODEL,agentRuntime:'openclaw',
    toolOverrides:{webSearch:false},emitCommandHooks:false};
}

export function patchParams(identity, pin=false) {
  require(UUID.test(identity?.session_id ?? '') && UUID.test(identity?.lifecycle_revision ?? ''), 'invalid_session_identity');
  return {key:SESSION_KEY,agentId:AGENT,expectedSessionId:identity.session_id,
    expectedLifecycleRevision:identity.lifecycle_revision,sendPolicy:'deny',
    inheritedToolPolicyVersion:1,inheritedToolDeny:['*'],toolOverrides:{webSearch:false},
    agentRuntime:'openclaw',model:MODEL+(pin?'@'+PROFILE:'')};
}

function entryIdentity(result) {
  const entry=result?.entry;
  require(result?.ok === true && result.key === SESSION_KEY
    && UUID.test(entry?.sessionId ?? '') && UUID.test(entry?.lifecycleRevision ?? '')
    && result.resolved?.modelProvider === 'anthropic' && result.resolved?.model === 'claude-sonnet-5-5', 'unverified_session_result');
  return {session_id:entry.sessionId,lifecycle_revision:entry.lifecycleRevision};
}

function createdIdentity(result) {
  const identity=entryIdentity(result);
  require(result.runStarted === false && result.sessionId === identity.session_id
    && !result.runError && !result.runId && !result.worktree, 'unexpected_initial_turn_or_workspace');
  return identity;
}

function restrictedIdentity(result, expected, pin) {
  const identity=entryIdentity(result), entry=result.entry;
  require(same(identity,expected) && entry.sendPolicy === 'deny'
    && entry.inheritedToolPolicyVersion === 1 && same(entry.inheritedToolDeny,['*'])
    && same(entry.toolOverrides,{webSearch:false}) && entry.agentRuntimeOverride === 'openclaw'
    && entry.providerOverride === 'anthropic' && entry.modelOverride === 'claude-sonnet-5-5'
    && entry.modelOverrideSource === 'user'
    && (pin ? entry.authProfileOverride === PROFILE && entry.authProfileOverrideSource === 'user'
            : !entry.authProfileOverride)
    && !entry.modelOverrideFallbackOriginProvider && !entry.modelOverrideFallbackOriginModel,
    'restrictions_or_identity_unverified');
  return identity;
}

export async function setupSession({client,approval,operation,commit,store,preflight,validateCreate,validatePatch,
                                    clock=()=>Date.now()/1000,connect=async()=>{}}) {
  validateApproval(approval,operation,commit,clock());
  const deadline=Math.min(approval.expires,clock()+45);
  const remaining=()=>Math.floor((deadline-clock())*1000);
  const check=async(identity)=>{
    validateApproval(approval,operation,commit,clock());
    require(remaining()>0,'setup_deadline_expired');
    const current=await preflight();
    require(current?.disabled === true && current.gateway_config_sha256 === approval.gateway_config_sha256,
      'installation_or_configuration_drift');
    if (identity) require(current.session?.exists === true
      && current.session.session_id === identity.session_id
      && current.session.lifecycle_revision === identity.lifecycle_revision,'session_changed');
    else require(current.session?.exists === false,'session_already_exists');
  };
  const synthetic={session_id:'00000000-0000-4000-8000-000000000001',lifecycle_revision:'00000000-0000-4000-8000-000000000002'};
  require(validateCreate(createParams()) && validatePatch(patchParams(synthetic,operation==='pin')),
    'installed_session_schema_mismatch');
  let identity=operation==='pin'?{session_id:approval.session_id,lifecycle_revision:approval.lifecycle_revision}:null;
  await check(identity);
  // Immutable claim precedes even the administrative connection. Any later
  // exception/timeout retains it and prevents another mutation on restart.
  store.claim({schema_version:1,operation,setup_id:approval.setup_id,system:'argus-ser5',
    candidate_commit:commit,claimed_at:clock(),deadline,outcome:'unknown',session_key:SESSION_KEY});
  try {
    await connect();await check(identity);
    if (operation==='create') {
      const result=await client.request('sessions.create',createParams(),{timeoutMs:Math.min(10000,remaining())});
      identity=createdIdentity(result);
      store.record('created',{...identity,run_started:false,session_key:SESSION_KEY});
      await check(identity);
    }
    const params=patchParams(identity,operation==='pin');
    require(validatePatch(params),'installed_patch_schema_mismatch');
    const patched=await client.request('sessions.patch',params,{timeoutMs:Math.min(10000,remaining())});
    restrictedIdentity(patched,identity,operation==='pin');
    store.record('restricted',{...identity,tools_denied:true,delivery_denied:true,profile_pinned:operation==='pin'});
    await check(identity);
    const inventory=await client.request('tools.effective',{sessionKey:SESSION_KEY,agentId:AGENT},
      {timeoutMs:Math.min(5000,remaining())});
    require(!('notices' in (inventory??{})) || Array.isArray(inventory.notices),'invalid_inventory_notices');
    assertToolFree(inventory,{session_key:SESSION_KEY},AGENT);
    await check(identity);
    const result={ok:true,operation,...identity,session_key:SESSION_KEY,profile_pinned:operation==='pin',
      tools_available:0,delivery:'deny',run_started:false,model_calls:0,controls_disabled:true,
      server_atomic_absence:false};
    store.record('result',result);return result;
  } catch {
    store.record('unknown',{ok:false,operation,outcome:'unknown',reason:'session_setup_unverified',
      ...(identity??{}),controls_disabled:true});
    throw new Error('session_setup_unverified_claim_retained');
  }
}

export async function executeSetupOperation({root,loadCatalogContext,...setup}) {
  // This is the actual CLI orchestration seam, shared by main and regression
  // tests. Creation remains unchanged; every CLI pin now requires the protected
  // catalog approval and read-only gate before setupSession can claim anything.
  if(setup.operation==='create')return setupSession(setup);
  require(setup.operation==='pin'&&path.basename(root)===setup.commit,'invalid_catalog_pin_scope');
  const catalog=await import('./diagnostic_catalog_preflight.mjs');
  const context=await (loadCatalogContext??catalog.prepareCatalogContext)(root,'check');
  return catalog.setupSessionWithCatalog({catalog:{...context,client:setup.client,operation:'check',
    commit:setup.commit,connect:setup.connect,clock:setup.clock},setup});
}

export function fileStore(directory,setupId,operation) {
  require(UUID.test(setupId) && ['create','pin'].includes(operation),'invalid_setup_ledger_scope');
  const prefix='session-setup-'+setupId+'-'+operation;
  const write=(suffix,value)=>{
    require(['claim','created','restricted','result','unknown'].includes(suffix),'invalid_setup_record');
    const file=path.join(directory,prefix+'.'+suffix+'.json');
    const fd=fs.openSync(file,fs.constants.O_WRONLY|fs.constants.O_CREAT|fs.constants.O_EXCL|fs.constants.O_NOFOLLOW,0o600);
    try {fs.writeFileSync(fd,JSON.stringify(value)+'\n');fs.fsyncSync(fd);} finally {fs.closeSync(fd);}
    const dir=fs.openSync(directory,fs.constants.O_RDONLY|fs.constants.O_DIRECTORY);
    try {fs.fsyncSync(dir);} finally {fs.closeSync(dir);}
  };
  return {claim:value=>write('claim',value),record:write};
}

function rootOwned(file) {
  const st=fs.lstatSync(file);
  require(st.isFile() && !st.isSymbolicLink() && st.uid===0 && !(st.mode&0o022),'unprotected_setup_file');
  return fs.readFileSync(file);
}

export async function verifyRuntime(root) {
  require(JSON.parse(fs.readFileSync(PACKAGE+'/package.json','utf8')).version==='2026.10.1','unsupported_runtime');
  let files=0;
  for(const name of ['openclaw-2026.10.1-contract.json','openclaw-2026.10.1-session-setup-contract.json']) {
    const manifest=JSON.parse(fs.readFileSync(path.join(root,'recovery/config',name),'utf8'));
    require(manifest.version==='2026.10.1' && manifest.files && typeof manifest.files==='object','invalid_runtime_manifest');
    for(const [rel,expected] of Object.entries(manifest.files)) {
      require(rel.startsWith('dist/') && !rel.split('/').includes('..') && HASH.test(expected),'invalid_runtime_path');
      require(sha(fs.readFileSync(PACKAGE+'/'+rel))===expected,'runtime_source_drift');files++;
    }
  }
  const schema=await import(pathToFileURL(PACKAGE+'/dist/src-l2dWvEsN.mjs').href);
  require(typeof schema.ki==='function' && typeof schema.ra==='function','missing_runtime_validators');
  return {validateCreate:schema.ki,validatePatch:schema.ra,files};
}

function existingSession() {
  const source=`import json,sqlite3,pathlib,contextlib
p=pathlib.Path('${HOME}/.openclaw/agents/bmes-diagnostic/agent/openclaw-agent.sqlite')
if not p.exists(): print('{"exists":false}')
else:
 with contextlib.closing(sqlite3.connect(p.as_uri()+'?mode=ro',uri=True,timeout=2)) as d:
  d.execute('PRAGMA query_only=ON')
  r=d.execute('SELECT current_session_id,entry_valid,entry_json FROM session_nodes WHERE session_key=?',('${SESSION_KEY}',)).fetchone()
  if r is None: print('{"exists":false}')
  else:
   e=json.loads(r[2]);assert r[1]==1 and r[0]==e['sessionId']
   print(json.dumps({'exists':True,'session_id':e['sessionId'],'lifecycle_revision':e['lifecycleRevision']}))
`;
  const result=spawnSync('/usr/bin/python3',['-B','-c',source],{encoding:'utf8',timeout:5000,maxBuffer:4096,
    env:{PATH:'/usr/bin:/bin',HOME,LANG:'C.UTF-8'}});
  require(!result.error && result.status===0,'session_precheck_failed');return JSON.parse(result.stdout);
}

async function main() {
  require(process.getuid()===1000 && os.userInfo().username==='bmesecurity'
    && os.hostname()==='bmesecurity-SER','wrong_actual_account');
  const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
  require(new RegExp('^'+HOME+'/diagnostic-candidates/[0-9a-f]{40}$').test(root),'unapproved_setup_root');
  const rootStat=fs.lstatSync(root);
  require(rootStat.isDirectory() && !rootStat.isSymbolicLink() && rootStat.uid===0 && !(rootStat.mode&0o022),
    'unprotected_setup_root');
  const release=JSON.parse(rootOwned(path.join(root,'RELEASE.json')));
  require(release.commit===path.basename(root) && release.target==='diagnostic' && release.mode==='disabled',
    'unreviewed_setup_release');
  require(HASH.test(release.files?.['recovery/diagnostic_session_setup.mjs']??'')
    && HASH.test(release.files?.['recovery/config/openclaw-2026.10.1-session-setup-contract.json']??''),
    'setup_source_not_in_release');
  for(const [name,expected] of Object.entries(release.files??{})) {
    require(!path.isAbsolute(name) && !name.split('/').includes('..') && HASH.test(expected),'invalid_release_path');
    require(sha(rootOwned(path.join(root,name)))===expected,'setup_source_drift');
  }
  const runtime=await verifyRuntime(root);
  const args=process.argv.slice(2);
  if (same(args,['--rehearse'])) {
    const id={session_id:'00000000-0000-4000-8000-000000000001',lifecycle_revision:'00000000-0000-4000-8000-000000000002'};
    const catalog=await import('./diagnostic_catalog_preflight.mjs');
    const catalogRuntime=await catalog.verifyCatalogRuntime(root);
    const checks={create:runtime.validateCreate(createParams()),restrict:runtime.validatePatch(patchParams(id)),
      pin:runtime.validatePatch(patchParams(id,true)),
      rejects_unknown:!runtime.validateCreate({...createParams(),unexpectedSetupField:true}),
      catalog_status:catalogRuntime.validateStatus(catalog.statusParams()),
      catalog_refresh:catalogRuntime.validateRefresh(catalog.refreshParams())};
    require(Object.values(checks).every(Boolean),'session_setup_schema_rehearsal_failed');
    process.stdout.write(JSON.stringify({ok:true,label:'ACTUAL RUNTIME; SYNTHETIC PARAMS; ZERO RPC',checks,
      runtime_files_verified:runtime.files,gateway_requests:0,model_calls:0})+'\n');return;
  }
  require(args.length===2 && args[0]==='--operation' && ['create','pin'].includes(args[1]),'invalid_operation');
  const operation=args[1],approvalPath=path.join(root,'maintenance/session-setup.json');
  const approvalRaw=rootOwned(approvalPath),approval=JSON.parse(approvalRaw);
  validateApproval(approval,operation,path.basename(root),Date.now()/1000);
  let gateway;
  const preflight=async()=>{
    await verifyRuntime(root);
    require(sha(rootOwned(approvalPath))===sha(approvalRaw),'setup_approval_changed');
    const state=fs.lstatSync(path.join(root,'diagnostic-state'));
    require(state.isDirectory() && !state.isSymbolicLink() && state.uid===1000 && !(state.mode&0o077),
      'unprotected_setup_state');
    for(const file of ['DISABLED','diagnostic-state/DISABLED']) {
      const p=path.join(root,file), st=fs.lstatSync(p);require(st.isFile()&&!st.isSymbolicLink(),'diagnostic_controls_not_disabled');
    }
    const raw=fs.readFileSync(HOME+'/.openclaw/openclaw.json');require(sha(raw)===approval.gateway_config_sha256,'gateway_config_drift');
    const cfg=JSON.parse(raw),agent=cfg.agents?.entries?.[AGENT];gateway=cfg.gateway;
    require(same(agent?.model,{primary:MODEL,fallbacks:[]}) && same(agent?.tools?.deny,['*'])
      && same(agent?.heartbeat,{every:'0m'}) && agent?.agentDir===HOME+'/.openclaw/agents/'+AGENT+'/agent'
      && agent?.workspace===HOME+'/.openclaw/workspace-bmes-diagnostic','isolated_agent_not_ready');
    require(gateway?.bind==='loopback' && gateway.port===18789 && gateway.auth?.mode==='token'
      && typeof gateway.auth.token==='string' && gateway.auth.token,'unsupported_gateway');
    return {disabled:true,gateway_config_sha256:sha(raw),session:existingSession()};
  };
  await preflight();
  const {GatewayClient}=await import(pathToFileURL(PACKAGE+'/dist/plugin-sdk/gateway-runtime.js').href);
  let resolve,reject;const ready=new Promise((yes,no)=>{resolve=yes;reject=no;});
  const client=new GatewayClient({url:'ws://127.0.0.1:18789',token:gateway.auth.token,clientName:'gateway-client',
    mode:'backend',role:'operator',scopes:['operator.read','operator.write','operator.admin'],
    sharedStateMode:'read-only',deviceIdentity:null,hostDeps:{logDebug(){},logError(){}},
    onHelloOk:resolve,onConnectError:reject});
  const timer=setTimeout(()=>{client.stop();process.exit(1);},60000);
  try {
    const result=await executeSetupOperation({root,client,approval,operation,commit:path.basename(root),
      store:fileStore(path.join(root,'diagnostic-state'),approval.setup_id,operation),preflight,
      validateCreate:runtime.validateCreate,validatePatch:runtime.validatePatch,
      connect:async()=>{client.start();await ready;}});
    process.stdout.write(JSON.stringify(result)+'\n');
  } finally {clearTimeout(timer);await client.stopAndWait({timeoutMs:500});}
}

if(process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href) {
  console.log=console.info=console.warn=console.error=console.debug=()=>{};
  main().catch(()=>{process.stdout.write('{"ok":false,"reason":"session_setup_failed_review_retained_claim"}\n');process.exitCode=1;});
}
