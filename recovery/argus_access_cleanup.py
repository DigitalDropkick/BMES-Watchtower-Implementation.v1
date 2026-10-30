"""Prepared per-role revocation of ONLY a new finite Argus report grant.

No watchdog installer or live provisioning. Root-owned ACCESS metadata records
absence-before and exact hashes; secrets are never returned. Installation and
every future normal-scope rebind must hold the same root control lock. Stale
cleanup cannot disable a newer observation. This is not Sentry repair cleanup.
"""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import pwd
import re
import stat
import time

from . import boot_inventory as core
from .maintenance_cleanup import revoke_line
from .staged import argus_normal_guard as normal

BASE = Path('/var/lib/bmes-argus-observation')
ROLES = {
    'argus': {'account': ('bmesecurity',1000,'/home/bmesecurity'),
        'binding': '/var/lib/bmes-argus-observation/startup-config.json',
        'marker': '/var/lib/bmes-argus-observation/control/OBSERVATION_DISABLED',
        'files': ('/home/bmesecurity/argus-normal-observation/ssh/report_ed25519',
                  '/home/bmesecurity/argus-normal-observation/ssh/report_ed25519.pub',
                  '/home/bmesecurity/argus-normal-observation/report-hmac.key'), 'grant': None},
    'watchtower': {'account': ('ddk-watchtower',999,'/opt/ddk-watchtower'),
        'binding': '/etc/ddk-watchtower/blue-field-policy.json',
        'marker': '/opt/ddk-watchtower/argus-normal-observation/OBSERVATION_DISABLED',
        'files': ('/etc/ddk-watchtower/field-reporter-secrets/argus-ser5',),
        'grant': '/home/astro/.ssh/authorized_keys'},
}
DEFAULT_MANIFEST = {'schema_version':1,'mode':'disabled','policy_status':'PROPOSED','approval':False,
    'system':'argus-ser5','role':None,'plan_id':None,'candidate_commit':None,
    'issued_at':None,'expires_at':None,'collector_sha256':None,'machine_sha256':None,'cleanup_source_sha256':None,
    'new_files':[],'grants':[]}


def require(ok, reason):
    if not ok: raise ValueError(reason)


def protected(path, *, directory=False):
    path=Path(path)
    for parent in path.parents:
        st=parent.lstat()
        require(not parent.is_symlink() and stat.S_ISDIR(st.st_mode) and st.st_uid==0
                and not st.st_mode & 0o022, 'cleanup_parent_unprotected')
    st=path.lstat()
    require(not path.is_symlink() and st.st_uid==0 and not st.st_mode & 0o022
            and (stat.S_ISDIR(st.st_mode) if directory else stat.S_ISREG(st.st_mode)), 'cleanup_file_unprotected')
    if not directory:require(st.st_nlink==1 and st.st_size<=65536, 'cleanup_file_unbounded')


def read_json(path):
    protected(path)
    return json.loads(Path(path).read_bytes())


def create(path, value):
    fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as stream:
        stream.write((json.dumps(value,sort_keys=True,allow_nan=False)+'\n').encode())
        stream.flush();os.fsync(stream.fileno())
    fd=os.open(Path(path).parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)


def validate(manifest, role, plan):
    require(isinstance(manifest,dict) and set(manifest)==set(DEFAULT_MANIFEST)
            and manifest['schema_version']==1 and manifest['mode']=='revoke'
            and manifest['policy_status']=='APPROVED' and manifest['approval'] is True
            and manifest['system']=='argus-ser5' and manifest['role']==role
            and manifest['plan_id']==plan and core._uuid(plan), 'cleanup_scope_invalid')
    require(re.fullmatch('[0-9a-f]{40}',str(manifest['candidate_commit']))
            and core._hash(manifest['collector_sha256']) and core._hash(manifest['machine_sha256'])
            and core._hash(manifest['cleanup_source_sha256'])
            and core._number(manifest['issued_at']) and core._number(manifest['expires_at'])
            and 0<manifest['issued_at']<manifest['expires_at']<=manifest['issued_at']+1800,
            'cleanup_binding_invalid')
    files=manifest['new_files'];grants=manifest['grants'];spec=ROLES[role]
    require(isinstance(files,list) and len(files)==len(spec['files'])
            and {i.get('path') for i in files if isinstance(i,dict)}==set(spec['files'])
            and all(set(i)=={'path','sha256','absent_before'} and core._hash(i['sha256'])
                    and i['absent_before'] is True for i in files), 'cleanup_file_scope_invalid')
    require(isinstance(grants,list) and len(grants)==(1 if spec['grant'] else 0), 'cleanup_grant_scope_invalid')
    if grants:
        grant=grants[0]
        require(set(grant)=={'path','line_sha256','absent_before'} and grant['path']==spec['grant']
                and core._hash(grant['line_sha256']) and grant['absent_before'] is True,
                'cleanup_grant_scope_invalid')


