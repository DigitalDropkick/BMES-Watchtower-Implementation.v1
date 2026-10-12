// Test-only Gateway replacement. Executes the production adapter, no sockets.
import {investigate} from '../../openclaw_bound_gateway.mjs';
let raw='';for await(const chunk of process.stdin) raw+=chunk;
const env=JSON.parse(raw), b=JSON.parse(process.argv[2]), mode=process.argv[3];
const job=env.job;
const client={async request(method,params,options) {
  if(method==='tools.effective')return {agentId:b.agent_id,groups:[]};
  if(mode==='auth')throw new Error('synthetic authentication failure');
  options.onAccepted({status:'accepted',runId:job.run_id,sessionKey:job.session_key,agentId:b.agent_id});
  const result={schema:1,job:job.id,incident:job.incident,run_id:job.run_id,session_key:job.session_key,
    classification:'connection_test',proposed_action:null,
    evidence:[{ref:job.snapshot.ref,digest:job.snapshot.digest,observed_at:job.snapshot.observed_at}]};
  if(mode==='bad-schema')result.proposed_action='arbitrary shell command';
  const ref={provider:b.provider,model:b.model};
  return {status:'ok',runId:job.run_id,result:{payloads:[{text:JSON.stringify(result)}],meta:{
    agentMeta:{...ref,sessionId:'synthetic-internal-session',agentHarnessId:'openclaw',credentialSource:{kind:'profile'},
      terminalReceipt:{runId:job.run_id,sessionId:'synthetic-internal-session',requested:ref,
        effective:{...ref,responseModel:b.model},rerouted:false,successfulToolNames:[]}},
    executionTrace:{runner:'embedded',fallbackUsed:false,winnerProvider:b.provider,winnerModel:b.model,
      attempts:[{...ref,result:'success',stage:'assistant'}]}}}};
}};
try {await investigate(client,env,item=>process.stdout.write(JSON.stringify(item)+'\n'),()=>b,()=>job.started);}
catch {process.exitCode=1;}
