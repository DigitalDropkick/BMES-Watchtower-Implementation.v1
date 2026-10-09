"""Reviewed host-local installation glue for one owner-approved observation trial.

Invoke as root via existing administrative SSH. Input is trusted operator JSON;
never expose this installer through the reporting key. No network policy edits,
camera operations, notifications, model invocations or previous-window resets.
"""
import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import pwd
import re
import secrets
import shutil
import socket
import sqlite3
import subprocess
import sys
import time

from recovery import observation_window as w

SOURCES = ('recovery/observation_window.py','recovery/normal_transport.py',
           'recovery/normal_evidence.py','recovery/staged/sentry_normal_guard.py')


def source_names(role):
    # Only Sentry decodes footage. Include the reviewed sampler in its backup,
    # account import check, hash-guarded replacement and installed hash ledger.
    if role not in ('sentry', 'watchtower'):raise ValueError('source host role')
    return SOURCES + (('recovery/active_video.py',) if role == 'sentry' else ())


POLICY = Path('/etc/ddk-watchtower/blue-field-policy.json')
RECEIVER = Path('/opt/ddk-watchtower/app/field_report_receiver.py')
WRAPPERS = Path('/usr/local/libexec/bmes-observation')


def run(argv, **kwargs):
    return subprocess.run(argv,capture_output=True,text=True,check=True,timeout=20,**kwargs).stdout.strip()


def put(path, value, mode=0o644):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,mode)
    with os.fdopen(fd,'w') as f:f.write(value);f.flush();os.fsync(f.fileno())


def identity(window_id):
    if os.geteuid()!=0:raise ValueError('root installer required')
    if not re.fullmatch(r'sentry-observation-[0-9]{8}-[0-9]{4}',window_id):raise ValueError('window ID')
    role={'bmess2':'sentry','vps-vii-watchtower':'watchtower'}.get(socket.gethostname())
    if not role:raise ValueError('unexpected host')
    root=w.ROOTS[role];directory=root/'observation-windows'/window_id
    return role,root,directory,pwd.getpwnam('bmess-ii' if role=='sentry' else 'ddk-watchtower')


def assert_setup(binding):
    with sqlite3.connect('file:'+w.DATABASE+'?mode=ro',uri=True,timeout=2) as db:
        if not w.setup_matches(db,binding):raise ValueError('actual SETUP binding changed')


def wrapper_texts(root,directory):
    """SSH account must reach the outer wrapper before sudo changes identity."""
    relay=directory/'report-relay'
    return ('#!/bin/sh\n[ "$SSH_ORIGINAL_COMMAND" = "bmes-sentry-recording-report-v1" ] || exit 126\nexec /usr/bin/sudo -n -u ddk-watchtower '+str(relay)+'\n',
            '#!/bin/sh\ncd '+str(root)+' || exit 126\nexec /usr/bin/env -i PATH=/usr/bin:/bin HOME=/opt/ddk-watchtower PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 -B -m recovery.normal_transport relay --policy '+str(directory/'policy.json')+'\n')


def stage_wrappers(root,directory):
    outer,inner=wrapper_texts(root,directory)
    wrapper=WRAPPERS/directory.name/'report-ssh';relay=directory/'report-relay'
    # No grants or permissions on /opt/ddk-watchtower are changed.
    put(wrapper,outer,0o755)
    if relay.exists():
        if relay.read_text()!=inner:raise ValueError('different existing relay')
    else:put(relay,inner,0o755)
    result=subprocess.run(['sudo','-n','-u','astro','/usr/bin/env','SSH_ORIGINAL_COMMAND=invalid-observation-command',str(wrapper)],
                          capture_output=True,text=True,timeout=5)
    if result.returncode!=126:raise ValueError('SSH account cannot execute forced-command gate')
    run(['sudo','-n','-u','ddk-watchtower','/usr/bin/test','-x',str(relay)])
    return {'public_wrapper':str(wrapper),'private_relay':str(relay),
            'astro_invalid_command_exit':result.returncode,'ddk_private_relay_executable':True,
            'hashes':{str(wrapper):w.digest(wrapper),str(relay):w.digest(relay)}}