def current_binding(manifest):
    role=manifest['role'];config=read_json(ROLES[role]['binding'])
    p=config['normal_policy'] if role=='argus' else config[normal.SECTION]
    require(p['system']=='argus-ser5' and p['observation_deployment_id']==manifest['plan_id']
            and p['candidate_commit']==manifest['candidate_commit']
            and p['observation_issued_at']==manifest['issued_at']
            and p['observation_expires_at']==manifest['expires_at']
            and p['collector_sha256']==manifest['collector_sha256'], 'cleanup_current_scope_drift')



def disable_policy(manifest):
    path=Path(ROLES[manifest['role']]['binding'])
    protected(path);raw=path.read_bytes();value=json.loads(raw)
    current_binding(manifest)
    if manifest['role']=='argus':value['mode']='disabled'
    else:value[normal.SECTION]['mode']='disabled'
    pending=path.with_name(path.name+'.argus-cleanup-'+manifest['plan_id'])
    st=path.stat()
    fd=os.open(pending,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,stat.S_IMODE(st.st_mode))
    try:
        with os.fdopen(fd,'wb') as stream:
            stream.write((json.dumps(value,sort_keys=True,indent=2)+'\n').encode())
            stream.flush();os.fsync(stream.fileno())
        os.chown(pending,st.st_uid,st.st_gid)
        if path.read_bytes()!=raw:
            pending.unlink();raise ValueError('cleanup_policy_changed_concurrently')
        os.replace(pending,path)
        directory=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        try:os.fsync(directory)
        finally:os.close(directory)
    except BaseException:
        # Retain an unexpected pending file for operator inspection. Never
        # overwrite a newer policy or delete an unverified existing file.
        raise


def parent_fd(path):
    """Pin every component without symlink traversal; return exact parent FD."""
    path=Path(path);require(path.is_absolute() and '..' not in path.parts,'cleanup_path_invalid')
    fd=os.open('/',os.O_RDONLY|os.O_DIRECTORY)
    try:
        for part in path.parent.parts[1:]:
            following=os.open(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=fd)
            os.close(fd);fd=following
        return fd
    except BaseException:
        os.close(fd);raise


def confirm_canonical_parent(path, held):
    current=parent_fd(path)
    try:
        before,after=os.fstat(held),os.fstat(current)
        require((before.st_dev,before.st_ino)==(after.st_dev,after.st_ino),'credential_parent_replaced')
    finally:os.close(current)


def protected_credential_parent(directory):
    parent=os.fstat(directory)
    require(parent.st_uid==0 and not parent.st_mode&0o022,'credential_parent_unprotected')


def remove_new_file(item):
    path=Path(item['path']);directory=parent_fd(path)
    try:
        protected_credential_parent(directory)
        try:fd=os.open(path.name,os.O_RDONLY|os.O_NOFOLLOW,dir_fd=directory)
        except FileNotFoundError:
            confirm_canonical_parent(path,directory);return
        try:
            st=os.fstat(fd)
            require(stat.S_ISREG(st.st_mode) and st.st_nlink==1 and st.st_size<=16384,
                    'credential_type_or_size_changed')
            raw=os.read(fd,16385)
            require(hashlib.sha256(raw).hexdigest()==item['sha256'],'credential_hash_changed')
            current=os.stat(path.name,dir_fd=directory,follow_symlinks=False)
            require((current.st_dev,current.st_ino,current.st_size,current.st_mtime_ns)==
                    (st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns),'credential_changed_during_read')
            os.unlink(path.name,dir_fd=directory);os.fsync(directory)
            confirm_canonical_parent(path,directory)
            try:os.stat(path.name,dir_fd=directory,follow_symlinks=False)
            except FileNotFoundError:pass
            else:raise ValueError('credential_reappeared')
        finally:os.close(fd)
    finally:os.close(directory)


