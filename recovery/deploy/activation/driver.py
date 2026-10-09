"""Single-use authorized pilot driver. Cleanup is also independently host scheduled.

This packaged driver must be frozen and hashed before Camera1 is stopped. No model-generated
commands are executed here. The candidate supplies detection, diagnosis, action,
verification and notification policy. A failed prerequisite never issues a stop.
"""
from . import context as ctx
import signal
from .context import *
from .provision import arm_and_provision
from .steps import *

def close_all(reason):
 results={}
 for role in ['watchtower','sentry','worker']:
  code=r'''
import pathlib,sys,json,subprocess
r=pathlib.Path(ROOT);sys.path.insert(0,ROOT)
if (r/'maintenance/ACCESS.json').exists():
 p=subprocess.run(['/usr/bin/python3','-B','-m','recovery.maintenance_cleanup','--role',ROLE,'--commit',COMMIT],cwd=r,capture_output=True,text=True,timeout=50)
 print(json.dumps({'returncode':p.returncode,'result':json.loads(p.stdout) if p.stdout.strip() else None}))
else:print(json.dumps({'not_activated':True,'disabled':(r/'DISABLED').exists()}))
'''
  try:results[role]=remote(role,code,timeout=60)
  except Exception as e:results[role]={'cleanup_unconfirmed':str(e)}
 save('closure-'+str(int(time.time())),{'reason':reason,'roles':results})
 return results

def enable_observation():
 for role in ['watchtower','sentry','worker']:
  code=r'''
import pathlib,json,os,pwd,sys
r=pathlib.Path(ROOT);m=r/'maintenance';sys.path.insert(0,ROOT)
from recovery.observation_window import replace_json
p=json.loads((m/'owner-policy.json').read_bytes());p.update(mode='observe',policy_status='APPROVED');replace_json(m/'owner-policy.json',p)
os.chown(m/'owner-policy.json',0,pwd.getpwnam(USER).pw_gid);os.chmod(m/'owner-policy.json',0o640)
assert (r/'DISABLED').exists() and (m/'OBSERVATION_DISABLED').exists()
(m/'OBSERVATION_DISABLED').unlink()
from recovery.maintenance import check
w=check(p,reserve=2100)
print(json.dumps({'observation_gate_open':True,'repair_release_disabled':(r/'DISABLED').exists(),'deadline':w['deadline_epoch']}))
'''
  save(role+'-observation-enabled',remote(role,code))

def baseline_and_arm():
 code=r'''
import pathlib,sys,json,subprocess,time
r=pathlib.Path(ROOT);sys.path.insert(0,ROOT)
from recovery.pilot_safety import baseline
from recovery.observation_window import write_new
p=json.loads((r/'pilot.json').read_bytes());v=baseline(p);write_new(r/'maintenance/BASELINE.json',v)
print(json.dumps(v))
'''
 b=remote('watchtower',code);save('baseline',b)
 # Config was prepared and disabled; enable the exact scopes only now.
 for role in ['watchtower','sentry','worker']:
  code=r'''
import pathlib,json,sys,subprocess
r=pathlib.Path(ROOT);sys.path.insert(0,ROOT)
from recovery.maintenance import check
p=json.loads((r/'maintenance/owner-policy.json').read_bytes());check(p,reserve=2100)
paths=['DISABLED']+(['pilot-state/DISABLED','pilot-state/PAUSE_REPAIRS'] if ROLE=='watchtower' else ['diagnostic-state/DISABLED'] if ROLE=='sentry' else ['worker-state/DISABLED','worker-state/PAUSE_REPAIRS'])
for name in paths:
 assert (r/name).exists();(r/name).unlink()
if ROLE=='watchtower':
 prefix='bmes-rp-'+COMMIT[:12]
 for name in ['source','sweep','diagnose','dispatch','verify','notify']:
  subprocess.run(['systemctl','start',prefix+'@'+name+'.timer'],check=True,capture_output=True)
print(json.dumps({'exact_runtime_armed':ROLE,'paths_cleared':paths}))
'''
  save(role+'-runtime-armed',remote(role,code))
 return b

