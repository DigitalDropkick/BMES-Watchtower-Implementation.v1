"""Explicit runtime steps for one already approved maintenance lease."""
from . import context as ctx
from .context import *
from .configuration import configs

HANDSHAKES=r'''
import pathlib,pwd,subprocess,json,sys
r=pathlib.Path(ROOT);u=pwd.getpwnam(USER)
targets=[('report_ed25519','astro@100.96.25.43','bmes-sentry-recording-report-v1')] if ROLE=='sentry' else [('id_ed25519_diagnostic','ddropkick@100.122.49.102','bmes-repair-pilot-diagnostic-v1'),('id_ed25519_repair','ddropkick@100.122.49.102','bmes-repair-pilot-action-v1')]
results=[]
for key,destination,command in targets:
 argv=['sudo','-n','-u',USER,'ssh','-F','/dev/null','-T','-o','BatchMode=yes','-o','IdentitiesOnly=yes','-o','IdentityAgent=none','-o','ConnectTimeout=5','-o','StrictHostKeyChecking=yes','-o','UserKnownHostsFile='+ROOT+'/maintenance/ssh/known_hosts','-o','GlobalKnownHostsFile=/dev/null','-i',ROOT+'/maintenance/ssh/'+key,destination,command]
 p=subprocess.run(argv,input='{}',text=True,capture_output=True,timeout=12)
 if p.returncode:raise RuntimeError('Authenticated disabled handshake failed: '+key+' code='+str(p.returncode))
 v=json.loads(p.stdout)
 assert v.get('disabled') is True or v.get('outcome')=='disabled'
 bad=subprocess.run(argv[:-1]+['not-authorized'],input='{}',text=True,capture_output=True,timeout=12)
 assert bad.returncode==126
 results.append({'command':command,'authenticated':True,'disabled_reply':v,'wrong_command_rejected':True,'source_account':USER})
print(json.dumps(results))
'''

VALIDATE_WATCHTOWER=r'''
import pathlib,json,sys,hashlib
r=pathlib.Path(ROOT);sys.path.insert(0,ROOT)
from recovery.deploy.activation.validation import validate_configs
central=pathlib.Path('/etc/ddk-watchtower/blue-field-policy.json')
raw=central.read_bytes();value=json.loads(raw)
prepared=validate_configs(VALUES,NORMAL,value,COMMIT)
print(json.dumps({'valid':True,'central_sha256':hashlib.sha256(raw).hexdigest(),
 'prepared_sha256':hashlib.sha256(json.dumps(prepared,sort_keys=True).encode()).hexdigest()}))
'''

WRITE_CONFIGS=r'''
import pathlib,json,os,pwd,sys,hashlib
r=pathlib.Path(ROOT);m=r/'maintenance';u=pwd.getpwnam(USER);sys.path.insert(0,ROOT)
from recovery.observation_window import replace_json,write_new
from recovery.deploy.activation.validation import validate_configs
from recovery.owner_maintenance import authorization,authority
assert (r/'DISABLED').exists() and (m/'OBSERVATION_DISABLED').exists()
# All actual policy checks happen BEFORE the first write, even during apply.
if ROLE=='watchtower':
 central=pathlib.Path('/etc/ddk-watchtower/blue-field-policy.json');raw=central.read_bytes()
 if hashlib.sha256(raw).hexdigest()!=CENTRAL_SHA256:raise ValueError('central policy drift')
 value=validate_configs(VALUES,NORMAL,json.loads(raw),COMMIT)
 import sqlite3
 with sqlite3.connect('file:/opt/ddk-watchtower/data/watchtower.db?mode=ro',uri=True) as db:
  db.execute('PRAGMA query_only=ON');authority(db,authorization(json.loads((m/'owner-policy.json').read_bytes())))
 files={'pilot.json':VALUES['controller'],'maintenance/owner-routes.json':VALUES['routes'],'maintenance/normal-evidence.json':NORMAL}
elif ROLE=='sentry':
 from recovery.deploy.activation.preflight import collector_policy
 collector=collector_policy(r)
 if collector['static_inventory_digest']!=INVENTORY_SHA256 or collector['disk_identity_digest']!=DISK_SHA256:
  raise ValueError('inventory/storage drift')
 files={'diagnostic.json':VALUES['diagnostic'],'maintenance/collector.json':collector}
else:files={'worker.json':VALUES['worker']}
for name,config in files.items():
 path=r/name
 if path.is_symlink() or not path.parent.is_dir():raise ValueError('unsafe configuration destination')
 if path.exists() and json.loads(path.read_bytes()).get('mode','disabled')!='disabled':raise ValueError('configuration already active')
for name,config in files.items():
 path=r/name
 if path.exists():replace_json(path,config)
 else:write_new(path,config)
 os.chown(path,0,u.pw_gid);os.chmod(path,0o640)
if ROLE=='watchtower':
 if central.read_bytes()!=raw:raise ValueError('central policy drift during apply')
 replace_json(central,value);os.chown(central,0,u.pw_gid);os.chmod(central,0o640)
print(json.dumps({'written':sorted(files),'disabled_marker_present':True}))
'''


def configure(window, prepared):
 # Re-materialize only the absolute expiry. Identity, inventory, session and
 # baseline binding come from the complete successful BEFORE-CLOCK preflight.
 values=configs(window['window_id'],window['deadline_epoch'],prepared['session'],
                prepared['allowance'],prepared['setup_changed_at'])
 for role in ['watchtower','sentry','worker']:
  prefix='VALUES='+repr(values)+'\nNORMAL='+repr(prepared['normal'])+'\nCENTRAL_SHA256='+repr(prepared['central_sha256'])+'\nINVENTORY_SHA256='+repr(prepared['inventory_sha256'])+'\nDISK_SHA256='+repr(prepared['disk_sha256'])+'\n'
  save(role+'-live-configs',remote(role,prefix+WRITE_CONFIGS))
 return values