def remove_new_grant(item, plan):
    directory=parent_fd(item['path'])
    try:
        # revoke_line compares the entire file before atomic replacement and
        # preserves every unrelated line. The pinned FD prevents ancestor swaps.
        fixed='/proc/self/fd/'+str(directory)+'/authorized_keys'
        fd=os.open('authorized_keys',os.O_RDONLY|os.O_NOFOLLOW,dir_fd=directory)
        try:
            st=os.fstat(fd)
            require(stat.S_ISREG(st.st_mode) and st.st_nlink==1 and st.st_size<=1048576,'grant_file_unbounded')
            raw=os.read(fd,1048577)
        finally:os.close(fd)
        matches=[line.rstrip(b'\r\n') for line in raw.splitlines(keepends=True)
                 if hashlib.sha256(line.rstrip(b'\r\n')).hexdigest()==item['line_sha256']]
        require(len(matches)<=1,'duplicate_new_grant')
        if matches:
            prefix=b'restrict,from="100.69.40.117",command="/usr/local/libexec/bmes-argus-recording-report-v1" ssh-ed25519 '
            expected=re.escape(prefix)+rb'[A-Za-z0-9+/=]+ bmes-argus-observation:'+re.escape(plan.encode())
            require(re.fullmatch(expected,matches[0]) is not None,'grant_not_new_argus_scope')
        problem=revoke_line(fixed,item['line_sha256'])
        require(problem is None,'scoped_grant_revocation_conflict')
        confirm_canonical_parent(item['path'],directory)
        remaining=Path(fixed).read_bytes()
        require(len(remaining)<=1048576 and not any(hashlib.sha256(line).hexdigest()==item['line_sha256']
                for line in remaining.splitlines()),'grant_still_present')
        os.fsync(directory)
    finally:os.close(directory)



def verify_retained_result(manifest,result,now):
    """No repeated mutation: a retained receipt is not current absence proof."""
    problems=[];spec=ROLES[manifest['role']]
    marker=Path(spec['marker'])
    disabled=marker.is_file() and not marker.is_symlink()
    try:
        current_binding(manifest);config=read_json(spec['binding'])
        mode=config.get('mode') if manifest['role']=='argus' else config[normal.SECTION].get('mode')
        disabled=disabled and mode=='disabled'
    except (OSError,ValueError,KeyError):disabled=False
    for item in manifest['new_files']:
        try:
            fd=parent_fd(item['path'])
            try:
                try:os.stat(Path(item['path']).name,dir_fd=fd,follow_symlinks=False)
                except FileNotFoundError:confirm_canonical_parent(item['path'],fd)
                else:problems.append('credential_present_after_retained_cleanup')
            finally:os.close(fd)
        except (OSError,ValueError):problems.append('credential_absence_unverified')
    for item in manifest['grants']:
        try:
            fd=parent_fd(item['path'])
            try:
                stream=os.open('authorized_keys',os.O_RDONLY|os.O_NOFOLLOW,dir_fd=fd)
                try:raw=os.read(stream,1048577)
                finally:os.close(stream)
                require(len(raw)<=1048576,'grant_unbounded')
                if any(hashlib.sha256(line).hexdigest()==item['line_sha256'] for line in raw.splitlines()):
                    problems.append('grant_present_after_retained_cleanup')
                confirm_canonical_parent(item['path'],fd)
            finally:os.close(fd)
        except (OSError,ValueError):problems.append('grant_absence_unverified')
    if not disabled:problems.append('disable_no_longer_confirmed')
    return {**result,'disabled':disabled,'credentials_revoked':not problems and result['credentials_revoked'] is True,
            'current_verification_at':now,'current_verification_problems':sorted(set(problems)),
            'retained_result_unchanged':True}