def receiver_candidate(original):
    old='normal.reject_regression(conn, payload)'
    new='normal.reject_regression(conn, payload, normal_policy)'
    if original.count(old)==1 and original.count(new)==0:
        return original.replace(old,new,1)
    if original.count(old)==0 and original.count(new)==1:
        return original
    raise ValueError('receiver transaction call mismatch')


def stage(window_id,payload):
    role,root,directory,user=identity(window_id)
    if directory.exists():raise ValueError('existing staging/claim must not be overwritten')
    if not all((root/n).exists() for n in ('DISABLED','OBSERVATION_DISABLED','OBSERVATION_CLOSED')):
        raise ValueError('previous state not closed/disabled')
    if role=='watchtower':assert_setup(payload['binding'])
    names=source_names(role)
    if set(payload['sources'])!=set(names):raise ValueError('unexpected source scope')
    required={str(root/n) for n in names}
    if role=='watchtower':required.add(str(RECEIVER))
    if set(payload['expected'])!=required:raise ValueError('incomplete reviewed source hashes')
    for name,h in payload['expected'].items():
        if w.digest(Path(name))!=h:raise ValueError('installed source drift: '+name)
    directory.mkdir(parents=True,mode=0o755)
    backup=Path('/var/backups')/window_id;backup.mkdir(mode=0o700)
    (directory/'DISABLED').touch()
    (directory/'runtime').mkdir(mode=0o750);os.chown(directory/'runtime',user.pw_uid,user.pw_gid)
    # Frozen previous-window hash ledger contains no credential material.
    prior={str(p.relative_to(root)):w.digest(p) for p in root.iterdir()
           if p.is_file() and p.name in ('WINDOW.json','OBSERVATION_CLOSED','SHUTDOWN.json','CREDENTIAL-REVOKE.json','INSTALLATION.json','collector.json','normal-evidence.json')}
    paths=[root/n for n in names if (root/n).exists()]
    if role=='watchtower':
        paths += [RECEIVER,POLICY,Path('/opt/ddk-watchtower/app/blue_field_guard.py'),
                  Path('/opt/bmes-controls-bridge/current/vendor/blue_field_evidence.py')]
        paths += [Path('/etc/systemd/system')/(unit+'.d/30-sentry-observation.conf') for unit in
                  ('ddk-watchtower.service','ddk-watchtower-field-receiver.service','bmes-controls-bridge.service')]
        src=sqlite3.connect('file:'+w.DATABASE+'?mode=ro',uri=True)
        with sqlite3.connect(backup/'watchtower.db') as dst:src.backup(dst)
        src.close();(backup/'watchtower.db').chmod(0o600)
    for path in paths:
        dest=backup/str(path).lstrip('/');dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(path,dest)
    baseline={str(p):w.digest(p) for p in paths}
    w.write_new(backup/'prechange-hashes.json',baseline,0o600)
    staged=directory/'staged';staged.mkdir()
    # Off-path import tree, only Python source. No runtime state or credentials.
    for name in ('recovery','bridge'):
        for p in (root/name).rglob('*.py'):
            dest=staged/p.relative_to(root);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,dest)
    for name,source in payload['sources'].items():
        p=staged/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(source);p.chmod(0o644)
    if role=='watchtower':
        candidate=receiver_candidate(RECEIVER.read_text())
        put(staged/'field_report_receiver.py',candidate)
        compile(candidate,'field_report_receiver.py','exec')
    code='from recovery import observation_window,normal_transport,normal_evidence;from recovery.staged import sentry_normal_guard;from bridge.vendor import blue_field_evidence;'
    if role=='sentry':
        code+='from recovery import normal_collector,active_video;from pathlib import Path;assert normal_collector.sample is active_video.sample;assert Path(active_video.__file__).resolve()==Path("recovery/active_video.py").resolve();'
    code+='print("imports_ok")'
    imported=run(['sudo','-n','-u',user.pw_name,'/usr/bin/env','PYTHONPATH='+str(staged),'/usr/bin/python3','-B','-c',code],cwd=str(staged))
    if imported!='imports_ok':raise ValueError('runtime imports failed')
    old=json.loads((root/('collector.json' if role=='sentry' else 'normal-evidence.json')).read_bytes())
    if old['mode']!='disabled':raise ValueError('existing policy enabled')
    policy={**old,'mode':'disabled','policy_status':'APPROVED','deployment_id':window_id,
            'cycle_id':payload['binding']['cycle_id'],'disable_file':str(directory/'DISABLED'),
            'observation_window':str(directory/'WINDOW.json')}
    if role=='sentry':
        from recovery.normal_collector import static_inventory
        from recovery.recording_evidence import inventory,canonical,disk
        cameras,port=inventory(Path('/home/bmess-ii/agentdvr'))
        static=hashlib.sha256(canonical(static_inventory(cameras)).encode()).hexdigest()
        disks={c['media']:disk(c['media'])['identity'] for c in cameras}
        if (port!=8090 or static!=old['static_inventory_digest']
                or hashlib.sha256(canonical(disks).encode()).hexdigest()!=old['disk_identity_digest']):
            raise ValueError('inventory/storage baseline changed')
        policy['report_secret_file']=str(directory/'report.secret')
        policy['disks']=disks
        (directory/'ssh').mkdir(mode=0o755)
    w.write_new(directory/'policy.json',policy)
    w.write_new(directory/'CLEANUP.json',{'files':{},'lines':{},'policies':[str(directory/'policy.json')]+([str(POLICY)] if role=='watchtower' else [])},0o600)
    result={'window_id':window_id,'role':role,'backup':str(backup),'prechange_hashes':baseline,
            'prior_window_hashes':prior,'commit':payload['commit'],'imports_account':user.pw_name,
            'imports_result':imported,'binding':payload['binding'],
            'candidate_hashes':{n:w.digest(staged/n) for n in names}}
    if role=='watchtower':result['candidate_receiver_hash']=w.digest(staged/'field_report_receiver.py')
    if role=='watchtower':result['wrapper_account_preflight']=stage_wrappers(root,directory)
    w.write_new(directory/'STAGED.json',result)
    return result


