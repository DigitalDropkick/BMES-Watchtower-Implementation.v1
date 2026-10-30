"""Offline only: fixed next-window wrapper and absolute watchdog artifacts.

Does not provision, install, enable, contact a host, or contain a credential.
"""
import argparse
import datetime as dt
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat
import subprocess
import time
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
if [ ! -d /var/lib/bmes-argus-observation/control ] || [ -L /var/lib/bmes-argus-observation/control ] || [ -e /var/lib/bmes-argus-observation/control/OBSERVATION_DISABLED ] || [ -L /var/lib/bmes-argus-observation/control/OBSERVATION_DISABLED ]; then
    printf '%s\\n' '{"disabled":true}'
    exit 0
fi
exec /usr/sbin/runuser -u ddk-watchtower -- /usr/bin/env -i --chdir=/opt/ddk-watchtower/argus-normal-observation PATH=/usr/bin:/bin LANG=C LC_ALL=C /usr/bin/timeout --kill-after=2s 22s /usr/bin/python3 -E -s -B -m recovery.argus_normal_transport relay --policy /opt/ddk-watchtower/argus-normal-observation/transport-relay.json
'''


def artifacts(plan, issued, expires, *, watchtower_binding=None):
    if str(uuid.UUID(plan))!=plan or type(issued) not in (int,float) or type(expires) not in (int,float) or expires-issued!=900:
        raise ValueError('one_exact_900_second_window_required')
    if not 0<issued<expires or any(not math.isfinite(v) for v in (issued,expires)):
        raise ValueError('finite_absolute_window_required')
    short=uuid.UUID(plan).hex[:12]
    when=dt.datetime.fromtimestamp(expires-30,dt.timezone.utc).strftime('%Y-%m-%d %H:%M:%S.%f UTC')
    result={'bmes-argus-recording-report-v1':WRAPPER,
            'bmes-argus-relay-root':RELAY}
    roots={'argus':'/opt/bmes-argus-observation/candidates/'+CANDIDATE,
           'watchtower':'/opt/bmes-argus-administration/runtime/'+CANDIDATE}
    if watchtower_binding is not None:
        if (not isinstance(watchtower_binding,dict) or set(watchtower_binding)!=
            {'tools_commit','tools_manifest_sha256','installed_manifest_sha256'}
            or not re.fullmatch('[0-9a-f]{40}',str(watchtower_binding['tools_commit']))
            or not all(re.fullmatch('[0-9a-f]{64}',str(watchtower_binding[k]))
                for k in ('tools_manifest_sha256','installed_manifest_sha256'))):
            raise ValueError('watchtower_root_source_binding_required')
    for role,root in roots.items():
        unit='bmes-argus-access-cleanup-'+short
        writable=(BASE+' /home/bmesecurity/argus-normal-observation' if role=='argus' else
                  BASE+' /etc/ddk-watchtower /home/astro/.ssh')
        command=f'/usr/bin/timeout --kill-after=2s 25s /usr/bin/python3 -E -s -B -m recovery.argus_access_cleanup --role {role} --plan-id {plan} --execute-scoped-cleanup'
        if role=='watchtower':
            command='/usr/bin/false'
            if watchtower_binding is not None:
                b=watchtower_binding
                command=(f'/usr/bin/timeout --kill-after=2s 25s /usr/bin/python3 -E -s -B /opt/bmes-argus-window-tools/{b["tools_commit"]}/recovery/deploy/argus_bootstrap_loader.py'
                    f' --role watchtower --tools-commit {b["tools_commit"]} --tools-manifest-sha256 {b["tools_manifest_sha256"]}'
                    f' --installed-manifest-sha256 {b["installed_manifest_sha256"]} --execute-watchtower-cleanup --plan-id {plan}')
        # Separate role hosts use the same exact own-plan unit name.
        service=f'''[Unit]
Description=One finite Argus reporting cleanup {plan}
[Service]
Type=exec
User=root
WorkingDirectory={root}
ExecStart={command}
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


TIMER_FIELDS=('Id','LoadState','ActiveState','SubState','Result','Unit','Triggers','FragmentPath',
    'DropInPaths','NeedDaemonReload','Transient','UnitFileState','Persistent','AccuracyUSec',
    'RandomizedDelayUSec','TimersCalendar','LastTriggerUSecMonotonic')
SERVICE_FIELDS=('Id','LoadState','ActiveState','SubState','Result','FragmentPath','DropInPaths',
    'NeedDaemonReload','Transient','User','MainPID','InvocationID','ExecMainStartTimestampMonotonic')


