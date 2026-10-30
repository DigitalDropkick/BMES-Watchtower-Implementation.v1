"""Explicit finite SSH supervisor for isolated Argus observations, never a timer.

Prepare once, consume each of at most two collection numbers once, then close.
The caller ingests each returned measurement immediately into its separate store.
No normal Watchtower write, credential provisioning, camera change or model call.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import time
import uuid

from .argus_recording import canonical, digest

SOURCE_NAMES = ('recording_evidence', 'active_video', 'argus_recording')
SCOPE = 'isolated_argus_readonly_observation'
MAX_COLLECTIONS = 2
SSH_TARGETS = {'argus': 'argus', 'watchtower': 'astro@100.96.25.43'}


def require(value, reason):
    if not value:
        raise ValueError(reason)


def write_new(path, value):
    path = Path(path)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'w') as stream:
        stream.write(canonical(value) + '\n'); stream.flush(); os.fsync(stream.fileno())
    directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def protected_directory(path):
    path = Path(path)
    info = path.lstat()
    require(path.is_absolute() and stat.S_ISDIR(info.st_mode) and not path.is_symlink()
            and info.st_uid == os.getuid() and info.st_mode & 0o077 == 0, 'unprotected_local_directory')
    return path


def sources():
    root = Path(__file__).parent
    return {name: (root / (name + '.py')).read_text() for name in SOURCE_NAMES}


def bootstrap(code):
    return ('import sys,types,json\npkg=types.ModuleType("recovery");pkg.__path__=[];sys.modules["recovery"]=pkg\n'
            + 'SOURCES=' + repr(code) + '\nfor name,source in SOURCES.items():\n'
            ' m=types.ModuleType("recovery."+name);m.__package__="recovery";sys.modules[m.__name__]=m;'
            'exec(compile(source,m.__name__,"exec"),m.__dict__)\n')


def ssh(role, program, timeout=25):
    require(role in ('argus', 'watchtower'), 'unscoped_ssh_host')
    argv = ['ssh', '-T', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes',
            '-o', 'ConnectTimeout=5', SSH_TARGETS[role], 'sudo', '-n', 'timeout', str(timeout) + 's', 'python3', '-']
    result = subprocess.run(argv, input=program, text=True, capture_output=True, timeout=timeout + 10)
    require(result.returncode == 0 and 0 < len(result.stdout) <= 1048576, 'ssh_operation_failed_or_unknown')
    # Never expose stderr or unparsed output; remote errors can contain local paths.
    value = json.loads(result.stdout)
    require(isinstance(value, dict), 'invalid_ssh_result')
    return value


def operational_state(remote=ssh):
    return remote('watchtower', r'''
import sqlite3,json,datetime,socket
assert socket.gethostname()=='vps-vii-watchtower'
db=sqlite3.connect('file:/opt/ddk-watchtower/data/watchtower.db?mode=ro',uri=True,timeout=3)
db.execute('PRAGMA query_only=ON')
rows=db.execute("SELECT state,changed_at FROM operational_state WHERE scope='blue_moon:argus-ser5'").fetchall()
assert len(rows)==1 and rows[0][0]=='DEPLOYED'
print(json.dumps({'scope':'blue_moon:argus-ser5','system':'argus-ser5','state':rows[0][0],'changed_at':rows[0][1]},sort_keys=True))
''')


def probe(code, remote=ssh):
    return remote('argus', bootstrap(code) + r'''
from recovery import argus_recording as a
import time
assert a.socket.gethostname()=='bmesecurity-SER' and a.os.geteuid()==0
inventory=a.inventory_snapshot();cameras=inventory.pop('_cameras');estimates=[]
for camera in cameras:
 clips=list(a.read_index(a.ROOT,camera).values())
 if clips:
  newest=max(clips,key=lambda c:c['created'])
  # Scheduling estimate only. Actual rollover must be measured by inode/bytes.
  duration=1800 if camera['id']==16 and newest['indexed_bytes']>0 else 900
  estimate=newest['created']+duration
  if time.time()<estimate<time.time()+1800:estimates.append(estimate)
print(a.canonical({'inventory':inventory,'instance':a.instance(),'observed_at':time.time(),
                  'rollover_estimates':estimates,'host_sha256':a.digest({'system':a.SYSTEM,'host':a.socket.gethostname(),'runtime_uid':1000})}))
''')


def prepare(directory, *, remote=ssh, clock=time.time):
    """No host write: pin source/state before starting an immutable local lease."""
    directory = Path(directory)
    require(not directory.exists() and directory.is_absolute(), 'new_absolute_directory_required')
    code = sources()
    state = operational_state(remote)
    observed = probe(code, remote)
    began = clock(); identifier = uuid.uuid4().hex
    root = '/run/bmes-argus-observation-' + identifier
    collector_policy = {'system': 'argus-ser5', 'mode': 'observe', 'approval': True, 'policy_status': 'APPROVED',
                        'view_ids': [11, 12, 13, 14, 15, 16], 'device_view_groups': [[11], [12, 13], [14], [15], [16]],
                        'interval_seconds': 35, 'internal_seconds': 75, 'external_seconds': 90, 'media_age_seconds': 1200,
                        # Leave shutdown headroom inside the immutable lease.
                        'expires_at': began + 1770, 'disable_file': root + '/OBSERVATION_DISABLED',
                        'inventory_sha256': observed['inventory']['inventory_sha256'],
                        'storage_sha256': observed['inventory']['storage_sha256'],
                        'operational_binding_sha256': digest(state), 'instance': observed['instance']}
    value = {'schema_version': 1, 'scope': SCOPE, 'identifier': identifier, 'issued_at': began,
             'expires_at': began + 1800, 'remote_root': root, 'operational_state': state,
             'collector_policy': collector_policy, 'collector_policy_sha256': digest(collector_policy),
             'source_sha256': {name: hashlib.sha256(text.encode()).hexdigest() for name, text in code.items()},
             'resource_wrapper_sha256': hashlib.sha256((Path(__file__).parent / 'deploy/activation/resource_capture.py').read_bytes()).hexdigest(),
             'preflight': observed, 'maximum_collections': MAX_COLLECTIONS,
             'coverage_limit': 'fixed six views11-16/five devices; no automatic next-boot inventory discovery'}
    directory.mkdir(mode=0o700)
    write_new(directory / 'LEASE.json', value)
    return value


def load_lease(directory, *, clock=time.time, reserve=0, allow_closed=False):
    directory = protected_directory(directory)
    path = directory / 'LEASE.json'; info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and not path.is_symlink() and info.st_uid == os.getuid()
            and info.st_mode & 0o077 == 0, 'unprotected_local_lease')
    value = json.loads(path.read_bytes())
    require(value.get('schema_version') == 1 and value.get('scope') == SCOPE
            and re.fullmatch('[0-9a-f]{32}', str(value.get('identifier')))
            and value.get('maximum_collections') == MAX_COLLECTIONS
            and value.get('remote_root') == '/run/bmes-argus-observation-' + value['identifier']
            and value['expires_at'] - value['issued_at'] == 1800
            and value.get('collector_policy_sha256') == digest(value['collector_policy']), 'invalid_finite_lease')
    if not allow_closed:
        require(not (directory / 'OBSERVATION_DISABLED').exists()
                and value['issued_at'] <= clock() < value['expires_at'] - reserve, 'lease_closed_or_expired')
    return value


def rollover_start(lease, now):
    """Wait for one estimated boundary only; the collection proves what occurred."""
    estimates = sorted(t for t in lease['preflight']['rollover_estimates'] if t > now + 15)
    if not estimates:
        return now
    target = estimates[len(estimates) // 2] - 15
    # Leave the 180s pause, resumption collection and independent cleanup inside
    # the original lease. Never extend it to obtain a rollover.
    return target if target + 130 + 185 + 130 + 35 < lease['expires_at'] else now


REMOTE_COLLECTION = r'''
from recovery import argus_recording as a
import pathlib,os,time,subprocess,types,hashlib
assert a.socket.gethostname()=='bmesecurity-SER' and os.geteuid()==0
root=pathlib.Path(LEASE['remote_root']);root.mkdir(mode=0o700,exist_ok=True)
assert not root.is_symlink() and root.stat().st_uid==0 and root.stat().st_mode&0o077==0
def write_new(path,value):
 fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 with os.fdopen(fd,'w') as f:json.dump(value,f,sort_keys=True);f.write('\n');f.flush();os.fsync(f.fileno())
 fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY);os.fsync(fd);os.close(fd)
manifest=root/'LEASE.json'
if not manifest.exists():write_new(manifest,LEASE)
assert not manifest.is_symlink() and json.loads(manifest.read_bytes())==LEASE
assert not (root/'OBSERVATION_DISABLED').exists() and LEASE['issued_at']<=time.time()<LEASE['expires_at']-100
directory=root/('sample-'+str(NUMBER));directory.mkdir(mode=0o700)
unit='bmes-rp-'+LEASE['identifier'][:12]+'-sample-'+str(NUMBER)
assert subprocess.check_output(['systemctl','show',unit,'-p','LoadState','--value'],text=True).strip()=='not-found'
def preservation():
 return {'instance':a.instance(),'objects_sha256':hashlib.sha256((a.ROOT/'Media/XML/objects.json').read_bytes()).hexdigest(),'config_sha256':hashlib.sha256((a.ROOT/'Media/XML/config.json').read_bytes()).hexdigest()}
def pressure():
 mem=next(int(l.split()[1]) for l in pathlib.Path('/proc/meminfo').read_text().splitlines() if l.startswith('MemAvailable:'))
 current=a.instance();proc=pathlib.Path('/proc/'+str(current['recorder_pid'])+'/stat').read_text().rsplit(')',1)[1].split()
 return {'at':time.time(),'pid':current['recorder_pid'],'start_ticks':current['recorder_start_ticks'],'recorder_cpu_ticks':int(proc[11])+int(proc[12]),'mem_available_kib':mem,'load1':os.getloadavg()[0],'cpu_count':os.cpu_count()}
before=preservation();assert before['instance']==LEASE['collector_policy']['instance']
inventory=a.inventory_snapshot();assert all(inventory[k]==LEASE['collector_policy'][k] for k in ['inventory_sha256','storage_sha256'])
first=pressure();assert first['mem_available_kib']>=1048576 and first['load1']<max(1,first['cpu_count']*.75)
write_new(directory/'BEFORE.json',before)
child=BOOTSTRAP+'\nfrom recovery import argus_recording as a\nPOLICY='+repr(LEASE['collector_policy'])+'''

REMOTE_CHILD = r'''
try:
 print(a.canonical(a.collect(POLICY)),flush=True)
except Exception:
 print('{"error":"argus_recording_measurement_unavailable","confidence":"unknown"}',flush=True)
 raise SystemExit(1)
'''

REMOTE_ACCOUNTING = r'''
rc=types.ModuleType('resource_capture');exec(compile(RESOURCE_SOURCE,'resource_capture','exec'),rc.__dict__)
expected={'LoadState':'loaded','Type':'oneshot','RemainAfterExit':'yes','User':'root','CPUQuotaPerSecUSec':'400ms','MemoryMax':'536870912','TimeoutStartUSec':'1min 30s','TimeoutStopUSec':'2s','NoNewPrivileges':'yes','ProtectSystem':'strict','ProtectHome':'read-only','KillMode':'control-group'}
rc.caps_verified=lambda properties:all(properties.get(k)==v for k,v in expected.items())
release=directory/'resources-saved.json';done=directory/'command-complete.json';output=directory/'measurement.json'
wrapper='import types;from pathlib import Path;rc=types.ModuleType("resource_capture");exec('+repr(RESOURCE_SOURCE)+',rc.__dict__);raise SystemExit(rc.held_command('+repr(['/usr/bin/python3','-B','-c',child])+',Path('+repr(str(release))+')))'
argv=['systemd-run','--unit='+unit,'--property=Type=oneshot','--property=RemainAfterExit=yes','--property=User=root','--property=WorkingDirectory=/','--property=TimeoutStartSec=90','--property=TimeoutStopSec=2','--property=KillMode=control-group','--property=CPUQuota=40%','--property=MemoryMax=512M','--property=CPUAccounting=yes','--property=MemoryAccounting=yes','--property=Nice=10','--property=NoNewPrivileges=yes','--property=ProtectSystem=strict','--property=ProtectHome=read-only','--property=PrivateTmp=yes','--property=UMask=0077','--property=StandardOutput=append:'+str(output),'--property=StandardError=append:'+str(done),'/usr/bin/python3','-B','-c',wrapper]
write_new(directory/'COMMAND.json',{'source_sha256':LEASE['source_sha256'],'wrapper_sha256':hashlib.sha256(wrapper.encode()).hexdigest(),'unit':unit})
pressures=[first];last=[time.monotonic()]
def completed():
 if time.monotonic()-last[0]>=5:
  current=pressure();pressures.append(current);last[0]=time.monotonic()
  if (current['pid'],current['start_ticks'])!=(first['pid'],first['start_ticks']) or current['mem_available_kib']<524288 or current['load1']>=max(1,current['cpu_count']*.9):raise ValueError('host_health_drift')
 return json.loads(done.read_bytes()) if done.exists() and done.stat().st_size else None
def persist(value):
 write_new(directory/'resources.json',value);write_new(release,{'resources_saved':True})
result={'scope':'isolated_argus_readonly_observation','identifier':LEASE['identifier'],'number':NUMBER,'unit':unit,'audit_directory':str(directory)}
try:
 result['accounting']=rc.capture(unit,argv,persist,completed)
 try:result['measurement']=json.loads(output.read_bytes())
 except (OSError,ValueError):result['measurement']={'confidence':'unknown','error':'measurement_output_unavailable'}
except Exception as error:result['orchestration_error_type']=type(error).__name__
finally:
 subprocess.run(['systemctl','stop',unit],capture_output=True,timeout=8)
 result['after']=preservation();result['preservation_matched']=before==result['after'];result['pressure']=pressures+[pressure()]
 result['final_unit']=dict(line.split('=',1) for line in subprocess.check_output(['systemctl','show',unit,'-p','LoadState','-p','ActiveState','-p','MainPID'],text=True).splitlines())
 result['credentials_created']=False;result['normal_intake_used']=False;result['notifications_sent']=False
 write_new(directory/'RESULT.json',result)
print(json.dumps(result,sort_keys=True))
'''


def collection_program(lease, number, code, resource_source):
    beginning = bootstrap(code)
    return (beginning + '\nBOOTSTRAP=' + repr(beginning) + '\nLEASE=' + repr(lease)
            + '\nNUMBER=' + repr(number) + '\nRESOURCE_SOURCE=' + repr(resource_source)
            + REMOTE_COLLECTION + repr(REMOTE_CHILD) + '\n' + REMOTE_ACCOUNTING)


def collect_once(directory, number, *, remote=ssh, clock=time.time, on_receipt=None):
    directory = protected_directory(directory)
    # Validate identity before the cleanup handler. A corrupted lease must not
    # supply a guessed remote path; a valid expired lease still needs disabling.
    lease = load_lease(directory, clock=clock, allow_closed=True)
    try:
        lease = load_lease(directory, clock=clock, reserve=170)
        require(type(number) is int and 1 <= number <= MAX_COLLECTIONS, 'finite_collection_limit')
        require(operational_state(remote) == lease['operational_state'], 'operational_state_drift')
        code = sources()
        require({name: hashlib.sha256(text.encode()).hexdigest() for name, text in code.items()}
                == lease['source_sha256'], 'collector_source_drift')
        resource_source = (Path(__file__).parent / 'deploy/activation/resource_capture.py').read_text()
        require(hashlib.sha256(resource_source.encode()).hexdigest() == lease['resource_wrapper_sha256'], 'resource_wrapper_drift')
        # A failed/unknown remote launch consumes its number before any SSH execution.
        write_new(directory / f'collection-{number}-CLAIM.json', {'at': clock(), 'outcome': 'unknown'})
        result = remote('argus', collection_program(lease, number, code, resource_source), timeout=120)
        receipt_at = clock()
        write_new(directory / f'collection-{number}-RESULT.json', {'received_at': receipt_at, 'result': result})
        require(result.get('preservation_matched') is True and result.get('final_unit', {}).get('MainPID') == '0'
                and result.get('accounting', {}).get('accounting_complete') is True
                and result.get('accounting', {}).get('caps_verified') is True
                and result['accounting'].get('returncode') == 0
                and result['accounting'].get('command_completed', {}).get('returncode') == 0
                and result['accounting'].get('errors') == [], 'collection_safety_or_accounting_incomplete')
        require(operational_state(remote) == lease['operational_state'], 'operational_state_drift_during_collection')
        if on_receipt is not None:
            on_receipt(result, receipt_at)
        return result
    except BaseException:
        close(directory, remote=remote, clock=clock)
        raise


def close(directory, *, remote=ssh, clock=time.time):
    """Cleanup is independent of Watchtower, model/provider and source readiness."""
    directory = protected_directory(directory)
    lease = load_lease(directory, clock=clock, allow_closed=True)
    local = directory / 'OBSERVATION_DISABLED'
    if not local.exists():
        write_new(local, {'disabled_at': clock()})
    program = 'LEASE=' + repr(lease) + r'''
import pathlib,json,subprocess,os
root=pathlib.Path(LEASE['remote_root']);result={'disabled':True,'units':[],'remote_root_present':root.exists()}
if root.exists():
 assert not root.is_symlink() and root.stat().st_uid==0 and root.stat().st_mode&0o077==0
 assert json.loads((root/'LEASE.json').read_bytes())==LEASE
 (root/'OBSERVATION_DISABLED').touch(mode=0o600)
 for number in (1,2):
  if not (root/('sample-'+str(number))).exists():continue
  unit='bmes-rp-'+LEASE['identifier'][:12]+'-sample-'+str(number)
  stopped=subprocess.run(['systemctl','stop',unit],capture_output=True,timeout=8)
  state=dict(line.split('=',1) for line in subprocess.check_output(['systemctl','show',unit,'-p','ActiveState','-p','MainPID'],text=True).splitlines())
  result['units'].append({'unit':unit,'stop_returncode':stopped.returncode,'state':state})
 result['disabled']=(root/'OBSERVATION_DISABLED').exists() and all(row['state']['MainPID']=='0' and row['state']['ActiveState'] not in ('active','activating') for row in result['units'])
print(json.dumps(result,sort_keys=True))
'''
    try:
        value = remote('argus', program, timeout=25)
    except Exception:
        value = {'disabled': None, 'reason': 'remote_cleanup_unconfirmed', 'finite_unit_timeout_seconds': 90}
    record = directory / ('CLOSE-' + uuid.uuid4().hex + '.json')
    write_new(record, {'at': clock(), 'local_disabled': True, 'remote': value})
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=('prepare', 'collect', 'close'))
    parser.add_argument('--directory', required=True, type=Path)
    parser.add_argument('--number', type=int)
    parser.add_argument('--execute-approved-finite-observation', action='store_true')
    args = parser.parse_args()
    if args.operation != 'close':
        require(args.execute_approved_finite_observation, 'explicit_finite_scope_required')
    if args.operation == 'prepare':
        result = prepare(args.directory)
    elif args.operation == 'collect':
        result = collect_once(args.directory, args.number)
    else:
        result = close(args.directory)
    print(canonical(result))


if __name__ == '__main__':
    try:
        main()
    except Exception:
        print('{"error":"finite_observation_blocked_or_unknown"}')
        raise SystemExit(1)
