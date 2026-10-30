// Administrative cache readiness only. Never invokes a model or pins a session.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import {createHash} from 'node:crypto';
import {spawnSync} from 'node:child_process';
import {fileURLToPath,pathToFileURL} from 'node:url';

export const AGENT='bmes-diagnostic', PROFILE='anthropic:bmes-argus-diagnostic';
const HOME='/home/bmesecurity', PACKAGE=HOME+'/.npm-global/lib/node_modules/openclaw';
const UUID=/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;
const HASH=/^[0-9a-f]{64}$/;
const require=(yes,reason)=>{if(!yes)throw new Error(reason);};
const sha=value=>createHash('sha256').update(value).digest('hex');
const stable=value=>JSON.stringify(value,(_,entry)=>entry&&typeof entry==='object'&&!Array.isArray(entry)
  ?Object.fromEntries(Object.keys(entry).sort().map(key=>[key,entry[key]])):entry);
export const snapshotDigest=value=>sha(stable(value));
export const statusParams=()=>({agentId:AGENT,refresh:false});
export const refreshParams=()=>({operation:'update',agentId:AGENT});

export function inspectCatalog(status,now) {
  const blocked=(reason,refreshable=false)=>({ready:false,reason,refreshable});
  if(!status||!Number.isFinite(status.ts)||!Number.isFinite(now)||status.ts/1000>now+1
    ||now-status.ts/1000>30||!Array.isArray(status.providers))return blocked('invalid_catalog_status');
  if(status.unavailable!==undefined)return blocked('prepared_catalog_unavailable',true);
  const providers=status.providers.filter(p=>p?.provider==='anthropic');
  if(providers.length!==1)return blocked('missing_or_ambiguous_provider');
  const provider=providers[0];
  if(provider.authProvider!=='anthropic'||!Array.isArray(provider.profiles))return blocked('wrong_auth_provider');
  const ids=provider.profiles.map(p=>p?.profileId);
  if(ids.some(id=>typeof id!=='string')||new Set(ids).size!==ids.length)return blocked('ambiguous_catalog_profiles');
  const selected=provider.profiles.filter(p=>p.profileId===PROFILE);
  if(selected.length===0)return blocked('dedicated_profile_missing',true);
  const profile=selected[0];
  if(profile.source!=='saved'||profile.type!=='api_key'||profile.status!=='static'||profile.reasonCode)
    return blocked('dedicated_profile_not_saved_and_usable');
  if(stable(provider.profileOrder)!==stable([PROFILE])||provider.profileOrderStored!==true||provider.profileOrderLocked)
    return blocked('dedicated_order_not_exclusive');
  return {ready:true,reason:'saved_dedicated_profile_and_order',refreshable:false,
    provider:'anthropic',profile_id:PROFILE,profile_type:'api_key',profile_source:'saved',
    profile_order:[PROFILE],profile_order_stored:true};
}

export function validateApproval(approval,operation,commit,now) {
  require(approval?.schema_version===1&&approval.system==='argus-ser5'&&approval.approved===true
    &&approval.candidate_commit===commit&&/^[0-9a-f]{40}$/.test(commit)&&UUID.test(approval.setup_id??'')
    &&HASH.test(approval.gateway_config_sha256??'')&&HASH.test(approval.inspection_sha256??''),
    'unapproved_catalog_operation');
  require(['check','refresh'].includes(operation)&&approval.operation===operation
    &&Number.isFinite(now)&&Number.isFinite(approval.issued_at)&&Number.isFinite(approval.expires)
    &&approval.issued_at<=now&&now<approval.expires&&approval.expires-approval.issued_at<=900,
    'expired_or_wrong_catalog_operation');
  require(UUID.test(approval.session_id??'')&&UUID.test(approval.lifecycle_revision??''),'missing_catalog_session_binding');
}

function validateInspection(snapshot,approval) {
  require(snapshot?.disabled===true&&snapshot.runtime_version==='2026.10.1'
    &&snapshot.system==='argus-ser5'&&snapshot.profile_id===PROFILE
    &&snapshot.profile_valid===true&&snapshot.profile_exists===true&&snapshot.order_correct===true
    &&snapshot.gateway_config_sha256===approval.gateway_config_sha256
    &&snapshot.session_id===approval.session_id&&snapshot.lifecycle_revision===approval.lifecycle_revision
    &&snapshotDigest(snapshot)===approval.inspection_sha256,'catalog_local_binding_or_preservation_drift');
}

