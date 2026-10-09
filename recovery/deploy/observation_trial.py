"""Single finite task run; rejects old local claim and always requests host cleanup."""
import pathlib, json, subprocess, shlex, time, datetime as dt, signal, sys, hashlib
from recovery.deploy import observation_operator as op
from recovery.observation_acceptance import qualification
P=pathlib.Path

def setup_code(role):
 code='import sys,types,json;sys.path.insert(0,'+repr(op.ROOTS[role])+')\n'
 code+='from recovery import observation_window\nns={"__name__":"installer"}\n'
 code+='exec(compile('+repr((op.REPO/'recovery/deploy/observation_install.py').read_text())+',"observation_install.py","exec"),ns)\n'
 return code

def start():
 before=op.status('trial-before')
 now=time.time()
 if now+1800>op.END:raise RuntimeError('insufficient task budget for one bounded window')
 load=json.loads((op.LOCAL/'load-preflight.json').read_bytes())
 claim=dict(start_epoch=now,deadline_epoch=now+1800,task_deadline_epoch=op.END,
            recorder_pid=load['recorder_pid'],load_limits=load['proposed_stop_limits'])
 op.save('WINDOW-CLAIM',claim) # O_EXCL: never restart/refill this allowance.
 for role in ['watchtower','sentry']:
  v=op.call(role,'arm',claim);op.save(role+'-armed',v);print(role,'cleanup independently armed',flush=True)
 hostkey=op.remote('watchtower',"from pathlib import Path;import json;print(json.dumps({'host_public':Path('/etc/ssh/ssh_host_ed25519_key.pub').read_text().strip()}))")
 v=op.call('sentry','credentials',hostkey);public=v.pop('report_public');op.save('sentry-credentials',v)
 v=op.call('watchtower','credentials',{'report_public':public});op.save('watchtower-credentials',v)
 code=setup_code('watchtower')+'print(json.dumps(ns["receive_secret"]('+repr(op.WINDOW_ID)+')))'
 source=subprocess.Popen(['ssh','-T','-o','BatchMode=yes',op.HOSTS['sentry'],'sudo -n cat '+op.DIRS['sentry']+'/report.secret'],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
 target=subprocess.Popen(['ssh','-T','-o','BatchMode=yes',op.HOSTS['watchtower'],'sudo -n python3 -B -c '+shlex.quote(code)],stdin=source.stdout,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
 source.stdout.close();out,err=target.communicate(timeout=25);source.wait(timeout=5)
 if source.returncode or target.returncode or json.loads(out)!={'provisioned':True}:raise RuntimeError('scoped secret transfer failed; cleanup required')
 # Verify the entire forced-command/sudo/import route while BOTH policies remain
 # disabled. This authenticates only; normal_transport exits before intake.
 code='import sys,json,subprocess;sys.path.insert(0,'+repr(op.ROOTS['sentry'])+');from recovery.observation_window import ssh_argv;from pathlib import Path\n'
 code+='p=json.loads(Path('+repr(op.DIRS['sentry']+'/policy.json')+').read_bytes());assert p["mode"]=="disabled"\n'
 code+='r=subprocess.run(["sudo","-n","-u","bmess-ii"]+ssh_argv(p),input="{}",text=True,capture_output=True,timeout=10)\n'
 code+='assert r.returncode==0 and json.loads(r.stdout)=={"disabled":True},"disabled forced-command route failed"\nprint(json.dumps({"authenticated_route_disabled":True}))'
 op.save('disabled-authenticated-route',op.remote('sentry',code))
 for role in ['watchtower','sentry']:
  v=op.call(role,'enable');op.save(role+'-enabled',v)
 print('WINDOW OPEN',json.dumps(claim),flush=True)
 return before,claim

def check_humans(before,after):
 human=lambda v:[r for r in v['checks'] if not r['check_key'].startswith('recording_')]
 if human(before)!=human(after) or before['confirmations']!=after['confirmations']:raise RuntimeError('human check/confirmation drift')

def checked(label,before):
 v=op.status(label);check_humans(before,v);return v

def camera_status(v):return {r['check_key']:r['status'] for r in v['checks'] if r['check_key'].startswith('recording_')}

def wait_until(deadline,claim):
 while time.time()<deadline:
  if time.time()>claim['deadline_epoch']-110:raise RuntimeError('cleanup reserve reached')
  time.sleep(min(5,max(.01,deadline-time.time())))

def collection(number,before,claim):
 checked('collection-%02d-before'%number,before)
 if time.time()>claim['deadline_epoch']-120:raise RuntimeError('no complete collection allowance remains')
 code='import os,sys,json;os.chdir('+repr(op.ROOTS['sentry'])+');sys.path.insert(0,os.getcwd());from recovery.observation_window import collect;print(json.dumps(collect('+repr(op.DIRS['sentry'])+')))'
 v=op.remote('sentry',code,timeout=105);v['collection_number']=number;op.save('collection-%02d'%number,v)
 result=v.get('result',{})
 if v.get('exit_code') or result.get('delivered') is not True:raise RuntimeError('collection/delivery failed; uncertain result retained, no retry')
 after=checked('collection-%02d-after'%number,before)
 stored=after['report'];receipt=result['receipt']
 if (not stored or stored['digest']!=result['digest'] or stored['payload']!=result['payload']
  or stored['id']!=receipt['report_id'] or receipt.get('http_status')!=202
  or dt.datetime.fromisoformat(stored['observed_at'])>dt.datetime.fromisoformat(stored['received_at'])):raise RuntimeError('receiver correlation/precision mismatch')
 print('ACCEPTED',number,'report',receipt['report_id'],'elapsed',round(v['elapsed_seconds'],3),'checks',camera_status(after),flush=True)
 return v,after

def wait_checks(label,expected,before,claim):
 # Installed guard timer runs every 120 seconds. Allow that cadence plus its
 # ordinary sweep time; every wait still enforces the original cleanup reserve.
 for n in range(31):
  v=checked(label+'-%02d'%n,before)
  if camera_status(v)==expected:return v
  wait_until(time.time()+5,claim)
 raise RuntimeError('guard checklist did not match within bounded polling sequence')

def run():
 before,claim=start();rows=[]
 # Pin the installed policy, not fields chosen from the first submitted report.
 fields=('mode','policy_status','measurement_version','system_id','deployment_id',
         'inventory_version','cycle_id','camera_ids','disk_identity_digest',
         'report_fresh_seconds','media_age_seconds')
 code='from pathlib import Path;import json;p=json.loads(Path('+repr(op.DIRS['watchtower']+'/policy.json')+').read_bytes());print(json.dumps({k:p[k] for k in '+repr(fields)+'}))'
 policy=op.remote('watchtower',code)
 if policy['deployment_id']!=op.WINDOW_ID or policy['cycle_id']!=op.BINDING['cycle_id']:
  raise RuntimeError('qualification policy binding changed')
 op.save('qualification-policy',policy)
 for i in range(1,18):
  if rows:wait_until(rows[-1]['completed_local_epoch']+30,claim)
  value,status=collection(i,before,claim);value['completed_local_epoch']=time.time();rows.append(value)
  sequence=qualification(rows,policy,claim['start_epoch'],claim['deadline_epoch'])
  op.save('qualification-%02d'%i,sequence)
  print('SAMPLED QUALIFICATION',sequence['consecutive_sampled_qualification'],
        'current ranges',[(r['report_ids'][0],r['report_ids'][-1],r['span_seconds']) for r in sequence['candidate_ranges']],flush=True)
  if sequence['consecutive_sampled_qualification']:break
 if not sequence['consecutive_sampled_qualification']:
  # A genuine stopped/unknown camera can prevent rollover proof. Still complete
  # the independent reporting-expiry/resumption checks in this same allowance.
  print('PARTIAL: consecutive sampled rollover sequence not established; continuing expiry checks',flush=True)
 payload=rows[-1]['result']['payload']
 # Compute expected technical states from actual reports; preserve genuine unknown/stopped.
 sys.path.insert(0,str(op.REPO))
 from recovery.normal_evidence import assess
 states=assess(payload,policy,time.time());expected={'recording_%s_growing'%c:{'recording':'PASS','stopped':'FAIL','unknown':'PENDING'}[s] for c,s in states.items()}
 positive=wait_checks('fresh-checks',expected,before,claim)
 op.save('fresh-baseline',positive)
 # Pause ONLY new foreground reporting. Recorder/legacy guard keep running.
 pause_until=dt.datetime.fromisoformat(payload['observed_at']).timestamp()+190
 print('PAUSING reporting until',dt.datetime.fromtimestamp(pause_until,dt.timezone.utc).isoformat(),flush=True)
 wait_until(pause_until,claim)
 stale=wait_checks('stale-checks',{'recording_%s_growing'%c:'PENDING' for c in range(1,5)},before,claim)
 if stale['report']['id']!=rows[-1]['result']['receipt']['report_id'] or stale['report']['age_seconds']<=180:raise RuntimeError('stale proof missing')
 op.save('stale-baseline',stale)
 number=len(rows)+1
 resumed,status=collection(number,before,claim);rows.append(resumed)
 payload=resumed['result']['payload'];states=assess(payload,policy,time.time())
 expected={'recording_%s_growing'%c:{'recording':'PASS','stopped':'FAIL','unknown':'PENDING'}[s] for c,s in states.items()}
 restored=wait_checks('resumed-checks',expected,before,claim);op.save('resumed-baseline',restored)
 script=P('/home/astro/Projects/bmes-recovery-20260927/.local/observation-integration/independent_playback_host.py').read_text()
 independent=op.remote('sentry',script);op.save('independent-playback',independent)
 # The deliberate expiry pause is a boundary, never a bridge between two green
 # snapshots. Resumption is evaluated separately, without adding it to sequence.
 resumed_evidence=qualification([resumed],policy,claim['start_epoch'],claim['deadline_epoch'])
 outcome='QUALIFIED_SAMPLED_RANGE' if sequence['consecutive_sampled_qualification'] else 'PARTIAL'
 op.save('ACCEPTANCE',{'schema_version':2,'at':time.time(),'reports':len(rows),
   'recording_result':outcome,'pre_pause_qualification':sequence,
   'resumed_report':resumed_evidence,
   'fresh_checks':camera_status(positive),'stale_checks':camera_status(stale),'resumed_checks':camera_status(restored),
   'freshness_transition_checked':True,'stale_age':stale['report']['age_seconds'],
   'physical_scene_confirmation':'separate owner confirmation required',
   'cleanup':'pending independent shutdown verification','live_recording_samples_only':True})
 print('EXECUTION FINISHED; recording result '+outcome+'; closing observation (cleanup verification pending)',flush=True)

if __name__=='__main__':
 def interrupted(*_):raise KeyboardInterrupt()
 for sig in [signal.SIGTERM,signal.SIGHUP,signal.SIGINT]:signal.signal(sig,interrupted)
 try:run()
 except BaseException as exc:
  op.save('TRIAL-STOP',{'at':time.time(),'type':type(exc).__name__,'reason':str(exc)})
  print('TRIAL STOP',type(exc).__name__,str(exc),flush=True)
 finally:op.shutdown('trial_finished_or_stopped')