def install(window_id):
    role,root,directory,user=identity(window_id)
    meta=json.loads((directory/'STAGED.json').read_bytes())
    if (directory/'WINDOW.json').exists():raise ValueError('do not replace source after window claim')
    if set(meta['candidate_hashes'])!=set(source_names(role)):raise ValueError('staged source scope changed')
    if role=='watchtower':assert_setup(meta['binding'])
    for name,h in meta['prechange_hashes'].items():
        if w.digest(name)!=h:raise ValueError('drift since backup: '+name)
    for name,h in meta['candidate_hashes'].items():
        if w.digest(directory/'staged'/name)!=h:raise ValueError('staged source changed')
    if role=='watchtower' and w.digest(directory/'staged/field_report_receiver.py')!=meta['candidate_receiver_hash']:
        raise ValueError('staged receiver changed')
    targets={n:root/n for n in source_names(role)}
    if role=='watchtower':targets['field_report_receiver.py']=RECEIVER
    changed=[]
    for name,target in targets.items():
        candidate=directory/'staged'/name
        if target.exists() and w.digest(candidate)==w.digest(target):continue
        temp=target.with_name(target.name+'.observation-pending')
        put(temp,candidate.read_text());os.replace(temp,target)
        changed.append(str(target))
    refreshed=[]
    if role=='watchtower' and changed:
        # Both long-lived consumers import the modified strict evaluator.
        for service in ('ddk-watchtower-field-receiver.service','bmes-controls-bridge.service'):
            run(['systemctl','restart',service]);run(['systemctl','is-active',service]);refreshed.append(service)
    result={'at':w.stamp(),'commit':meta['commit'],'installed_hashes':{str(p):w.digest(p) for p in targets.values()},
            'changed_files':changed,'refreshed':refreshed,'observation_disabled':(directory/'DISABLED').exists()}
    w.write_new(directory/'INSTALLED.json',result)
    return result


