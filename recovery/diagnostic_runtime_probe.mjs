// Finite read-only installed-code rehearsal. Synthetic objects, zero RPCs/keys.
import fs from 'node:fs';
import os from 'node:os';
const print = s => process.stdout.write(JSON.stringify(s)+'\n');
console.log = console.warn = console.error = console.info = console.debug = () => {};
try {
  const args = process.argv.slice(2);
  const system = args.length === 0 ? 'sentry-ser5' : args.length === 2 && args[0] === '--system' ? args[1] : null;
  const hosts = {
    'sentry-ser5': {user:'bmess-ii', hostname:'bmess2', profile:'anthropic:bmes-sentry-diagnostic'},
    'argus-ser5': {user:'bmesecurity', hostname:'bmesecurity-SER', profile:'anthropic:bmes-argus-diagnostic'},
  };
  const host = hosts[system];
  if (!host || os.userInfo().username !== host.user || process.getuid() !== 1000
      || os.hostname() !== host.hostname) throw new Error('wrong account');
  const packageRoot = '/home/'+host.user+'/.npm-global/lib/node_modules/openclaw';
  if (JSON.parse(fs.readFileSync(packageRoot+'/package.json','utf8')).version !== '2026.10.1') throw new Error('unsupported');
  const root = 'file://'+packageRoot+'/dist/';
  const schema = await import(root+'src-l2dWvEsN.mjs');
  const tools = await import(root+'attempt-tool-construction-plan-7h3_PwTS.mjs');
  const order = await import(root+'order-CvsG32U_.mjs');
  const auth = await import(root+'provider-model-route-auth-Cbwct-ZM.mjs');
  const persisted = await import(root+'persisted-DvxBmoO8.mjs');
  const scope = await import(root+'agent-scope-CG17uXFn.mjs');
  const heartbeat = await import(root+'heartbeat-config--CDRLwW6.mjs');
  const before = {agents:{defaults:{heartbeat:{every:'6h'}},entries:{main:{}}}};
  const after = structuredClone(before);
  after.agents.entries.main.heartbeat = {};
  after.agents.entries['bmes-diagnostic'] = {heartbeat:{every:'0m'}};
  const activeCadences = cfg => Object.fromEntries(heartbeat.r(cfg)
    .map(a => [a.agentId, heartbeat.o(cfg, undefined, a.heartbeat)]).filter(([,ms])=>ms !== null));
  const request = {message:'synthetic schema inspection; NOT submitted',agentId:'bmes-diagnostic',
    sessionKey:'agent:bmes-diagnostic:subagent:bmes-recovery-diagnostics',
    expectedExistingSessionId:'00000000-0000-4000-8000-000000000001',
    expectedExistingSessionLifecycleRevision:'00000000-0000-4000-8000-000000000002',
    idempotencyKey:'00000000-0000-4000-8000-000000000003',timeout:59,
    deliver:false,disableMessageTool:true,sessionEffects:'internal',modelRun:true,promptMode:'none'};
  const profile = {kind:'profile',profileId:host.profile,provider:'anthropic',
    mode:'api_key',readiness:'ready',cooldown:'clear'};
  const source = auth.c({profiles:[profile],explicitOrder:true,preferredProfileId:profile.profileId,
    declaredProfileCount:2,fallback:{kind:'direct',mode:'api-key',readiness:'ready',evidence:'environment',authorization:'ambient'}});
  const decision = auth.a({provider:'anthropic',plan:source});
  const merged = persisted.o({version:1,profiles:{'anthropic:production':{type:'api_key',provider:'anthropic',key:'synthetic-production'}},order:{anthropic:['anthropic:production']}},
    {version:1,profiles:{[profile.profileId]:{type:'api_key',provider:'anthropic',key:'synthetic-diagnostic'}},order:{anthropic:[profile.profileId]}});
  const checks = {
    schema_valid:schema.n(request),
    schema_rejects_unknown_profile_parameter:!schema.n({...request,authProfileId:profile.profileId}),
    raw_model_constructs_no_tools:tools.r({isRawModelRun:true,forceMessageTool:true}).constructTools === false,
    local_order_wins:JSON.stringify(order.m({providerKey:'anthropic',providerAuthKey:'anthropic',storeOrder:merged.order,configuredOrder:{anthropic:['anthropic:production']}}).order) === JSON.stringify([profile.profileId]),
    pin_alone_preserves_fallback:order.r({profileIds:['anthropic:production']},profile.profileId).profileIds.length === 2,
    singleton_auth_attempt:decision.attempts.length === 1 && decision.attempts[0].source.profileId === profile.profileId,
    user_model_pin_disables_fallbacks:JSON.stringify(scope.p({cfg:{agents:{defaults:{model:{primary:'xai/other',fallbacks:['xai/fallback']}}}},agentId:'bmes-diagnostic',sessionKey:request.sessionKey,hasSessionModelOverride:true,modelOverrideSource:'user'})) === '[]',
    heartbeat_preservation:JSON.stringify(activeCadences(before)) === JSON.stringify(activeCadences(after))
      && activeCadences(after).main === 21600000 && !('bmes-diagnostic' in activeCadences(after)),
  };
  print({label:'ACTUAL INSTALLED MODULES; SYNTHETIC INPUT ONLY',system,user:host.user,uid:process.getuid(),checks,
    pass:Object.values(checks).every(Boolean),model_calls:0,gateway_requests:0});
  if (!Object.values(checks).every(Boolean)) process.exitCode=1;
} catch {
  print({pass:false,reason:'bounded_installed_contract_probe_failed',model_calls:0,gateway_requests:0});
  process.exitCode=1;
}
