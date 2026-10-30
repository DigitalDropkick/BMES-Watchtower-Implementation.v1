"""Fixed Watchtower administrative boundary; never import code from its home.

Root APIs are entered only through the verified sidecar loader. The standalone
service-proof mode is read only, requires UID999, and uses only the standard
library. Cleanup keeps the original ACCESS schema, scope and one-use records.
"""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import pwd
import re
import socket
import sqlite3
import stat
import sys
import time

CANDIDATE='73d0c5351480875b44b8f9ebbb908c8da29a9cdd'
ARCHIVE='20626828d150db24bde104b5d769364cc7d574369393e5fa8521402cc1b681ef'
MIRROR=Path('/opt/bmes-argus-administration/runtime')/CANDIDATE
NORMAL_ROOT=Path('/opt/ddk-watchtower/argus-normal-observation')
TOOLS=Path('/opt/bmes-argus-window-tools')
BASE=Path('/var/lib/bmes-argus-observation')
MARKER=BASE/'control/OBSERVATION_DISABLED'
DATABASE=Path('/opt/ddk-watchtower/data/watchtower.db')
BINDING_FIELDS={'schema_version','role','plan_id','candidate_commit','tools_commit',
                'tools_manifest_sha256','installed_manifest_sha256'}
PROOF_FIELDS={'runtime_manifest_sha256','expected_source_sha256','operational_state','operational_state_changed_at'}


def require(value,reason):
    if not value:raise ValueError(reason)


def sha(raw):return hashlib.sha256(raw).hexdigest()
def digest(value):return sha(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode())
def base():
    from recovery import argus_access_cleanup
    return argus_access_cleanup


def read_binding(plan):
    cleanup=base();require(cleanup.core._uuid(plan),'admin_plan_invalid')
    value=cleanup.read_json(BASE/'access'/plan/'ADMIN-BINDING.json')
    require(isinstance(value,dict) and set(value)==BINDING_FIELDS and value['schema_version']==1
        and value['role']=='watchtower' and value['plan_id']==plan and value['candidate_commit']==CANDIDATE
        and re.fullmatch('[0-9a-f]{40}',str(value['tools_commit']))
        and all(cleanup.core._hash(value[k]) for k in ('tools_manifest_sha256','installed_manifest_sha256')),
        'admin_binding_invalid')
    return value


def artifact_binding(binding):
    return {k:binding[k] for k in ('tools_commit','tools_manifest_sha256','installed_manifest_sha256')}


def current_binding(manifest):
    cleanup=base();cleanup.validate(manifest,'watchtower',manifest['plan_id']);cleanup.current_binding(manifest)
    p=cleanup.read_json(cleanup.ROLES['watchtower']['binding'])[cleanup.normal.SECTION]
    require(p['disable_file']==str(MARKER) and p['runtime_source']==str(NORMAL_ROOT)
            and p['candidate_commit']==CANDIDATE,'admin_normal_control_binding_drift')


def verify_mirror(expected_manifest_sha256):
    cleanup=base();cleanup.protected(MIRROR,directory=True)
    path=MIRROR/'ADMIN-RUNTIME-INSTALLATION.json';cleanup.protected(path);raw=path.read_bytes()
    require(sha(raw)==expected_manifest_sha256,'admin_runtime_manifest_drift')
    m=json.loads(raw)
    require(set(m)=={'role','candidate_commit','archive_sha256','source_root','file_hashes'}
        and m['role']=='watchtower-admin' and m['candidate_commit']==CANDIDATE
        and m['archive_sha256']==ARCHIVE and m['source_root']==str(MIRROR)
        and isinstance(m['file_hashes'],dict) and len(m['file_hashes'])==319,'admin_runtime_identity_drift')
    for name,expected in m['file_hashes'].items():
        require(isinstance(name,str) and not Path(name).is_absolute() and '..' not in Path(name).parts
            and Path(name).parts[0] in {'recovery','bridge'} and cleanup.core._hash(expected),'admin_runtime_file_scope')
        file=MIRROR/name;cleanup.protected(file.parent,directory=True)
        st=file.lstat()
        require(not file.is_symlink() and stat.S_ISREG(st.st_mode) and st.st_uid==0 and not st.st_mode&0o022
            and st.st_nlink==1 and st.st_size<=1000000,'admin_runtime_source_unprotected')
        require(sha(bounded_file(file,1000000))==expected,'admin_runtime_source_drift')
    return m['file_hashes']