def arm(window_id,payload):
    role,root,directory,user=identity(window_id)
    meta=json.loads((directory/'STAGED.json').read_bytes())
    if role=='watchtower':assert_setup(meta['binding'])
    unit='bmes-observation-'+window_id+'-close.service'
    with w.locked(directory):
        window={**payload,**meta['binding'],'window_id':window_id,'role':role,'database':w.DATABASE,'unit':unit}
        w.claim(directory,window)
        # Persistent one-time shutdown service: after reboot it closes on boot-ID
        # mismatch; it never launches observation or replenishes a window.
        text='[Unit]\nDescription=BMES one-time observation credential cleanup\nAfter=local-fs.target\n\n[Service]\nType=exec\nUser=root\nWorkingDirectory='+str(root)+'\nEnvironment=PYTHONDONTWRITEBYTECODE=1\nExecStart=/usr/bin/python3 -B -m recovery.observation_window watchdog --directory '+str(directory)+'\nRestart=on-failure\nRestartSec=2\nRemainAfterExit=yes\n\n[Install]\nWantedBy=multi-user.target\n'
        put(Path('/etc/systemd/system')/unit,text)
    run(['systemctl','daemon-reload']);run(['systemctl','enable','--now',unit])
    for _ in range(20):
        if (directory/'ARMED.json').exists():break
        time.sleep(.1)
    if not (directory/'ARMED.json').exists() or run(['systemctl','is-active',unit])!='active':
        w.close(directory,'shutdown_not_armed');raise ValueError('shutdown not armed')
    return {'armed':True,'unit':unit,'window':json.loads((directory/'WINDOW.json').read_bytes())}


def ready_to_provision(directory):
    window=json.loads((directory/'WINDOW.json').read_bytes())
    if (time.time()>=window['deadline_epoch']-1100 or (directory/'CLOSED.json').exists()
            or not (directory/'ARMED.json').exists()
            or run(['systemctl','is-active',window['unit']])!='active'):
        raise ValueError('window closed, short, or watchdog absent')
    return window