def fault_once(baseline,clock_bound):
 # Exact restore operator readiness was checked before activation. Require the
 # new lease, <60s baseline, measured clock bound and all-four API state again.
 code=r'''
import pathlib,sys,json,pwd,os,time
r=pathlib.Path(ROOT);m=r/'maintenance';sys.path.insert(0,ROOT)
from recovery.pilot_safety import stop_once
from recovery.observation_window import write_new
w=json.loads((m/'MAINTENANCE.json').read_bytes())
p=dict(mode='pilot',fault_approved=True,owner_maintenance=True,controlled_pilot=True,system='sentry-ser5',deployment=w['window_id'],owner_maintenance_policy=str(m/'owner-policy.json'),maintenance_expires_at=w['deadline_epoch'],camera=1,expected_cameras=[1,2,3,4],baseline_verified_at=BASELINE['baseline_verified_at'],clock_uncertainty_seconds=CLOCK_BOUND,fault_id=FAULT_ID)
write_new(m/'FAULT-CONFIG.json',p)
result=stop_once(p,m)
for name in ['FAULT.json','FAULT-RESULT.json']:
 if (m/name).exists():os.chown(m/name,0,pwd.getpwnam(USER).pw_gid);os.chmod(m/name,0o640)
print(json.dumps({'result':result,'fault':json.loads((m/'FAULT.json').read_bytes()) if (m/'FAULT.json').exists() else None,'receipt':json.loads((m/'FAULT-RESULT.json').read_bytes()) if (m/'FAULT-RESULT.json').exists() else None}))
'''
 save('FAULT-REQUESTED',{'at':time.time(),'fault':'manual_recording_stopped','camera':1,'outcome':'unknown_until_receipt'})
 v=remote('sentry','BASELINE='+repr(baseline)+'\nCLOCK_BOUND='+repr(clock_bound)+'\nFAULT_ID='+repr(str(uuid.uuid4()))+'\n'+code);save('fault',v)
 if not v['fault'] or not v['receipt'] or v['receipt']['outcome']!='api_accepted':raise RuntimeError('Controlled stop status unknown or blocked; no repeat')
 for role in ['watchtower','worker']:
  code=r'''
import pathlib,pwd,os,json,sys
r=pathlib.Path(ROOT);m=r/'maintenance';sys.path.insert(0,ROOT)
from recovery.observation_window import write_new
for name,value in [('FAULT.json',FAULT),('FAULT-RESULT.json',RECEIPT)]:
 write_new(m/name,value);os.chown(m/name,0,pwd.getpwnam(USER).pw_gid);os.chmod(m/name,0o640)
print(json.dumps({'fault_receipt_copied':True,'fault_id':FAULT['fault_id']}))
'''
  save(role+'-fault-receipts',remote(role,'FAULT='+repr(v['fault'])+'\nRECEIPT='+repr(v['receipt'])+'\n'+code))
 print('CAMERA1 STOP accepted; takeover',v['fault']['started_at']+300,'resolution',v['fault']['started_at']+1800,flush=True)
 return v['fault']

def wait_to(at,deadline):
 while time.time()<at:
  if time.time()>deadline-120:raise RuntimeError('Cleanup reserve reached')
  time.sleep(min(2,at-time.time()))

def before_clock(approval):
 from .preflight import prepare
 prepared=prepare()  # Real policy schema and full runtime plan, BEFORE any claim.
 # The approval is explicit operator input, never inferred from prior messages,
 # rehearsal results or an old readiness timestamp. Host activate rechecks it.
 if (set(approval)!={'pilot_id','live_scope_approved','restoration_ready','approved_at'}
     or approval['pilot_id']!=prepared['pilot_id']
     or approval['live_scope_approved'] is not True or approval['restoration_ready'] is not True
     or type(approval['approved_at']) not in (float,int)
     or not 0<=time.time()-approval['approved_at']<=240):
  raise ValueError('new live scope and fresh restoration readiness required')
 return prepared