def verify_watchdog(role, plan, issued, expires, access_sha256, files, timer, service, now, *, watchtower_binding=None):
    """Pure check of exact source and actual manager observations, not an arm command."""
    def require(ok,reason):
        if not ok:raise ValueError(reason)
    require(role in {'argus','watchtower'} and re.fullmatch('[0-9a-f]{64}',str(access_sha256)),
            'watchdog_scope_invalid')
    require(role!='watchtower' or watchtower_binding is not None,'watchtower_cleanup_source_not_configured')
    source=artifacts(plan,issued,expires,watchtower_binding=watchtower_binding)
    unit='bmes-argus-access-cleanup-'+uuid.UUID(plan).hex[:12]
    expected={suffix:source[role+'/'+unit+suffix] for suffix in ('.timer','.service')}
    require(files==expected,'watchdog_source_drift')
    require(type(now) in (int,float) and math.isfinite(now) and issued<=now<expires-35,'watchdog_window_unavailable')
    require(isinstance(timer,dict) and isinstance(service,dict),'watchdog_manager_observation_missing')
    for suffix,props in (('.timer',timer),('.service',service)):
        require(all(props.get(key)==value for key,value in {
            'Id':unit+suffix,'LoadState':'loaded','FragmentPath':'/etc/systemd/system/'+unit+suffix,
            'DropInPaths':'','NeedDaemonReload':'no','Transient':'no'}.items()),'watchdog_loaded_source_unverified')
    require(all(timer.get(key)==value for key,value in {
        'ActiveState':'active','SubState':'waiting','Result':'success','Unit':unit+'.service',
        'Triggers':unit+'.service','UnitFileState':'enabled','Persistent':'yes','AccuracyUSec':'1s',
        'LastTriggerUSecMonotonic':'0'}.items()) and timer.get('RandomizedDelayUSec') in {'0','0s','0us'},
        'watchdog_timer_not_armed')
    calendar=timer.get('TimersCalendar','')
    found=re.findall(r'next_elapse=@([0-9]+(?:\.[0-9]+)?)',calendar)
    require(len(found)==1 and calendar.count('OnCalendar=')==1
            and abs(float(found[0])-(expires-30))<=0.000001,'watchdog_absolute_deadline_unverified')
    require(all(service.get(key)==value for key,value in {
        'ActiveState':'inactive','SubState':'dead','Result':'success','User':'root','MainPID':'0',
        'InvocationID':'','ExecMainStartTimestampMonotonic':'0'}.items()),'watchdog_service_already_used')
    return {'schema_version':1,'role':role,'plan_id':plan,'candidate_commit':CANDIDATE,
        'access_sha256':access_sha256,'issued_at':issued,'expires_at':expires,'cleanup_due_at':expires-30,
        'observed_at':now,'timer_unit':unit+'.timer','service_unit':unit+'.service','armed':True,
        'unit_source_sha256':{k:hashlib.sha256(v.encode()).hexdigest() for k,v in files.items()}}


def observe_watchdog(role,plan,issued,expires,access_sha256,*,clock=time.time):
    """Read only, bounded: exact root-owned unit files and systemd properties."""
    if os.geteuid()!=0:raise ValueError('watchdog_actual_root_required')
    from recovery import argus_access_cleanup as cleanup
    from recovery import boot_inventory as core
    watchtower_binding=None
    if role=='watchtower':
        from recovery import argus_watchtower_admin as admin
        binding=admin.read_binding(plan)
        watchtower_binding=admin.artifact_binding(binding)
    def access_check():
        manifest=cleanup.read_json(Path(BASE)/'access'/plan/'ACCESS.json')
        cleanup.validate(manifest,role,plan)
        if (core.digest(manifest)!=access_sha256 or manifest['candidate_commit']!=CANDIDATE
                or manifest['issued_at']!=issued or manifest['expires_at']!=expires
                or hashlib.sha256(Path('/etc/machine-id').read_bytes()).hexdigest()!=manifest['machine_sha256']):
            raise ValueError('watchdog_actual_access_binding_changed')
        if role=='watchtower':
            actual=admin.validate_execution(plan)
            if core.digest(actual)!=core.digest(manifest) or admin.read_binding(plan)!=binding:
                raise ValueError('watchdog_admin_binding_changed')
        else:cleanup.current_binding(manifest)
        return core.digest(manifest)
    before_access=access_check()
    unit='bmes-argus-access-cleanup-'+uuid.UUID(plan).hex[:12]
    files={};observations={}
    for suffix,fields in (('.timer',TIMER_FIELDS),('.service',SERVICE_FIELDS)):
        path=Path('/etc/systemd/system')/(unit+suffix)
        for parent in path.parents:
            metadata=parent.lstat()
            if parent.is_symlink() or not stat.S_ISDIR(metadata.st_mode) or metadata.st_uid!=0 or metadata.st_mode&0o022:
                raise ValueError('watchdog_unit_parent_unprotected')
        metadata=path.lstat()
        if path.is_symlink() or not stat.S_ISREG(metadata.st_mode) or metadata.st_uid!=0 or metadata.st_mode&0o022 or metadata.st_nlink!=1 or metadata.st_size>32768:
            raise ValueError('watchdog_unit_file_unprotected')
        raw=path.read_bytes();files[suffix]=raw.decode()
        argv=['/usr/bin/systemctl','show','--timestamp=unix',unit+suffix]
        for field in fields:argv.extend(['-p',field])
        result=subprocess.run(argv,capture_output=True,text=True,timeout=3,
            env={'PATH':'/usr/bin:/bin','LANG':'C','LC_ALL':'C','TZ':'UTC'})
        if result.returncode or len(result.stdout)>16384:raise ValueError('watchdog_manager_read_failed')
        observations[suffix]=dict(line.split('=',1) for line in result.stdout.splitlines() if '=' in line)
        if path.read_bytes()!=raw:raise ValueError('watchdog_file_changed_during_read')
    result=verify_watchdog(role,plan,issued,expires,access_sha256,files,
                           observations['.timer'],observations['.service'],clock(),watchtower_binding=watchtower_binding)
    if access_check()!=before_access:raise ValueError('watchdog_access_changed_during_read')
    result.update(actual_access_verified=True,actual_current_binding_verified=True)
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