COLLECT=r'''
import pathlib,sys,json,subprocess,time,hashlib
r=pathlib.Path(ROOT);m=r/'maintenance';sys.path.insert(0,ROOT)
from recovery.maintenance import check,preflight_remote
p=json.loads((m/'collector.json').read_bytes());check(p,reserve=105);preflight_remote(p)
unit='bmes-rp-'+COMMIT[:12]+'-sample-'+str(NUMBER)
out=m/'runtime'/('sample-'+str(NUMBER)+'.json');assert not out.exists()
began=time.time()
argv=['systemd-run','--unit='+unit,'--wait','--property=Type=oneshot','--property=User=bmess-ii','--property=WorkingDirectory='+ROOT,
 '--property=TimeoutStartSec=90','--property=TimeoutStopSec=2','--property=KillMode=control-group','--property=CPUQuota=40%','--property=MemoryMax=512M','--property=CPUAccounting=yes','--property=MemoryAccounting=yes','--property=Nice=10',
 '--property=NoNewPrivileges=yes','--property=ProtectSystem=strict','--property=ProtectHome=read-only','--property=PrivateTmp=yes','--property=UMask=0077','--property=StandardOutput=append:'+str(out),'--property=StandardError=null',
 '/usr/bin/python3','-B','-m','recovery.normal_transport','observe','--policy','maintenance/collector.json']
v=subprocess.run(argv,capture_output=True,text=True,timeout=98)
stats=subprocess.check_output(['systemctl','show',unit,'-p','Result','-p','ExecMainStatus','-p','CPUUsageNSec','-p','MemoryPeak','-p','CPUQuotaPerSecUSec','-p','MemoryMax','-p','TimeoutStartUSec'],text=True)
result=json.loads(out.read_bytes()) if out.exists() and out.stat().st_size else None
print(json.dumps({'unit':unit,'started':began,'finished':time.time(),'elapsed_seconds':time.time()-began,'returncode':v.returncode,'resources':dict(l.split('=',1) for l in stats.splitlines()),'result':result}))
'''

STATUS=r'''
import pathlib,json,sqlite3,sys,time,hashlib
r=pathlib.Path(ROOT);m=r/'maintenance';sys.path.insert(0,ROOT)
from recovery.owner_maintenance import authorization,authority
from recovery.core import Policy,Engine
from recovery.normal_evidence import assess
p=json.loads((m/'owner-policy.json').read_bytes());auth=authorization(p)
with sqlite3.connect('file:/opt/ddk-watchtower/data/watchtower.db?mode=ro',uri=True,timeout=2) as db:
 db.row_factory=sqlite3.Row;db.execute('PRAGMA query_only=ON');authority(db,auth)
 checks=[dict(row) for row in db.execute("SELECT check_key,status,source,updated_at FROM blue_readiness_checks WHERE system_name='sentry-ser5' AND cycle_id=? ORDER BY check_key",(auth['cycle_id'],))]
 count=db.execute("SELECT count(*) FROM blue_confirmations WHERE system_name='sentry-ser5' AND cycle_id=?",(auth['cycle_id'],)).fetchone()[0]
 row=db.execute("SELECT id,observed_at,received_at,payload_json FROM blue_field_reports WHERE system_id='sentry-ser5' ORDER BY id DESC LIMIT 1").fetchone()
 report=dict(row) if row else None
 if report:
  payload=json.loads(report.pop('payload_json'));report['payload']=payload;report['digest']=hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
  if (m/'normal-evidence.json').exists():report['assessment']=assess(payload,json.loads((m/'normal-evidence.json').read_bytes()),time.time())
state=Engine(r/'pilot-state',Policy.load(r/'pilot.json')).status() if (r/'pilot.json').exists() else None
if state:
 for name in ['jobs','notifications']:
  for row in state[name]:row.pop('token',None)
print(json.dumps({'at':time.time(),'state':'SETUP','cycle':auth['cycle_id'],'confirmations':count,'checks':checks,'report':report,'pilot':state}))
'''

def status(label):
 v=remote('watchtower',STATUS);save(label,v);return v

def collection(number):
 before=status('sample-%02d-before'%number)
 v=remote('sentry','NUMBER='+repr(number)+'\n'+COLLECT,timeout=110);save('sample-%02d'%number,v)
 if v['returncode'] or not v.get('result') or v['result'].get('delivered') is not True:raise RuntimeError('Real collection/report failed; no retry')
 after=status('sample-%02d-after'%number);report=after['report'];result=v['result']
 assert report['id']==result['receipt']['report_id'] and report['digest']==result['digest']==result['receipt']['digest']
 assert report['payload']==result['payload'] and result['receipt']['http_status']==202
 assert dt.datetime.fromisoformat(report['observed_at'])<=dt.datetime.fromisoformat(report['received_at'])
 assert after['confirmations']==before['confirmations']==0
 for value in [before,after]:
  assert all(c['status']=='PASS' for c in value['checks'] if not c['check_key'].startswith('recording_'))
 print('Accepted',number,'report',report['id'],'seconds',round(v['elapsed_seconds'],3),'assessment',report['assessment'],flush=True)
 return v,after
