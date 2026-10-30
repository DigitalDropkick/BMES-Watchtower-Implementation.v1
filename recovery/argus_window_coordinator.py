"""Read-only operator-SSH collection of actual finite cleanup arm evidence.

Uses existing operator access, never report credentials. No grant, clock, service,
camera, approval or policy mutation. Missing/offline hosts stop this finite read;
there is no reconnect loop or replacement of measured results with passed flags.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import pwd
import re
import socket
import time

from . import argus_access_cleanup as cleanup
from . import argus_normal_transport as transport
from .deploy import argus_window_artifacts as artifacts

HOSTS={
    'argus':{'target':'argus','address':'100.69.40.117','login':'bmesecurity','hostname':'bmesecurity-SER',
             'account':'bmesecurity','uid':1000,'home':'/home/bmesecurity'},
    'watchtower':{'target':'100.96.25.43','address':'100.96.25.43','login':'astro','hostname':'vps-vii-watchtower',
                  'account':'ddk-watchtower','uid':999,'home':'/opt/ddk-watchtower'},
}
TOOLS_PARENT=Path('/opt/bmes-argus-window-tools')


def require(ok,reason):
    if not ok:raise ValueError(reason)


def check_tools(tools_commit):
    require(re.fullmatch('[0-9a-f]{40}',str(tools_commit)),'invalid_tools_identity')
    root=TOOLS_PARENT/tools_commit
    require(Path(__file__).resolve()==root/'recovery/argus_window_coordinator.py','tools_runtime_location_drift')
    manifest=cleanup.read_json(root/'TOOLS-INSTALLATION.json')
    require(manifest.get('commit')==tools_commit and isinstance(manifest.get('source_sha256'),dict),'tools_manifest_unavailable')
    required={'recovery/deploy/argus_bootstrap_loader.py','recovery/deploy/argus_window_artifacts.py',
              'recovery/argus_report_provision.py','recovery/argus_watchtower_provision.py',
              'recovery/argus_window_coordinator.py','recovery/argus_private_provisioning.py','recovery/argus_watchtower_admin.py'}
    require(required==set(manifest['source_sha256']),'tools_manifest_incomplete')
    for name,digest in manifest['source_sha256'].items():
        require(isinstance(name,str) and not name.startswith('/') and '..' not in Path(name).parts,'tools_manifest_path_invalid')
        path=root/name;cleanup.protected(path)
        require(hashlib.sha256(path.read_bytes()).hexdigest()==digest,'tools_source_drift')
    return root


def attest_local(role,plan_id,tools_commit,*,clock=time.time):
    require(role in HOSTS and cleanup.core._uuid(plan_id),'peer_identity_invalid')
    tools_root=check_tools(tools_commit)
    expected=HOSTS[role];account=pwd.getpwnam(expected['account'])
    require(os.geteuid()==0 and socket.gethostname()==expected['hostname']
            and (account.pw_uid,account.pw_dir)==(expected['uid'],expected['home']),'peer_actual_host_or_account_drift')
    access=cleanup.read_json(cleanup.BASE/'access'/plan_id/'ACCESS.json')
    cleanup.validate(access,role,plan_id);cleanup.current_binding(access)
    digest=cleanup.core.digest(access)
    receipt=artifacts.observe_watchdog(role,plan_id,access['issued_at'],access['expires_at'],digest,clock=clock)
    require(receipt.get('actual_access_verified') is True and receipt.get('actual_current_binding_verified') is True,
            'peer_actual_access_not_verified')
    cleanup.current_binding(access)
    return {'schema_version':1,'provenance':'actual_root_read_only_watchdog_observer','tools_commit':tools_commit,
            'hostname':expected['hostname'],'effective_uid':0,'service_uid':account.pw_uid,
            'role':role,'plan_id':plan_id,'receipt':receipt,
            'source_bindings':{'tools_manifest_sha256':hashlib.sha256((tools_root/'TOOLS-INSTALLATION.json').read_bytes()).hexdigest(),
                'installed_manifest_sha256':hashlib.sha256((Path('/opt/bmes-argus-observation/candidates')/artifacts.CANDIDATE/'INSTALL-MANIFEST.json'
                    if role=='argus' else Path('/opt/bmes-argus-administration/runtime')/artifacts.CANDIDATE/'ADMIN-RUNTIME-INSTALLATION.json').read_bytes()).hexdigest()}}


def checked_attestation(result,role,plan_id,tools_commit,expected_access,issued,expires,begin,end,elapsed,source_bindings):
    require(isinstance(result,dict) and set(result)=={'schema_version','provenance','tools_commit','hostname',
        'effective_uid','service_uid','role','plan_id','receipt','source_bindings'} and result['schema_version']==1
        and result['provenance']=='actual_root_read_only_watchdog_observer'
        and result['tools_commit']==tools_commit and result['role']==role and result['plan_id']==plan_id
        and result['hostname']==HOSTS[role]['hostname'] and result['effective_uid']==0
        and result['service_uid']==HOSTS[role]['uid'] and result['source_bindings']==source_bindings,
        'peer_attestation_host_mismatch')
    receipt=result['receipt'];unit='bmes-argus-access-cleanup-'+plan_id.replace('-','')[:12]
    fields={'schema_version','role','plan_id','candidate_commit','access_sha256','issued_at','expires_at',
        'cleanup_due_at','observed_at','timer_unit','service_unit','armed','unit_source_sha256',
        'actual_access_verified','actual_current_binding_verified'}
    require(isinstance(receipt,dict) and set(receipt)==fields and receipt['schema_version']==1
            and receipt['role']==role and receipt['plan_id']==plan_id
            and receipt['candidate_commit']==artifacts.CANDIDATE and receipt['access_sha256']==expected_access
            and receipt['issued_at']==issued and receipt['expires_at']==expires and receipt['cleanup_due_at']==expires-30
            and receipt['timer_unit']==unit+'.timer' and receipt['service_unit']==unit+'.service'
            and receipt['armed'] is True and receipt['actual_access_verified'] is True
            and receipt['actual_current_binding_verified'] is True,'peer_attestation_scope_mismatch')
    generated=artifacts.artifacts(plan_id,issued,expires,watchtower_binding={'tools_commit':tools_commit,**source_bindings} if role=='watchtower' else None)
    hashes={suffix:hashlib.sha256(generated[role+'/'+unit+suffix].encode()).hexdigest()for suffix in ('.timer','.service')}
    require(receipt['unit_source_sha256']==hashes,'peer_attestation_unit_drift')
    remote=receipt['observed_at']
    require(all(cleanup.core._number(v)for v in (begin,end,elapsed,remote)) and end>=begin and elapsed>=0
            and abs(end-begin-elapsed)<=.5,'peer_clock_probe_inconsistent')
    lower,upper=remote-end,remote-begin;bound=max(abs(lower),abs(upper))
    require(bound<=2,'peer_clock_bound_exceeded')
    require(issued<=remote<expires-35,'peer_attestation_expired')
    return {**result,'ssh_measurement':{'local_started_at':begin,'local_finished_at':end,
             'monotonic_elapsed':elapsed,'offset_lower':lower,'offset_upper':upper,'conservative_bound':bound}}


def collect_arms(plan_id,tools_commit,issued,expires,access_sha256,source_bindings,*,runner=transport.bounded_report_run,
                 clock=time.time,monotonic=time.monotonic):
    require(cleanup.core._uuid(plan_id) and re.fullmatch('[0-9a-f]{40}',str(tools_commit)),'peer_request_identity_invalid')
    artifacts.artifacts(plan_id,issued,expires)
    require(isinstance(access_sha256,dict) and set(access_sha256)==set(HOSTS)
            and all(cleanup.core._hash(v)for v in access_sha256.values()),'peer_access_bindings_missing')
    require(isinstance(source_bindings,dict) and set(source_bindings)==set(HOSTS)
            and all(isinstance(v,dict) and set(v)=={'tools_manifest_sha256','installed_manifest_sha256'}
                    and all(cleanup.core._hash(h)for h in v.values()) for v in source_bindings.values()),
            'peer_source_bindings_missing')
    results={};started=clock()
    for role,spec in HOSTS.items():
        require(clock()<expires-60,'peer_collection_deadline_insufficient')
        root=TOOLS_PARENT/tools_commit
        argv=['/usr/bin/ssh','-T','-o','BatchMode=yes','-o','ConnectTimeout=5','-o','ConnectionAttempts=1',
              '-o','StrictHostKeyChecking=yes','-o','ClearAllForwardings=yes','-o','PermitLocalCommand=no',
              '-o','ProxyCommand=none','-o','ProxyJump=none','-o','ControlMaster=no','-o','ControlPath=none',
              '-o','Hostname='+spec['address'],'-l',spec['login'],spec['target'],
              'sudo','-n','/usr/bin/env','--chdir='+str(root),'/usr/bin/python3','-E','-s','-B',str(root/'recovery/deploy/argus_bootstrap_loader.py'),
              '--attest-local','--role',role,'--plan-id',plan_id,'--tools-commit',tools_commit,
              '--tools-manifest-sha256',source_bindings[role]['tools_manifest_sha256'],
              '--installed-manifest-sha256',source_bindings[role]['installed_manifest_sha256']]
        begin,mono=clock(),monotonic()
        answer=runner(argv,input=b'',timeout=15,output_limit=16384)
        end,elapsed=clock(),monotonic()-mono
        require(answer.returncode==0,'peer_attestation_unavailable_no_retry')
        result=transport.decode(answer.stdout)
        results[role]=checked_attestation(result,role,plan_id,tools_commit,access_sha256[role],issued,expires,begin,end,elapsed,source_bindings[role])
    require(clock()-started<=35,'peer_collection_not_fresh')
    return {'schema_version':1,'provenance':'existing_operator_ssh_read_only','plan_id':plan_id,
            'tools_commit':tools_commit,'issued_at':issued,'expires_at':expires,'collected_at':clock(),'roles':results}


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--attest-local',action='store_true',required=True)
    parser.add_argument('--role',choices=HOSTS,required=True);parser.add_argument('--plan-id',required=True)
    parser.add_argument('--tools-commit',required=True);args=parser.parse_args()
    print(json.dumps(attest_local(args.role,args.plan_id,args.tools_commit),sort_keys=True))


if __name__=='__main__':
    try:main()
    except Exception:
        print('{"attested":false,"outcome":"unverified","reason":"peer_attestation_failed"}')
        raise SystemExit(2)