export async function catalogPreflight({client,approval,operation,commit,store,preflight,
  validateStatus,validateRefresh,connect=async()=>{},clock=()=>Date.now()/1000}) {
  validateApproval(approval,operation,commit,clock());
  require(validateStatus(statusParams())&&validateRefresh(refreshParams()),'installed_catalog_schema_mismatch');
  const deadline=Math.min(approval.expires,clock()+45);
  const remaining=()=>Math.floor((deadline-clock())*1000);
  const check=async()=>{
    validateApproval(approval,operation,commit,clock());require(remaining()>0,'catalog_deadline_expired');
    validateInspection(await preflight(),approval);
  };
  await check();
  if(operation==='refresh')store.assertUnused();
  try{await connect();}catch{throw new Error('catalog_connection_unavailable');}await check();
  const read=async()=>{
    require(remaining()>0,'catalog_deadline_expired');
    let raw;
    try{raw=await client.request('models.authStatus',statusParams(),{timeoutMs:Math.min(8000,remaining())});}
    catch{throw new Error('catalog_status_unavailable');}
    const result=inspectCatalog(raw,clock());await check();return result;
  };
  const before=await read();
  if(operation==='check'||before.ready)return {ok:before.ready,operation,catalog:before,refreshed:false,
    model_calls:0,session_mutations:0,controls_disabled:true,pin_claim_created:false};
  require(before.refreshable,'catalog_contradiction_requires_review');
  await check();
  // The immutable claim precedes the only mutating administrative RPC. A crash
  // or lost response remains unknown; a new process may inspect but never retry.
  store.claim({schema_version:1,setup_id:approval.setup_id,operation,system:'argus-ser5',
    candidate_commit:commit,claimed_at:clock(),deadline,outcome:'unknown',
    inspection_sha256:approval.inspection_sha256,profile_id:PROFILE});
  try {
    require(remaining()>0,'catalog_deadline_expired');
    const result=await client.request('models.authRefresh',refreshParams(),{timeoutMs:Math.min(10000,remaining())});
    require(result?.refreshed===true&&stable(Object.keys(result))===stable(['refreshed']),'unverified_catalog_refresh');
    store.record('refreshed',{refreshed:true,at:clock(),model_calls:0});
    await check();
    const after=await read();require(after.ready,'catalog_still_unready_after_refresh');
    const receipt={ok:true,operation,catalog:after,refreshed:true,model_calls:0,
      session_mutations:0,controls_disabled:true,pin_claim_created:false};
    store.record('result',receipt);return receipt;
  } catch {
    store.record('unknown',{ok:false,operation,outcome:'unknown',reason:'catalog_refresh_unverified',
      model_calls:0,session_mutations:0,controls_disabled:true});
    throw new Error('catalog_refresh_unverified_claim_retained');
  }
}

export async function setupSessionWithCatalog({catalog,setup}) {
  // Future tracked pin drivers use this composition instead of calling the old
  // setup function directly. A failed catalog check cannot consume a pin claim.
  require(catalog.operation==='check'&&setup.operation==='pin'&&catalog.client===setup.client
    &&catalog.commit===setup.commit&&catalog.approval.session_id===setup.approval.session_id
    &&catalog.approval.lifecycle_revision===setup.approval.lifecycle_revision
    &&catalog.approval.gateway_config_sha256===setup.approval.gateway_config_sha256,
    'catalog_and_pin_scope_mismatch');
  const checked=await catalogPreflight(catalog);
  require(checked.ok===true,'catalog_not_ready_no_pin_claim');
  // The checked connection is reused. setupSession still performs all its own
  // disabled/config/identity/restriction checks before and after its claim/RPC.
  const {setupSession}=await import('./diagnostic_session_setup.mjs');
  return setupSession({...setup,connect:async()=>{}});
}

