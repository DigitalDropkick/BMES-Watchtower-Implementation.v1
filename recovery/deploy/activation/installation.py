"""Prepare fixed wrappers, disabled configs and inert finite unit definitions.

No keys, sudo grants, allowance ledgers, leases, state SQL, camera API or unit
start occurs. The caller must have authorization for additive disabled staging.
"""
import hashlib
import json
import os
from pathlib import Path
import pwd
import re
import shlex
from recovery.observation_window import write_new


def wrapper(role, root):
    parent,user={'watchtower':('/opt/ddk-watchtower','ddk-watchtower'),
                 'sentry':('/home/bmess-ii','bmess-ii'),
                 'worker':('/home/ddropkick','ddropkick')}[role]
    if not re.fullmatch(re.escape(parent)+'/repair-candidates/[0-9a-f]{40}',str(root)):
        raise ValueError('fixed candidate wrapper root required')
    command,args={'watchtower':('bmes-sentry-recording-report-v1',['recovery.normal_transport','relay','--policy','maintenance/normal-evidence.json']),
                  'sentry':('bmes-repair-pilot-diagnostic-v1',['recovery.diagnostic_worker','--config','diagnostic.json','--state','diagnostic-state']),
                  'worker':('bmes-repair-pilot-action-v1',['recovery.worker','--config','worker.json','--state','worker-state'])}[role]
    # env options MUST precede assignments; regression exercises GNU env itself.
    argv=['/usr/bin/env','-i','--chdir='+str(root),'HOME='+parent,'PATH=/usr/bin:/bin','/usr/bin/python3','-B','-m',*args]
    if role!='worker':argv=['sudo','-n','-u',user,*argv]
    return '#!/bin/sh\nset -eu\n[ "${SSH_ORIGINAL_COMMAND-}" = '+shlex.quote(command)+' ] || exit 126\nexec '+shlex.join(argv)+'\n'


def prepare_disabled(root, role):
    root=Path(root);m=root/'maintenance'
    if os.geteuid()!=0:raise PermissionError('approved administrator required')
    install=json.loads((root/'INSTALLATION.json').read_bytes())
    if install['role']!=role or install['commit']!=root.name:raise ValueError('installation binding mismatch')
    if not (root/'DISABLED').exists() or not (m/'OBSERVATION_DISABLED').exists():raise ValueError('disabled root required')
    if any((m/n).exists() for n in ['ACCESS.json','MAINTENANCE.json','OWNER-ACTIVATION.json','CLOSED.json','ssh','credentials']):raise ValueError('new unused candidate required')
    user={'watchtower':'ddk-watchtower','sentry':'bmess-ii','worker':'ddropkick'}[role];gid=pwd.getpwnam(user).pw_gid
    sources={'watchtower':{'pilot.json':'repair-controller-disabled.json','maintenance/normal-evidence.json':'normal-evidence-disabled.json'},
             'sentry':{'diagnostic.json':'diagnostic-disabled.json','maintenance/collector.json':'collector-disabled.json'},
             'worker':{'worker.json':'worker-disabled.json'}}[role]
    hashes={}
    def put(path, raw, mode, group=0):
        fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,mode)
        with os.fdopen(fd,'wb') as f:
            os.fchown(f.fileno(),0,group);f.write(raw);f.flush();os.fsync(f.fileno())
        hashes[str(path)]=hashlib.sha256(raw).hexdigest()
    for dest,src in sources.items():put(root/dest,(root/'recovery/config'/src).read_bytes(),0o640,gid)
    name={'watchtower':'report','sentry':'diagnostic','worker':'action'}[role]+'-wrapper'
    path=m/name if role=='worker' else Path('/usr/local/libexec')/('bmes-rp-'+root.name[:12])/name
    path.parent.mkdir(mode=0o755,parents=True,exist_ok=True)
    put(path,wrapper(role,str(root)).encode(),0o755)
    if role=='watchtower':
        for src in (root/'proposed-units').iterdir():
            put(Path('/run/systemd/system')/src.name,src.read_bytes(),0o644)
        timer=Path('/run/systemd/system')/('bmes-rp-'+root.name[:12]+'@verify.timer.d')
        timer.mkdir(mode=0o755)
        put(timer/'cadence.conf',b'[Timer]\nOnUnitInactiveSec=\nOnUnitInactiveSec=30\n',0o644)
    write_new(m/'DISABLED-INSTALLATION.json',dict(role=role,files=hashes,clock_started=False,credentials_issued=False))
    return {'role':role,'files':hashes,'clock_started':False,'credentials_issued':False}