def credentials(window_id,payload):
    role,root,directory,user=identity(window_id)
    with w.locked(directory):
        window=ready_to_provision(directory)
        manifest=json.loads((directory/'CLEANUP.json').read_bytes())
        def tracked(path):
            manifest['files'][str(path)]=w.digest(path);w.replace_json(directory/'CLEANUP.json',manifest)
        if role=='sentry':
            key=directory/'ssh/report_ed25519'
            if key.exists():raise ValueError('credentials already issued')
            for target in (key,Path(str(key)+'.pub'),directory/'report.secret',directory/'ssh/known_hosts'):
                if target.exists():raise ValueError('existing temporary credential')
                manifest['files'][str(target)]=None
            w.replace_json(directory/'CLEANUP.json',manifest)
            run(['ssh-keygen','-q','-t','ed25519','-N','','-C',window_id,'-f',str(key)])
            os.chown(key,user.pw_uid,user.pw_gid);tracked(key);tracked(Path(str(key)+'.pub'))
            secret=directory/'report.secret';put(secret,secrets.token_hex(32)+'\n',0o640);os.chown(secret,0,user.pw_gid);tracked(secret)
            parts=payload['host_public'].split()
            if len(parts)<2 or parts[0]!='ssh-ed25519':raise ValueError('host key type')
            known=directory/'ssh/known_hosts';put(known,'100.96.25.43 '+parts[0]+' '+parts[1]+'\n');tracked(known)
            return {'issued':True,'report_public':Path(str(key)+'.pub').read_text().strip()}
        assert_setup(window)
        wrapper=WRAPPERS/window_id/'report-ssh';relay=directory/'report-relay'
        staged=json.loads((directory/'STAGED.json').read_bytes())['wrapper_account_preflight']
        if any(w.digest(path)!=sha for path,sha in staged['hashes'].items()):raise ValueError('wrapper drift')
        sudoers=Path('/etc/sudoers.d')/('bmes-'+window_id)
        rule='astro ALL=(ddk-watchtower) NOPASSWD: '+str(relay)+' ""\n'
        if sudoers.exists():raise ValueError('preexisting sudo rule')
        manifest['files'][str(sudoers)]=hashlib.sha256(rule.encode()).hexdigest();w.replace_json(directory/'CLEANUP.json',manifest)
        put(sudoers,rule,0o440)
        run(['visudo','-cf',str(sudoers)])
        public=payload['report_public'].split()
        if len(public)<2 or public[0]!='ssh-ed25519':raise ValueError('report key type')
        expiry=dt.datetime.fromtimestamp(window['deadline_epoch'],dt.timezone.utc).strftime('%Y%m%d%H%M%SZ')
        line='from="100.122.49.102",restrict,expiry-time="'+expiry+'",command="'+str(wrapper)+'" '+public[0]+' '+public[1]+' '+window_id+'\n'
        auth=Path('/home/astro/.ssh/authorized_keys')
        if auth.read_bytes() and not auth.read_bytes().endswith(b'\n'):line='\n'+line
        manifest['lines'][str(auth)]=line;w.replace_json(directory/'CLEANUP.json',manifest)
        with auth.open('a') as f:f.write(line);f.flush();os.fsync(f.fileno())
        return {'issued':True,'expires_at':expiry,'forced_command':True,'no_forwarding':True}


def receive_secret(window_id):
    role,root,directory,user=identity(window_id)
    if role!='watchtower':raise ValueError('wrong host')
    with w.locked(directory):
        ready_to_provision(directory)
        raw=sys.stdin.buffer.read(128)
        if not re.fullmatch(b'[0-9a-f]{64}\n',raw):raise ValueError('secret format')
        dest=Path('/etc/ddk-watchtower/field-reporter-secrets/sentry-ser5')
        manifest=json.loads((directory/'CLEANUP.json').read_bytes())
        # Track before writing: an interrupted provision remains cleanup-owned.
        if dest.exists():raise ValueError('preexisting reporting secret')
        manifest['files'][str(dest)]=hashlib.sha256(raw).hexdigest();w.replace_json(directory/'CLEANUP.json',manifest)
        put(dest,raw.decode(),0o640);os.chown(dest,0,user.pw_gid)
    return {'provisioned':True}


def enable(window_id):
    role,root,directory,user=identity(window_id)
    with w.locked(directory):
        window=ready_to_provision(directory)
        policy=json.loads((directory/'policy.json').read_bytes());policy['mode']='observe'
        if role=='watchtower':
            assert_setup(window)
            if not Path('/etc/ddk-watchtower/field-reporter-secrets/sentry-ser5').exists():raise ValueError('secret absent')
            full=json.loads(POLICY.read_bytes())
            if full['normal_recording']['mode']!='disabled':raise ValueError('unexpected active policy')
            full['normal_recording']=policy;w.replace_json(POLICY,full)
        w.replace_json(directory/'policy.json',policy)
        (directory/'DISABLED').unlink()
    return {'observation_enabled':True,'repair_disabled':(root/'DISABLED').exists(),'prior_window_closed':(root/'OBSERVATION_CLOSED').exists()}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['stage','install','arm','credentials','receive-secret','enable'])
    p.add_argument('--window-id',required=True);a=p.parse_args()
    if a.action=='receive-secret':result=receive_secret(a.window_id)
    elif a.action in ('stage','arm','credentials'):result=globals()[a.action](a.window_id,json.load(sys.stdin))
    else:result=globals()[a.action](a.window_id)
    print(json.dumps(result))


if __name__=='__main__':main()