export function catalogStore(directory,setupId) {
  require(UUID.test(setupId),'invalid_catalog_setup_id');
  const stat=fs.lstatSync(directory);
  require(stat.isDirectory()&&!stat.isSymbolicLink()&&stat.uid===process.getuid()&&!(stat.mode&0o077),
    'unprotected_catalog_state');
  const prefix=path.join(directory,'catalog-'+setupId);
  const write=(suffix,value)=>{
    require(['claim','refreshed','result','unknown'].includes(suffix),'invalid_catalog_record');
    const fd=fs.openSync(prefix+'.'+suffix+'.json',fs.constants.O_WRONLY|fs.constants.O_CREAT|fs.constants.O_EXCL|fs.constants.O_NOFOLLOW,0o600);
    try{fs.writeFileSync(fd,stable(value)+'\n');fs.fsyncSync(fd);}finally{fs.closeSync(fd);}
    const dir=fs.openSync(directory,fs.constants.O_RDONLY|fs.constants.O_DIRECTORY);
    try{fs.fsyncSync(dir);}finally{fs.closeSync(dir);}
  };
  return {assertUnused(){require(!fs.readdirSync(directory).some(name=>name.startsWith(path.basename(prefix)+'.')),
    'catalog_refresh_already_claimed');},claim:value=>write('claim',value),record:write};
}

function rootOwned(file) {
  const info=fs.lstatSync(file);
  require(info.isFile()&&!info.isSymbolicLink()&&info.uid===0&&!(info.mode&0o022),'unprotected_catalog_file');
  return fs.readFileSync(file);
}

export async function verifyCatalogRuntime(root) {
  const {verifyRuntime}=await import('./diagnostic_session_setup.mjs');
  await verifyRuntime(root);
  const manifest=JSON.parse(rootOwned(path.join(root,'recovery/config/openclaw-2026.10.1-catalog-contract.json')));
  require(manifest.contract==='openclaw-2026.10.1-bmes-catalog-preflight-v1'&&manifest.version==='2026.10.1'
    &&manifest.files&&typeof manifest.files==='object','invalid_catalog_contract');
  for(const required of ['dist/models-auth-status-BzL-930E.mjs','dist/model-auth-refresh-BdeyUUPq.mjs',
    'dist/model-auth-agent-scope-0oXdPDH7.mjs','dist/src-l2dWvEsN.mjs'])require(HASH.test(manifest.files[required]??''),'missing_catalog_contract_file');
  for(const [name,expected] of Object.entries(manifest.files)) {
    require(/^dist\/[A-Za-z0-9_.-]+\.mjs$/.test(name)&&HASH.test(expected),'invalid_catalog_source_path');
    require(sha(fs.readFileSync(PACKAGE+'/'+name))===expected,'catalog_runtime_source_drift');
  }
  const schema=await import(pathToFileURL(PACKAGE+'/dist/src-l2dWvEsN.mjs').href);
  require(typeof schema.wn==='function'&&typeof schema.xn==='function','missing_catalog_schema');
  return {validateStatus:schema.wn,validateRefresh:schema.xn,files:Object.keys(manifest.files).length};
}

function verifyCatalogInstallation(root) {
  require(process.getuid()===1000&&os.userInfo().username==='bmesecurity'&&os.hostname()==='bmesecurity-SER','wrong_catalog_account');
  require(new RegExp('^'+HOME+'/diagnostic-candidates/[0-9a-f]{40}$').test(root),'wrong_catalog_candidate_root');
  const st=fs.lstatSync(root);require(st.isDirectory()&&!st.isSymbolicLink()&&st.uid===0&&!(st.mode&0o022),'unprotected_catalog_root');
  const release=JSON.parse(rootOwned(path.join(root,'RELEASE.json')));
  require(release.commit===path.basename(root)&&release.target==='diagnostic'&&release.mode==='disabled','wrong_catalog_release');
  for(const required of ['recovery/diagnostic_catalog_preflight.mjs','recovery/config/openclaw-2026.10.1-catalog-contract.json'])
    require(HASH.test(release.files?.[required]??''),'catalog_helper_not_in_release');
  for(const [name,expected] of Object.entries(release.files??{})) {
    require(!path.isAbsolute(name)&&!name.split('/').includes('..')&&HASH.test(expected),'invalid_catalog_release_path');
    require(sha(rootOwned(path.join(root,name)))===expected,'catalog_source_drift');
  }
}