def run(approval, prepared):
 ready=approval['approved_at']
 save('DRIVER-CLAIM',{'ready_at':ready,'started_at':time.time(),'candidate':ctx.COMMIT})
 w=arm_and_provision(ready,prepared);print('MAINTENANCE OPEN',w['start_epoch'],w['deadline_epoch'],flush=True)
 for role in ['sentry','watchtower']:
  save(role+'-authenticated-disabled-handshakes',remote(role,HANDSHAKES))
 configure(w,prepared)
 enable_observation()
 for number in [1,2]:
  if number==2:wait_to(last['finished']+30,w['deadline_epoch'])
  last,now=collection(number)
  if set(now['report']['assessment'].values())!={'recording'}:raise RuntimeError('All-four baseline incomplete; camera stop prohibited')
 # Refresh relative clock bounds immediately before the fault using independently
 # measured SSH request/response intervals, rather than synchronized flags.
 bounds={}
 for role in ['sentry','watchtower']:
  intervals=[]
  for _ in range(3):
   a=time.time();v=remote(role,'import time,json;print(json.dumps({"epoch":time.time()}))');b=time.time();intervals.append([v['epoch']-b,v['epoch']-a])
  bounds[role]=[max(x[0] for x in intervals),min(x[1] for x in intervals)]
  if bounds[role][0]>bounds[role][1]:raise RuntimeError('Inconsistent clock samples; no fault')
 relative=[bounds['sentry'][0]-bounds['watchtower'][1],bounds['sentry'][1]-bounds['watchtower'][0]]
 uncertainty=max(abs(x) for x in relative);save('clock-before-fault',{'bounds':bounds,'sentry_minus_watchtower':relative,'absolute_bound':uncertainty})
 if uncertainty>2:raise RuntimeError('Clock uncertainty exceeds 2 seconds; no fault')
 baseline=baseline_and_arm()
 # Verify independent sweep scheduling before the stop. No source fault yet.
 time.sleep(3)
 code=r'''
import pathlib,subprocess,json
p=subprocess.run(['sudo','-n','-u','ddk-watchtower','/usr/bin/env','--chdir='+ROOT,'/usr/bin/python3','-B','-m','recovery.cli','--config','pilot.json','--state','pilot-state','health'],capture_output=True,text=True,timeout=10)
assert p.returncode==0
print(p.stdout)
'''
 save('watchdog-before-fault',remote('watchtower',code))
 before=status('immediately-before-fault')
 assert not before['pilot']['incidents'] and not before['pilot']['jobs'] and not before['pilot']['notifications']
 if time.time()>w['start_epoch']+570:raise RuntimeError('Fault start reserve exhausted')
 fault=fault_once(baseline,uncertainty)
 save('fault-deadlines',{'takeover':fault['started_at']+300,'resolution':fault['started_at']+1800,'maintenance':w['deadline_epoch']})
 for number in range(3,35):
  wait_to(last['finished']+30,w['deadline_epoch'])
  last,now=collection(number)
  pilot=now['pilot'];print('PILOT',json.dumps({'incidents':[{k:r.get(k) for k in ['id','state','attempts','escalation','deadline']} for r in pilot['incidents']],'jobs':[{k:r.get(k) for k in ['kind','state','outcome']} for r in pilot['jobs']]}),flush=True)
  if any(r.get('escalation') in ['manual_takeover_due','manual_takeover'] for r in pilot['incidents']):raise RuntimeError('Manual restoration takeover required')
  if any(r['state']=='resolved' for r in pilot['incidents']):
   # Give the independent notifier its approved bounded delivery opportunity.
   for i in range(20):
    end=status('delivery-finish-%02d'%i)
    if not any(n['state'] in ['pending','leased'] for n in end['pilot']['notifications']):break
    wait_to(time.time()+5,w['deadline_epoch'])
   save('PILOT-FINISHED',{'at':time.time(),'result':'resolved','status':end});return
  if time.time()>=fault['started_at']+1800:raise RuntimeError('Fixed resolution deadline expired')
 raise RuntimeError('Finite collection budget ended without resolution')

def main():
 import argparse
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('command',choices=['rehearse','activate'])
 parser.add_argument('--commit',required=True);parser.add_argument('--artifacts',required=True)
 parser.add_argument('--approval');parser.add_argument('--execute-live',action='store_true')
 args=parser.parse_args();ctx.initialize(args.commit,args.artifacts)
 from .preflight import prepare
 if args.command=='rehearse':
  if args.approval or args.execute_live:raise ValueError('rehearsal never accepts activation authority')
  p=prepare();save('REHEARSAL',{'actual_policy_valid':True,'pilot_id':p['pilot_id'],
    'central_sha256':p['central_sha256'],'inventory_sha256':p['inventory_sha256'],
    'clock_started':False,'credentials_issued':False,'settings_changed':False})
  print('PASS: actual policy and complete plan validated; no maintenance clock started');return
 if not args.execute_live or not args.approval:raise ValueError('separate explicit live execution approval required')
 approval=json.loads(P(args.approval).read_bytes())
 prepared=before_clock(approval)
 def interrupted(signum,frame):raise SystemExit('supervisor interrupted')
 signal.signal(signal.SIGTERM,interrupted)
 # Preflight failure above does not consume or close a prepared pilot. Once the
 # claim is attempted every exit runs cleanup; crashes cannot renew identities.
 reason='completed'
 try:run(approval,prepared)
 except BaseException as e:
  reason=type(e).__name__;save('PILOT-STOP',{'at':time.time(),'reason':reason,'manual_recording_check_required':(ctx.BASE/'FAULT-REQUESTED.json').exists()})
  if (ctx.BASE/'FAULT-REQUESTED.json').exists():print('MANUAL RESTORATION CHECK REQUIRED: inspect Camera1 Record control now; remote stop/action status may be unknown.',flush=True)
  print('STOP: '+reason+'; no automatic retry',flush=True)
  raise
 finally:print('CLEANUP',json.dumps(close_all(reason)),flush=True)


if __name__=='__main__':main()