def local_binding():
    """Current immutable loader location, not a caller-selected module path."""
    cleanup=base();source=Path(__file__);cleanup.protected(source)
    root=source.parents[1];commit=root.name
    require(re.fullmatch('[0-9a-f]{40}',commit) and root==TOOLS/commit,'admin_executor_location_drift')
    tools=cleanup.read_json(root/'TOOLS-INSTALLATION.json')
    require(tools['commit']==commit and tools['source_sha256']['recovery/argus_watchtower_admin.py']==sha(source.read_bytes()),
            'admin_executor_source_drift')
    path=MIRROR/'ADMIN-RUNTIME-INSTALLATION.json';cleanup.protected(path)
    result={'tools_commit':commit,'tools_manifest_sha256':sha((root/'TOOLS-INSTALLATION.json').read_bytes()),
            'installed_manifest_sha256':sha(path.read_bytes())}
    verify_mirror(result['installed_manifest_sha256'])
    require(Path(cleanup.__file__).resolve()==MIRROR/'recovery/argus_access_cleanup.py','admin_base_cleanup_location_drift')
    return result


def validate_execution(plan,binding=None):
    cleanup=base();actual_binding=read_binding(plan)
    require(binding is None or binding==actual_binding,'admin_original_binding_changed')
    binding=actual_binding
    require(os.geteuid()==0 and socket.gethostname()=='vps-vii-watchtower','admin_actual_role_required')
    account=pwd.getpwnam('ddk-watchtower')
    require((account.pw_uid,account.pw_gid,account.pw_dir)==(999,988,'/opt/ddk-watchtower'),'admin_account_drift')
    require(artifact_binding(binding)==local_binding(),'admin_loader_binding_drift')
    manifest=cleanup.read_json(BASE/'access'/plan/'ACCESS.json')
    cleanup.validate(manifest,'watchtower',plan)
    require(manifest['candidate_commit']==CANDIDATE
        and manifest['expires_at']-manifest['issued_at']==900
        and manifest['cleanup_source_sha256']==sha(Path(__file__).read_bytes())
        and manifest['machine_sha256']==sha(Path('/etc/machine-id').read_bytes()),'admin_source_or_machine_drift')
    current_binding(manifest)
    return manifest


def retained_result(manifest,result,now):
    cleanup=base();problems=[]
    try:
        cleanup.protected(MARKER);current_binding(manifest)
        p=cleanup.read_json(cleanup.ROLES['watchtower']['binding'])[cleanup.normal.SECTION]
        disabled=p['mode']=='disabled'
    except (OSError,ValueError,KeyError):disabled=False
    for item in manifest['new_files']:
        try:
            fd=cleanup.parent_fd(item['path'])
            try:
                try:os.stat(Path(item['path']).name,dir_fd=fd,follow_symlinks=False)
                except FileNotFoundError:cleanup.confirm_canonical_parent(item['path'],fd)
                else:problems.append('credential_present_after_retained_cleanup')
            finally:os.close(fd)
        except (OSError,ValueError):problems.append('credential_absence_unverified')
    for item in manifest['grants']:
        try:
            parent=cleanup.parent_fd(item['path'])
            try:
                fd=os.open('authorized_keys',os.O_RDONLY|os.O_NOFOLLOW,dir_fd=parent)
                try:raw=os.read(fd,1048577)
                finally:os.close(fd)
                require(len(raw)<=1048576,'admin_grant_unbounded')
                if any(sha(line)==item['line_sha256'] for line in raw.splitlines()):problems.append('grant_present_after_retained_cleanup')
                cleanup.confirm_canonical_parent(item['path'],parent)
            finally:os.close(parent)
        except (OSError,ValueError):problems.append('grant_absence_unverified')
    if not disabled:problems.append('disable_no_longer_confirmed')
    return {**result,'disabled':disabled,'credentials_revoked':not problems and result['credentials_revoked'] is True,
        'current_verification_at':now,'current_verification_problems':sorted(set(problems)),'retained_result_unchanged':True}