def cleanup(role,plan,*,clock=time.time):
    require(role in ROLES and core._uuid(plan),'cleanup_identity_invalid')
    folder=BASE/'access'/plan
    manifest=read_json(folder/'ACCESS.json')
    if manifest.get('mode')=='disabled':return {'disabled':True,'credentials_revoked':False,'reason':'cleanup_not_armed'}
    validate(manifest,role,plan)
    protected(BASE/'control',directory=True);protected(folder,directory=True)
    lockfd=os.open(BASE/'control/ACCESS.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    try:
        fcntl.flock(lockfd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        current_binding(manifest) # No marker or credential mutation before this.
        result_path=folder/'CLEANUP-RESULT.json'
        if result_path.exists():
            result=read_json(result_path)
            require(result.get('access_sha256')==core.digest(manifest),'cleanup_result_binding_changed')
            return verify_retained_result(manifest,result,clock())
        claim={'access_sha256':core.digest(manifest),'plan_id':plan,'role':role,'claimed_at':clock()}
        create(folder/'CLEANUP-CLAIM.json',claim) # A crash leaves a consumed unknown claim.
        problems=[];disabled=False
        marker=Path(ROLES[role]['marker'])
        try:
            protected(marker.parent,directory=True);current_binding(manifest)
            fd=os.open(marker,os.O_CREAT|os.O_WRONLY|os.O_NOFOLLOW,0o600)
            try:os.fsync(fd)
            finally:os.close(fd)
            disabled=True
        except (ValueError,OSError,KeyError):problems.append('disable_conflict')
        try:disable_policy(manifest)
        except (ValueError,OSError,KeyError):problems.append('policy_disable_conflict')
        for item in manifest['grants']:
            try:current_binding(manifest);remove_new_grant(item,plan)
            except (ValueError,OSError,KeyError):problems.append('grant_revocation_conflict')
        for item in manifest['new_files']:
            try:current_binding(manifest);remove_new_file(item)
            except (ValueError,OSError,KeyError):problems.append('credential_revocation_conflict')
        result={**claim,'completed_at':clock(),'disabled':disabled,'credentials_revoked':not problems,
                'problems':sorted(set(problems)),'candidate_commit':manifest['candidate_commit']}
        create(result_path,result)
        return result
    finally:os.close(lockfd)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--role',choices=ROLES,required=True);parser.add_argument('--plan-id',required=True)
    parser.add_argument('--execute-scoped-cleanup',action='store_true',required=True)
    args=parser.parse_args()
    require(os.geteuid()==0 and core._uuid(args.plan_id),'approved_root_cleanup_only')
    manifest=read_json(BASE/'access'/args.plan_id/'ACCESS.json')
    source=Path(__file__)
    protected(source)
    require(hashlib.sha256(source.read_bytes()).hexdigest()==manifest.get('cleanup_source_sha256'), 'cleanup_source_drift')
    expected=(Path('/opt/bmes-argus-observation/candidates')/manifest['candidate_commit']/'recovery/argus_access_cleanup.py'
              if args.role=='argus' else Path('/opt/ddk-watchtower/argus-normal-observation/recovery/argus_access_cleanup.py'))
    require(source.resolve()==expected,'cleanup_source_location_drift')
    account=pwd.getpwnam(ROLES[args.role]['account'][0])
    require((account.pw_name,account.pw_uid,account.pw_dir)==ROLES[args.role]['account'], 'cleanup_actual_account_drift')
    machine=hashlib.sha256(Path('/etc/machine-id').read_bytes()).hexdigest()
    require(machine==manifest.get('machine_sha256'),'cleanup_actual_machine_drift')
    result=cleanup(args.role,args.plan_id)
    print(json.dumps(result,sort_keys=True));return 0 if result.get('credentials_revoked') else 2


if __name__=='__main__':raise SystemExit(main())