export async function prepareCatalogContext(root,operation) {
  verifyCatalogInstallation(root);
  const runtime=await verifyCatalogRuntime(root);
  const approvalPath=path.join(root,'maintenance/catalog-preflight.json');
  const rawApproval=rootOwned(approvalPath),approval=JSON.parse(rawApproval);
  let gateway;
  const preflight=async()=>{
    await verifyCatalogRuntime(root);
    require(sha(rootOwned(approvalPath))===sha(rawApproval),'catalog_approval_changed');
    const source="import json,sys;from pathlib import Path;from recovery.diagnostic_profile_setup import inspect_setup;print(json.dumps(inspect_setup(Path(sys.argv[1]),'after'),sort_keys=True))";
    const result=spawnSync('/usr/bin/python3',['-B','-c',source,root],{encoding:'utf8',timeout:10000,maxBuffer:16384,
      cwd:root,env:{PATH:'/usr/bin:/bin',HOME,LANG:'C.UTF-8'}});
    require(!result.error&&result.status===0,'catalog_profile_inspection_failed');
    const raw=fs.readFileSync(HOME+'/.openclaw/openclaw.json');
    require(sha(raw)===approval.gateway_config_sha256,'catalog_gateway_config_drift');
    gateway=JSON.parse(raw).gateway;
    return {...JSON.parse(result.stdout),disabled:true,runtime_version:'2026.10.1'};
  };
  validateApproval(approval,operation,path.basename(root),Date.now()/1000);
  validateInspection(await preflight(),approval);
  return {approval,preflight,...runtime,gatewayToken:()=>gateway.auth.token};
}

async function main() {
  const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
  verifyCatalogInstallation(root);
  const args=process.argv.slice(2);
  if(stable(args)===stable(['--rehearse'])) {
    const runtime=await verifyCatalogRuntime(root);
    const checks={status:runtime.validateStatus(statusParams()),refresh:runtime.validateRefresh(refreshParams()),
      rejects_unknown:!runtime.validateRefresh({...refreshParams(),arbitraryCatalogField:true})};
    require(Object.values(checks).every(Boolean),'catalog_schema_rehearsal_failed');
    process.stdout.write(JSON.stringify({ok:true,label:'ACTUAL SCHEMA; SYNTHETIC PARAMS; ZERO RPC',checks,
      runtime_files_verified:runtime.files,model_calls:0,gateway_requests:0})+'\n');return;
  }
  require(args.length===2&&args[0]==='--operation'&&['check','refresh'].includes(args[1]),'invalid_catalog_operation');
  const operation=args[1],context=await prepareCatalogContext(root,operation);
  const {GatewayClient}=await import(pathToFileURL(PACKAGE+'/dist/plugin-sdk/gateway-runtime.js').href);
  let resolve,reject;const ready=new Promise((yes,no)=>{resolve=yes;reject=no;});
  const client=new GatewayClient({url:'ws://127.0.0.1:18789',token:context.gatewayToken(),clientName:'gateway-client',
    mode:'backend',role:'operator',scopes:operation==='refresh'?['operator.read','operator.write','operator.admin']:['operator.read'],
    sharedStateMode:'read-only',deviceIdentity:null,hostDeps:{logDebug(){},logError(){}},onHelloOk:resolve,onConnectError:reject});
  const timer=setTimeout(()=>{client.stop();process.exit(1);},60000);
  try {
    const result=await catalogPreflight({client,...context,operation,commit:path.basename(root),
      store:operation==='refresh'?catalogStore(path.join(root,'catalog-state'),context.approval.setup_id):null,
      connect:async()=>{client.start();await ready;}});
    process.stdout.write(JSON.stringify(result)+'\n');if(!result.ok)process.exitCode=2;
  } finally {clearTimeout(timer);await client.stopAndWait({timeoutMs:500});}
}

if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href) {
  console.log=console.info=console.warn=console.error=console.debug=()=>{};
  main().catch(()=>{process.stdout.write('{"ok":false,"reason":"catalog_preflight_failed_review_retained_state"}\n');process.exitCode=1;});
}