def execute_cleanup(plan,bootstrap_receipt,*,clock=time.time):
    cleanup=base();binding=read_binding(plan)
    require(bootstrap_receipt.get('checked') is True and bootstrap_receipt.get('role')=='watchtower'
        and bootstrap_receipt.get('candidate_commit')==CANDIDATE
        and bootstrap_receipt.get('candidate_root')==str(MIRROR)
        and all(bootstrap_receipt.get(k)==v for k,v in artifact_binding(binding).items()),'admin_verified_loader_required')
    manifest=validate_execution(plan,binding);folder=BASE/'access'/plan
    cleanup.protected(BASE/'control',directory=True);cleanup.protected(folder,directory=True)
    lock=os.open(BASE/'control/ACCESS.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    try:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);current_binding(manifest)
        result_path=folder/'CLEANUP-RESULT.json'
        if result_path.exists():
            result=cleanup.read_json(result_path)
            require(result.get('access_sha256')==cleanup.core.digest(manifest),'admin_retained_scope_drift')
            return retained_result(manifest,result,clock())
        claim={'access_sha256':cleanup.core.digest(manifest),'plan_id':plan,'role':'watchtower','claimed_at':clock()}
        cleanup.create(folder/'CLEANUP-CLAIM.json',claim)
        problems=[];disabled=False
        try:
            cleanup.protected(MARKER.parent,directory=True);current_binding(manifest)
            fd=os.open(MARKER,os.O_CREAT|os.O_WRONLY|os.O_NOFOLLOW,0o600)
            try:os.fsync(fd)
            finally:os.close(fd)
            cleanup.protected(MARKER)
            fd=os.open(MARKER.parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
            try:os.fsync(fd)
            finally:os.close(fd)
            disabled=True
        except (OSError,ValueError,KeyError):problems.append('disable_conflict')
        try:current_binding(manifest);cleanup.disable_policy(manifest)
        except (OSError,ValueError,KeyError):problems.append('policy_disable_conflict')
        for item in manifest['grants']:
            try:current_binding(manifest);cleanup.remove_new_grant(item,plan)
            except (OSError,ValueError,KeyError):problems.append('grant_revocation_conflict')
        for item in manifest['new_files']:
            try:current_binding(manifest);cleanup.remove_new_file(item)
            except (OSError,ValueError,KeyError):problems.append('credential_revocation_conflict')
        result={**claim,'completed_at':clock(),'disabled':disabled,'credentials_revoked':not problems,
            'problems':sorted(set(problems)),'candidate_commit':CANDIDATE}
        cleanup.create(result_path,result);return result
    finally:os.close(lock)


def bounded_file(path,limit):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        s=os.fstat(fd);require(stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_size<=limit,'service_file_unbounded')
        raw=os.read(fd,limit+1);require(len(raw)<=limit,'service_file_unbounded');return raw
    finally:os.close(fd)


def service_proof(request):
    """Unprivileged data inspection, never a root import of home-owned code."""
    require(os.geteuid()==999 and socket.gethostname()=='vps-vii-watchtower','service_proof_account_required')
    account=pwd.getpwuid(os.geteuid());require(account.pw_name=='ddk-watchtower' and account.pw_dir=='/opt/ddk-watchtower','service_proof_account_drift')
    require(isinstance(request,dict) and set(request)==PROOF_FIELDS and re.fullmatch('[0-9a-f]{64}',request['runtime_manifest_sha256']),
            'service_proof_request_invalid')
    expected=request['expected_source_sha256'];require(isinstance(expected,dict) and len(expected)==319,'service_proof_manifest_incomplete')
    raw=bounded_file(NORMAL_ROOT/'INSTALLATION.json',100000)
    require(sha(raw)==request['runtime_manifest_sha256'],'service_runtime_manifest_changed');manifest=json.loads(raw)
    require(manifest.get('candidate_commit')==CANDIDATE and manifest.get('archive_sha256')==ARCHIVE
        and manifest.get('role')=='watchtower','service_runtime_identity_changed')
    actual=manifest.get('source_sha256',{})
    require({k:v for k,v in actual.items() if k not in {'DISABLED','OBSERVATION_DISABLED','PAUSE_REPAIRS'}}==expected,
            'service_runtime_source_manifest_changed')
    for name,value in expected.items():
        require(isinstance(name,str) and not Path(name).is_absolute() and '..' not in Path(name).parts
            and Path(name).parts[0] in {'recovery','bridge'} and re.fullmatch('[0-9a-f]{64}',value),'service_source_scope')
        require(sha(bounded_file(NORMAL_ROOT/name,1000000))==value,'service_runtime_source_changed')
    for name in ('DISABLED','OBSERVATION_DISABLED','PAUSE_REPAIRS'):
        require(bounded_file(NORMAL_ROOT/name,128)==b'','service_stop_marker_changed')
    relay=json.loads(bounded_file(NORMAL_ROOT/'transport-relay.json',4096))
    require(relay=={'mode':'disabled','policy_status':'PROPOSED','approval':False,'role':'relay','expected_hostname':'vps-vii-watchtower'},
            'service_relay_not_disabled')
    require(os.access(MARKER.parent,os.X_OK) and not MARKER.is_symlink()
        and stat.S_ISREG(MARKER.lstat().st_mode),'service_root_control_unavailable')
    with sqlite3.connect('file:'+str(DATABASE)+'?mode=ro',uri=True,timeout=2) as db:
        db.execute('PRAGMA query_only=ON');db.execute('BEGIN')
        state=db.execute("SELECT state,changed_at FROM operational_state WHERE scope='blue_moon:argus-ser5'").fetchone()
        require(state==(request['operational_state'],request['operational_state_changed_at']),'service_operational_drift')
        counts={n:db.execute('SELECT COUNT(*) FROM '+n).fetchone()[0] for n in
            ('argus_normal_state','argus_normal_reports','argus_normal_audit','argus_normal_history','argus_normal_closures')}
        require(all(v==0 for v in counts.values()),'service_normal_history_present')
        require(db.execute("SELECT COUNT(*) FROM blue_field_reports WHERE system_id='argus-ser5'").fetchone()[0]==0,'service_prior_report_present')
        db.rollback()
    require(sha(bounded_file(NORMAL_ROOT/'INSTALLATION.json',100000))==request['runtime_manifest_sha256'],'service_runtime_manifest_changed')
    return {'verified':True,'account_uid':999,'normal_runtime_manifest_sha256':request['runtime_manifest_sha256'],
        'runtime_sources_sha256':digest(expected),'runtime_sources_verified':319,'operational_state':state[0],
        'operational_state_changed_at':state[1],'normal_history_empty':True,'relay_disabled':True,'stop_markers_present':True,
        'root_control_traversable':True,'root_stop_marker_present':True}


def run_service_proof(request):
    cleanup=base();source=Path(__file__);cleanup.protected(source)
    from recovery.argus_normal_transport import bounded_report_run
    argv=['/usr/sbin/runuser','-u','ddk-watchtower','--','/usr/bin/env','-i','PATH=/usr/bin:/bin','LANG=C','LC_ALL=C',
          '/usr/bin/python3','-E','-s','-B',str(source),'--service-proof']
    result=bounded_report_run(argv,input=json.dumps(request,separators=(',',':')).encode(),timeout=8,output_limit=4096)
    require(result.returncode==0,'admin_unprivileged_proof_failed')
    value=json.loads(result.stdout)
    expected={'verified':True,'account_uid':999,'normal_runtime_manifest_sha256':request['runtime_manifest_sha256'],
        'runtime_sources_sha256':digest(request['expected_source_sha256']),'runtime_sources_verified':319,
        'operational_state':request['operational_state'],'operational_state_changed_at':request['operational_state_changed_at'],
        'normal_history_empty':True,'relay_disabled':True,'stop_markers_present':True,
        'root_control_traversable':True,'root_stop_marker_present':True}
    require(value==expected,'admin_unprivileged_proof_incomplete');return value


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--service-proof',action='store_true',required=True);parser.parse_args()
    require(os.geteuid()==999,'service_proof_account_required')
    import resource
    resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456));resource.setrlimit(resource.RLIMIT_CPU,(4,4))
    raw=sys.stdin.buffer.read(65537);require(len(raw)<=65536,'service_proof_input_unbounded')
    print(json.dumps(service_proof(json.loads(raw)),sort_keys=True));return 0


if __name__=='__main__':
    try:raise SystemExit(main())
    except Exception:
        print('{"verified":false,"reason":"service_read_only_proof_failed"}');raise SystemExit(2)
