"""Offline only: fixed next-window wrapper and absolute watchdog artifacts.

Does not provision, install, enable, contact a host, or contain a credential.
"""
import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import uuid

CANDIDATE='73d0c5351480875b44b8f9ebbb908c8da29a9cdd'
BASE='/var/lib/bmes-argus-observation'
WRAPPER='''#!/bin/sh
set -eu
[ "$#" -eq 0 ] || exit 64
[ "${SSH_ORIGINAL_COMMAND-}" = bmes-argus-recording-report-v1 ] || exit 64
[ "$(/usr/bin/id -un)" = astro ] || exit 77
exec /usr/bin/sudo -n -- /usr/local/libexec/bmes-argus-relay-root
'''
RELAY='''#!/bin/sh
set -eu
[ "$#" -eq 0 ] || exit 64
[ "$(/usr/bin/id -u)" = 0 ] || exit 77
cd /opt/ddk-watchtower/argus-normal-observation
exec /usr/sbin/runuser -u ddk-watchtower -- /usr/bin/env -i PATH=/usr/bin:/bin LANG=C LC_ALL=C /usr/bin/timeout --kill-after=2s 22s /usr/bin/python3 -E -s -B -m recovery.argus_normal_transport relay --policy /opt/ddk-watchtower/argus-normal-observation/transport-relay.json
'''


def artifacts(plan, issued, expires):
    if str(uuid.UUID(plan))!=plan or type(issued) not in (int,float) or type(expires) not in (int,float) or expires-issued!=900:
        raise ValueError('one_exact_900_second_window_required')
    if not 0<issued<expires or any(not __import__('math').isfinite(v) for v in (issued,expires)):
        raise ValueError('finite_absolute_window_required')
    short=uuid.UUID(plan).hex[:12]
    when=dt.datetime.fromtimestamp(expires-30,dt.timezone.utc).strftime('%Y-%m-%d %H:%M:%S.%f UTC')
    result={'bmes-argus-recording-report-v1':WRAPPER,
            'bmes-argus-relay-root':RELAY}
    roots={'argus':'/opt/bmes-argus-observation/candidates/'+CANDIDATE,
           'watchtower':'/opt/ddk-watchtower/argus-normal-observation'}
    for role,root in roots.items():
        unit='bmes-argus-access-cleanup-'+short
        writable=(BASE+' /home/bmesecurity/argus-normal-observation' if role=='argus' else
                  BASE+' /etc/ddk-watchtower /home/astro/.ssh '+root+'/OBSERVATION_DISABLED')
        # Separate role hosts use the same exact own-plan unit name.
        service=f'''[Unit]
Description=One finite Argus reporting cleanup {plan}
[Service]
Type=exec
User=root
WorkingDirectory={root}
ExecStart=/usr/bin/timeout --kill-after=2s 25s /usr/bin/python3 -E -s -B -m recovery.argus_access_cleanup --role {role} --plan-id {plan} --execute-scoped-cleanup
RuntimeMaxSec=25s
TimeoutStopSec=2s
KillMode=control-group
Restart=no
UMask=0077
PrivateTmp=yes
PrivateNetwork=yes
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=read-only
ReadWritePaths={writable}
CPUAccounting=yes
MemoryAccounting=yes
MemoryMax=128M
StandardOutput=journal
StandardError=journal
'''
        timer=f'''[Unit]
Description=Absolute one-use Argus cleanup deadline {plan}
[Timer]
OnCalendar={when}
AccuracySec=1s
RandomizedDelaySec=0
Persistent=yes
Unit={unit}.service
[Install]
WantedBy=timers.target
'''
        result[role+'/'+unit+'.service']=service
        result[role+'/'+unit+'.timer']=timer
    result['WINDOW.json']=json.dumps({'schema_version':1,'candidate_commit':CANDIDATE,'plan_id':plan,
        'issued_at':issued,'expires_at':expires,'cleanup_due_at':expires-30,
        'mode':'disabled','policy_status':'PROPOSED','approval':False,
        'credentials_created':False,'services_installed':False,'armed':False},sort_keys=True,indent=2)+'\n'
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan-id',required=True)
    parser.add_argument('--issued-at',type=float,required=True)
    parser.add_argument('--expires-at',type=float,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    files=artifacts(args.plan_id,args.issued_at,args.expires_at)
    args.output.mkdir(mode=0o700)
    hashes={}
    for name,value in files.items():
        path=args.output/name
        path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
        with os.fdopen(fd,'w') as stream:stream.write(value)
        hashes[name]=hashlib.sha256(value.encode()).hexdigest()
    print(json.dumps({'prepared_only':True,'sha256':hashes},sort_keys=True))


if __name__=='__main__':main()
