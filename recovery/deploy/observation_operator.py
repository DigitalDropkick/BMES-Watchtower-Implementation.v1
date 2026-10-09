"""Private task driver. Only nonsecret measurement/status output is retained."""
import contextlib, datetime as dt, hashlib, json, os, pathlib, shlex, subprocess, sys, time
P=pathlib.Path
REPO=P(__file__).resolve().parents[2]
LOCAL=REPO/'.local/unattended-20261009'
WINDOW_ID='sentry-observation-20261009-0356'
END=dt.datetime.fromisoformat('2026-10-09T07:56:21+00:00').timestamp()
HOSTS={'sentry':'sentry','watchtower':'astro@100.96.25.43'}
ROOTS={'sentry':'/home/bmess-ii/bmes-repair-pilot','watchtower':'/opt/ddk-watchtower/bmes-repair-pilot'}
DIRS={k:v+'/observation-windows/'+WINDOW_ID for k,v in ROOTS.items()}
BINDING={'cycle_id':'4527399c-cf39-4aed-ab6a-6956b4dc573f','state_changed_at':'2026-10-07T00:26:18Z'}
TASK=None
# A new approval gets a separate manifest, audit directory and immutable claim.
# The historical default still refers to the closed overnight window.
if os.environ.get('BMES_OBSERVATION_TASK_FILE'):
 TASK=json.loads(P(os.environ['BMES_OBSERVATION_TASK_FILE']).read_bytes())
 import re
 if not re.fullmatch(r'sentry-observation-[0-9]{8}-[0-9]{4}',TASK['window_id']):raise ValueError('window identity')
 began=dt.datetime.fromisoformat(TASK['acknowledged_at']).timestamp()
 END=dt.datetime.fromisoformat(TASK['task_deadline']).timestamp()
 if not 0 < END-began <= 14400:raise ValueError('task duration exceeds approval')
 WINDOW_ID=TASK['window_id'];BINDING=TASK['binding']
 LOCAL=(REPO/TASK['audit_directory']).resolve()
 if not LOCAL.is_relative_to(REPO/'.local'):raise ValueError('audit directory must be project-local')
 DIRS={k:v+'/observation-windows/'+WINDOW_ID for k,v in ROOTS.items()}
def remote(role,code,timeout=30):
 r=subprocess.run(['ssh','-T','-o','BatchMode=yes','-o','ConnectTimeout=8',HOSTS[role],'sudo -n /usr/bin/python3 -B -'],input=code,capture_output=True,text=True,timeout=timeout)
 if r.returncode:raise RuntimeError(role+': '+r.stderr[-2500:])
 return json.loads(r.stdout)
def save(name,value):
 path=LOCAL/(name+'.json')
 with path.open('x') as f:json.dump(value,f,indent=2);f.write('\n')
 return value
def call(role,action,payload=None,timeout=60):
 # Installer input is administrative source/nonsecret configuration, never report input.
 code='import sys,types,json;sys.path.insert(0,'+repr(ROOTS[role])+')\n'
 code+='import recovery\nm=types.ModuleType("recovery.observation_window");sys.modules[m.__name__]=m;recovery.observation_window=m\n'
 code+='exec(compile('+repr((REPO/'recovery/observation_window.py').read_text())+',"observation_window.py","exec"),m.__dict__)\n'
 code+='ns={"__name__":"installer"};exec(compile('+repr((REPO/'recovery/deploy/observation_install.py').read_text())+',"observation_install.py","exec"),ns)\n'
 code+='print(json.dumps(ns['+repr(action)+']('+repr(WINDOW_ID)+((', '+repr(payload)) if payload is not None else '')+')))\n'
 return remote(role,code,timeout)
def status(label):
 script=P('/home/astro/Projects/bmes-recovery-20260927/.local/observation-integration/status_host.py').read_text()
 # Historical helper reads the old policy path for its summary; explicitly add new policy state.
 script=script.replace("c.close();print(json.dumps(out))", "out['window_policy_mode']=json.loads(P("+repr(DIRS['watchtower']+'/policy.json')+").read_bytes())['mode'];c.close();print(json.dumps(out))")
 v=remote('watchtower',script);save(label,v)
 if v['state']!={'state':'SETUP','changed_at':BINDING['state_changed_at']} or v['cycle']!={'cycle_id':BINDING['cycle_id'],'completed_at':None}:raise RuntimeError('SETUP/cycle drift')
 return v
def stage():
 if time.time()>=END:raise RuntimeError('task authorization expired')
 commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=REPO,text=True).strip()
 paths=['recovery/observation_window.py','recovery/normal_transport.py','recovery/normal_evidence.py','recovery/staged/sentry_normal_guard.py']
 sources={n:(REPO/n).read_text() for n in paths}
 for role in HOSTS:
  root=ROOTS[role]
  if TASK:
   expected=TASK['expected_source_hashes'][role]
   required={root+'/'+n for n in paths}
   if role=='watchtower':required.add('/opt/ddk-watchtower/app/field_report_receiver.py')
   if set(expected)!=required:raise ValueError('incomplete reviewed installed-source baseline')
  else:
   expected={root+'/'+n:hashlib.sha256(subprocess.check_output(['git','show','5652c6d:'+n],cwd=REPO)).hexdigest() for n in paths if n!='recovery/observation_window.py'}
   if role=='watchtower':expected['/opt/ddk-watchtower/app/field_report_receiver.py']='d1efabd635ba0700661843ec11aab098b2c1b85a6cb2e2c4f8e0a524bd8865e8'
  v=call(role,'stage',{'sources':sources,'expected':expected,'binding':BINDING,'commit':commit})
  save(role+'-staged',v);print(role,'staged; imports:',v['imports_result'],flush=True)
def install():
 for role in HOSTS:
  v=call(role,'install');save(role+'-installed',v);print(role,'installed disabled;',v['refreshed'],flush=True)
def shutdown(reason='completed'):
 results={}
 for role in HOSTS:
  try:
   code='import sys,json;sys.path.insert(0,'+repr(ROOTS[role])+');from recovery.observation_window import close;print(json.dumps(close('+repr(DIRS[role])+','+repr(reason)+')))'
   results[role]=remote(role,code)
  except Exception as e:results[role]={'cleanup_error':str(e)}
 name='shutdown-'+dt.datetime.now(dt.timezone.utc).strftime('%H%M%S%f')
 save(name,results);print('SHUTDOWN',json.dumps(results),flush=True)
 return results
if __name__=='__main__':
 action=sys.argv[1]
 if action=='stage':stage()
 elif action=='install':install()
 elif action=='close':shutdown('operator_close')
