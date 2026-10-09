"""Reviewed administrative glue: new finite lease, cleanup, literal SSH grants."""
from . import context as ctx
import json,shlex,subprocess,time
from .context import *

ARM=r'''
import pathlib,os,pwd,sys,json,subprocess,time,sqlite3
r=pathlib.Path(ROOT);m=r/'maintenance';u=pwd.getpwnam(USER);sys.path.insert(0,ROOT)
from recovery.observation_window import write_new
from recovery.owner_maintenance import activate,authorization
from recovery.maintenance import claim
p=json.loads((m/'owner-policy.json').read_bytes());auth=authorization(p)
assert (r/'DISABLED').exists() and (m/'OBSERVATION_DISABLED').exists()
write_new(m/'ACCESS.json',{'role':ROLE,'commit':COMMIT,'grants':[],'new_files':[]})
if ROLE=='watchtower':
 import hashlib
 assert hashlib.sha256(pathlib.Path('/etc/ddk-watchtower/blue-field-policy.json').read_bytes()).hexdigest()==EXPECTED_POLICY_SHA256, 'policy changed before clock'
 approval=dict(pilot_id=auth['pilot_id'],owner_id=auth['owner_id'],authorization_sha256=p['owner_authorization_sha256'],live_scope_approved=True,restoration_ready=True,approved_at=APPROVED_AT,window_seconds=2700)
 write_new(m/'LIVE-APPROVAL.json',approval)
 with sqlite3.connect('file:/opt/ddk-watchtower/data/watchtower.db?mode=ro',uri=True,timeout=2) as db:
  db.execute('PRAGMA query_only=ON');w=activate(p,approval,db,database='/opt/ddk-watchtower/data/watchtower.db')
 active=json.loads((m/'OWNER-ACTIVATION.json').read_bytes())
else:
 active=ACTIVE;write_new(m/'OWNER-ACTIVATION.json',active)
 w=claim(m,{**WINDOW,'role':'sentry'})
for name in ['OWNER-ACTIVATION.json','MAINTENANCE.json']:
 os.chown(m/name,0,u.pw_gid);os.chmod(m/name,0o640)
deadline=w['deadline_epoch']-60
monodeadline=time.monotonic()+deadline-time.time()
cleanup="""import pathlib,subprocess,time,sys,json
r=pathlib.Path(ROOT)
while time.time()<DEADLINE and time.monotonic()<MONO:
 if (r/'maintenance/CLOSED.json').exists():raise SystemExit(0)
 time.sleep(min(2,max(0,DEADLINE-time.time()),max(0,MONO-time.monotonic())))
q=subprocess.run(['/usr/bin/python3','-B','-m','recovery.maintenance_cleanup','--role',ROLE,'--commit',COMMIT],cwd=r,capture_output=True,text=True,timeout=50)
(r/'maintenance/AUTOMATIC-CLEANUP.json').write_text(json.dumps({'returncode':q.returncode,'result':json.loads(q.stdout) if q.stdout.strip() else None,'at':time.time()})+chr(10))
raise SystemExit(q.returncode)
"""
code='ROOT='+repr(ROOT)+'\nROLE='+repr(ROLE)+'\nCOMMIT='+repr(COMMIT)+'\nDEADLINE='+repr(deadline)+'\nMONO='+repr(monodeadline)+'\n'+cleanup
name='bmes-rp-'+COMMIT[:12]+'-cleanup-'+ROLE
subprocess.run(['systemd-run','--unit='+name,'--property=Type=exec','--property=RuntimeMaxSec=2760','--property=MemoryMax=64M','--property=CPUQuota=5%','--property=StandardOutput=null','--property=StandardError=journal','/usr/bin/python3','-B','-c',code],check=True,capture_output=True,text=True)
state=subprocess.check_output(['systemctl','show',name,'-p','ActiveState','-p','MainPID','-p','RuntimeMaxUSec'],text=True)
assert 'ActiveState=active' in state
print(json.dumps({'window':w,'active':active,'cleanup_unit':name+'.service','cleanup_deadline':deadline,'cleanup_independent':True}))
'''

GENERATE=r'''
import pathlib,os,pwd,json,subprocess,hashlib,secrets,tempfile
r=pathlib.Path(ROOT);m=r/'maintenance';u=pwd.getpwnam(USER)
assert (m/'MAINTENANCE.json').exists() and not (m/'CLOSED.json').exists()
a=json.loads((m/'ACCESS.json').read_bytes())
def persist():
 from recovery.observation_window import replace_json
 replace_json(m/'ACCESS.json',a)
def put(path,data,uid,gid,mode):
 assert not path.exists() and not path.is_symlink()
 a['new_files'].append({'path':str(path),'sha256':hashlib.sha256(data).hexdigest(),'absent_before':True});persist()
 fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,mode)
 with os.fdopen(fd,'wb') as f:f.write(data);f.flush();os.fsync(f.fileno())
 os.chown(path,uid,gid)
import sys;sys.path.insert(0,ROOT)
d=m/'ssh';d.mkdir(mode=0o750);os.chown(d,0,u.pw_gid)
public={}
names=['report_ed25519'] if ROLE=='sentry' else ['id_ed25519_diagnostic','id_ed25519_repair']
for name in names:
 with tempfile.TemporaryDirectory(prefix='bmes-key-',dir='/run') as tmp:
  key=pathlib.Path(tmp)/'key'
  subprocess.run(['ssh-keygen','-q','-t','ed25519','-N','','-C','bmes-pilot-'+ROLE+'-'+name,'-f',str(key)],check=True,capture_output=True)
  put(d/name,key.read_bytes(),u.pw_uid,u.pw_gid,0o600)
  public[name]=key.with_suffix('.pub').read_text().strip()
host='100.96.25.43' if ROLE=='sentry' else '100.122.49.102'
put(d/'known_hosts',(host+' '+HOST_KEY+'\n').encode(),0,u.pw_gid,0o640)
if ROLE=='sentry':
 c=m/'credentials';c.mkdir(mode=0o750);os.chown(c,0,u.pw_gid)
 put(c/'report.secret',secrets.token_hex(32).encode(),0,u.pw_gid,0o640)
print(json.dumps({'public':public,'key_files_created':len(names),'host_key_pinned':True}))
'''

GRANT=r'''
import pathlib,os,json,hashlib,subprocess,shlex,datetime,sys
r=pathlib.Path(ROOT);m=r/'maintenance';sys.path.insert(0,ROOT)
from recovery.observation_window import replace_json
a=json.loads((m/'ACCESS.json').read_bytes());w=json.loads((m/'MAINTENANCE.json').read_bytes())
assert not (m/'CLOSED.json').exists()
path=pathlib.Path('/home/astro/.ssh/authorized_keys' if ROLE=='watchtower' else '/home/ddropkick/.ssh/authorized_keys')
old=path.read_bytes();assert not old or old.endswith(b'\n')
expiry=datetime.datetime.fromtimestamp(w['deadline_epoch'],datetime.timezone.utc).strftime('%Y%m%d%H%M%SZ')
source='100.122.49.102' if ROLE=='watchtower' else '100.96.25.43'
wrapper=('/usr/local/libexec/bmes-rp-'+COMMIT[:12]+'/'+('report-wrapper' if ROLE=='watchtower' else 'diagnostic-wrapper')) if ROLE!='worker' else str(m/'action-wrapper')
line=('restrict,from="'+source+'",expiry-time="'+expiry+'",command="'+wrapper+'" '+PUBLIC).encode()
assert line not in old.splitlines()
a['grants'].append({'path':str(path),'line_sha256':hashlib.sha256(line).hexdigest()});replace_json(m/'ACCESS.json',a)
# Exact scoped sudo command only; no rule is needed for the action worker.
if ROLE!='worker':
 login='astro' if ROLE=='watchtower' else 'ddropkick'
 argv=shlex.split(pathlib.Path(wrapper).read_text().split('exec ',1)[1].strip())
 assert argv[:4]==['sudo','-n','-u',USER]
 # Sudoers grammar escapes commas; arguments here contain no wildcard or comma.
 command=' '.join(argv[4:]);assert not any(c in command for c in '*?[],\\\n')
 command=command.replace(':','\\:').replace('=','\\=')
 data=(login+' ALL=('+USER+') NOPASSWD: '+command+'\n').encode()
 sudo=pathlib.Path('/etc/sudoers.d/bmes-repair-'+COMMIT[:12]);assert not sudo.exists()
 a['new_files'].append({'path':str(sudo),'sha256':hashlib.sha256(data).hexdigest(),'absent_before':True});replace_json(m/'ACCESS.json',a)
 fd=os.open(sudo,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o440)
 with os.fdopen(fd,'wb') as f:f.write(data);f.flush();os.fsync(f.fileno())
 subprocess.run(['/usr/sbin/visudo','-cf',str(sudo)],check=True,capture_output=True)
pending=path.with_name('authorized_keys.bmes-pilot-new')
fd=os.open(pending,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,path.stat().st_mode&0o777)
with os.fdopen(fd,'wb') as f:f.write(old+line+b'\n');f.flush();os.fsync(f.fileno())
os.chown(pending,path.stat().st_uid,path.stat().st_gid)
assert path.read_bytes()==old
os.replace(pending,path)
print(json.dumps({'new_grant_hash':hashlib.sha256(line).hexdigest(),'prior_grants_preserved':True,'wrapper':wrapper,'expires_at':w['deadline_epoch']}))
'''

RECEIVE_SECRET=r'''
import pathlib,sys,os,json,hashlib,pwd
r=pathlib.Path(ROOT);m=r/'maintenance';sys.path.insert(0,ROOT)
from recovery.observation_window import replace_json
p=pathlib.Path('/etc/ddk-watchtower/field-reporter-secrets/sentry-ser5')
raw=sys.stdin.buffer.read(129);assert len(raw)==64 and all(c in b'0123456789abcdef' for c in raw)
assert not p.exists() and not (m/'CLOSED.json').exists()
a=json.loads((m/'ACCESS.json').read_bytes());a['new_files'].append({'path':str(p),'sha256':hashlib.sha256(raw).hexdigest(),'absent_before':True});replace_json(m/'ACCESS.json',a)
fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o640)
with os.fdopen(fd,'wb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
os.chown(p,0,pwd.getpwnam('ddk-watchtower').pw_gid)
print('{"secret_provisioned":true}')
'''

def transfer_secret():
 code='ROOT='+repr(ctx.ROOTS['watchtower'])+'\n'+RECEIVE_SECRET
 source=subprocess.Popen(['ssh','-T','-o','BatchMode=yes',ctx.HOSTS['sentry'],'sudo -n cat '+ctx.ROOTS['sentry']+'/maintenance/credentials/report.secret'],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
 target=subprocess.Popen(['ssh','-T','-o','BatchMode=yes',ctx.HOSTS['watchtower'],'sudo -n /usr/bin/python3 -B -c '+shlex.quote(code)],stdin=source.stdout,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
 source.stdout.close();out,err=target.communicate(timeout=20);source.wait(timeout=5)
 if source.returncode or target.returncode or json.loads(out)!={'secret_provisioned':True}:raise RuntimeError('Scoped HMAC transfer failed; stop and clean up')
 save('secret-transfer',{'provisioned':True,'host_to_host_pipe':True,'not_persisted_locally':True})

def arm_and_provision(approved_at,prepared):
 first=remote('watchtower','APPROVED_AT='+repr(approved_at)+'\nEXPECTED_POLICY_SHA256='+repr(prepared['central_sha256'])+'\n'+ARM);save('watchtower-armed',first)
 for role in ['sentry','worker']:
  result=remote(role,'ACTIVE='+repr(first['active'])+'\nWINDOW='+repr(first['window'])+'\n'+ARM);save(role+'-armed',result)
 keys={}
 for role,other in [('sentry','watchtower'),('watchtower','sentry')]:
  public=remote(other,"import pathlib,json;print(json.dumps({'public':pathlib.Path('/etc/ssh/ssh_host_ed25519_key.pub').read_text().strip()}))")['public']
  result=remote(role,'HOST_KEY='+repr(public)+'\n'+GENERATE);keys[role]=result.pop('public');save(role+'-credentials',result)
 for role,pub in [('watchtower',keys['sentry']['report_ed25519']),('sentry',keys['watchtower']['id_ed25519_diagnostic']),('worker',keys['watchtower']['id_ed25519_repair'])]:
  save(role+'-new-grant',remote(role,'PUBLIC='+repr(pub)+'\n'+GRANT))
 transfer_secret()
 return first['window']
