"""Source-only Watchtower prepare stage for one finite Argus observation.

The private key/HMAC bundle is accepted only through bounded stdin or an in-memory
caller. This stage never enables normal evidence or relay transport. ACCESS and
disabled policy precede an independently armed cleanup timer; canonical secrets
and the one forced grant are created only after that timer is verified.
"""
import argparse
import base64
import copy
import datetime as dt
import fcntl
import hashlib
import json
import os
from pathlib import Path
import pwd
import re
import socket
import signal
import sqlite3
import stat
import subprocess
import sys
import time
import uuid

from . import argus_access_cleanup as cleanup
from . import argus_baseline_recording as recording
from . import argus_normal_transport as transport
from .deploy import argus_window_artifacts as artifacts
from .staged import argus_normal_guard as normal

ROOT=Path('/opt/ddk-watchtower/argus-normal-observation')
BASE=Path('/var/lib/bmes-argus-observation')
POLICY=Path('/etc/ddk-watchtower/blue-field-policy.json')
SECRET=Path('/etc/ddk-watchtower/field-reporter-secrets/argus-ser5')
AUTHORIZED=Path('/home/astro/.ssh/authorized_keys')
DATABASE=Path('/opt/ddk-watchtower/data/watchtower.db')
UNIT_ROOT=Path('/etc/systemd/system')
MACHINE_ID=Path('/etc/machine-id')
WRAPPER_ROOT=Path('/usr/local/libexec')
BUNDLE_FIELDS={'schema_version','system','plan_id','candidate_commit','issued_at','expires_at',
               'collector_sha256','normal_policy','source_sha256','public_key','hmac_key_hex'}
PLAN_FIELDS={'schema_version','mode','policy_status','approval','system','plan_id','candidate_commit',
             'machine_sha256','expected_before'}
DEFAULT_PLAN={'schema_version':1,'mode':'disabled','policy_status':'PROPOSED','approval':False,
              'system':'argus-ser5','plan_id':None,'candidate_commit':artifacts.CANDIDATE,
              'machine_sha256':None,'expected_before':None}


def require(ok,reason):
    if not ok:raise ValueError(reason)


def sha(raw):return hashlib.sha256(raw).hexdigest()


def checked_bundle(bundle,plan,now):
    require(isinstance(plan,dict) and set(plan)==PLAN_FIELDS and plan['schema_version']==1
            and plan['mode']=='prepare' and plan['policy_status']=='APPROVED' and plan['approval'] is True,
            'provision_plan_not_approved')
    require(isinstance(bundle,dict) and set(bundle)==BUNDLE_FIELDS and bundle['schema_version']==1
            and bundle['system']==plan['system']=='argus-ser5' and normal.core._uuid(bundle['plan_id'])
            and bundle['plan_id']==plan['plan_id']
            and bundle['candidate_commit']==plan['candidate_commit']==artifacts.CANDIDATE,
            'provision_scope_mismatch')
    require(normal.core._number(bundle['issued_at']) and normal.core._number(bundle['expires_at'])
            and bundle['expires_at']-bundle['issued_at']==900
            and bundle['issued_at']<=now<bundle['expires_at']-650,'provision_immutable_window_or_headroom')
    require(normal.core._hash(plan['machine_sha256']) and isinstance(plan['expected_before'],dict)
            and set(plan['expected_before'])=={'policy_sha256','authorized_keys_sha256'}
            and all(normal.core._hash(v) for v in plan['expected_before'].values()),'provision_expected_state_missing')
    p=bundle['normal_policy'];normal.capture._policy(p)
    require(set(p)==set(normal.DEFAULT_POLICY) and p['mode']=='observe'
            and p['candidate_commit']==artifacts.CANDIDATE and p['runtime_source']==str(ROOT)
            and p['disable_file']==str(ROOT/'OBSERVATION_DISABLED')
            and p['observation_deployment_id']==bundle['plan_id']
            and p['observation_issued_at']==bundle['issued_at'] and p['observation_expires_at']==bundle['expires_at']
            and p['collector_sha256']==bundle['collector_sha256']==normal.core.digest(bundle['source_sha256'])
            and (p['min_devices'],p['startup_capture_window_seconds'],p['qualification_delay_seconds'],
                 p['report_fresh_seconds'],p['media_fresh_seconds'],p['minimum_free_percent'])==(4,120,300,180,1200,10),
            'provision_normal_binding_mismatch')
    require(isinstance(bundle['source_sha256'],dict)
            and set(bundle['source_sha256'])==set(recording.SOURCE_MODULES)|set(recording.OPTIONAL_SHARED_MODULES),
            'provision_manifest_incomplete')
    public=bundle['public_key'];secret=bundle['hmac_key_hex']
    require(isinstance(public,str) and re.fullmatch(r'ssh-ed25519 [A-Za-z0-9+/=]+ bmes-argus-observation:'+re.escape(bundle['plan_id']),public),
            'provision_public_key_scope')
    raw=base64.b64decode(public.split()[1],validate=True)
    require(len(raw)==51 and raw[:19]==b'\x00\x00\x00\x0bssh-ed25519\x00\x00\x00\x20','provision_public_key_format')
    require(isinstance(secret,str) and re.fullmatch('[0-9a-f]{64}',secret),'provision_hmac_format')
    return p


def unit_name(plan):return 'bmes-argus-access-cleanup-'+uuid.UUID(plan).hex[:12]


def sync_parent(path):
    fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)


def atomic(path,raw,expected):
    require(sha(path.read_bytes())==expected,'provision_file_changed')
    st=path.stat();pending=path.with_name(path.name+'.argus-provision-pending')
    fd=os.open(pending,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,stat.S_IMODE(st.st_mode))
    with os.fdopen(fd,'wb') as stream:
        os.fchown(stream.fileno(),st.st_uid,st.st_gid)
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    require(sha(path.read_bytes())==expected,'provision_concurrent_file_change')
    os.replace(pending,path)
    sync_parent(path)


class Local:
    def preflight(self,bundle,plan):
        require(os.geteuid()==0 and socket.gethostname()=='vps-vii-watchtower','provision_wrong_host')
        account=pwd.getpwnam('ddk-watchtower')
        require((account.pw_uid,account.pw_gid,account.pw_dir)==(999,988,'/opt/ddk-watchtower'),'provision_account_drift')
        require(sha(MACHINE_ID.read_bytes())==plan['machine_sha256'],'provision_machine_drift')
        for path in (ROOT,POLICY.parent,SECRET.parent,BASE/'control',BASE/'access'):
            cleanup.protected(path,directory=True)
        require(all((ROOT/p).is_file() and not (ROOT/p).is_symlink() for p in ('DISABLED','OBSERVATION_DISABLED','PAUSE_REPAIRS')),
                'provision_stop_markers_missing')
        require(cleanup.read_json(ROOT/'transport-relay.json')=={**transport.DEFAULT_POLICY,
                    'role':'relay','expected_hostname':'vps-vii-watchtower'},'provision_relay_not_exact_disabled_policy')
        for name,digest in bundle['source_sha256'].items():
            path=ROOT/'recovery'/(name+'.py');cleanup.protected(path)
            require(sha(path.read_bytes())==digest,'provision_installed_source_drift')
        installation=cleanup.read_json(ROOT/'INSTALLATION.json')
        require(installation['candidate_commit']==artifacts.CANDIDATE,'provision_installed_candidate_drift')
        for name,content in [('bmes-argus-recording-report-v1',artifacts.WRAPPER),('bmes-argus-relay-root',artifacts.RELAY)]:
            path=WRAPPER_ROOT/name;cleanup.protected(path)
            require(path.read_bytes()==content.encode(),'provision_reviewed_wrapper_missing')
        cleanup.protected(POLICY)
        require(sha(POLICY.read_bytes())==plan['expected_before']['policy_sha256'],'provision_policy_drift')
        require(not SECRET.exists() and not SECRET.is_symlink(),'provision_secret_exists')
        parent=cleanup.parent_fd(AUTHORIZED)
        try:
            st=AUTHORIZED.lstat();require(stat.S_ISREG(st.st_mode) and not AUTHORIZED.is_symlink() and st.st_nlink==1,'provision_authorized_keys_unprotected')
            raw=AUTHORIZED.read_bytes();require(len(raw)<=1048576 and sha(raw)==plan['expected_before']['authorized_keys_sha256'],'provision_authorized_keys_drift')
            require(bundle['public_key'].split()[1].encode() not in raw,'provision_key_already_registered')
            cleanup.confirm_canonical_parent(AUTHORIZED,parent)
        finally:os.close(parent)
        policy=json.loads(POLICY.read_bytes())
        require(policy.get(normal.SECTION,{}).get('mode')=='disabled'
                and policy[normal.SECTION].get('observation_deployment_id') is None
                and policy[normal.SECTION].get('observation_issued_at') is None
                and policy[normal.SECTION].get('observation_expires_at') is None,'provision_normal_policy_active_or_reserved')
        for suffix in ('service','timer'):
            path=UNIT_ROOT/(unit_name(bundle['plan_id'])+'.'+suffix)
            require(not path.exists() and not path.is_symlink(),'provision_cleanup_unit_already_present')
            loaded=self.command(['/usr/bin/systemctl','show',path.name,'-p','LoadState','--value']).stdout.strip()
            require(loaded=='not-found','provision_cleanup_unit_already_loaded')
        with sqlite3.connect('file:'+str(DATABASE)+'?mode=ro',uri=True) as db:
            db.execute('PRAGMA query_only=ON');db.execute('BEGIN')
            require(normal.operational(db)==(bundle['normal_policy']['operational_state'],bundle['normal_policy']['operational_state_changed_at']),
                    'provision_operational_drift')
            for name in ('argus_normal_state','argus_normal_reports','argus_normal_closures'):
                require(db.execute('SELECT COUNT(*) FROM '+name).fetchone()[0]==0,'provision_previous_normal_history_present')
        return policy

    def arm(self,bundle,access):
        cleanup.protected(UNIT_ROOT,directory=True)
        generated=artifacts.artifacts(bundle['plan_id'],bundle['issued_at'],bundle['expires_at']);unit=unit_name(bundle['plan_id']);hashes={}
        for suffix in ('service','timer'):
            path=UNIT_ROOT/(unit+'.'+suffix);content=generated['watchtower/'+path.name].encode()
            fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o644)
            with os.fdopen(fd,'wb') as f:f.write(content);f.flush();os.fsync(f.fileno())
            sync_parent(path)
            hashes[path.name]=sha(content)
        self.command(['/usr/bin/systemctl','daemon-reload'])
        self.command(['/usr/bin/systemctl','enable','--now',unit+'.timer'])
        return artifacts.observe_watchdog('watchtower',bundle['plan_id'],bundle['issued_at'],
            bundle['expires_at'],normal.core.digest(access))

    @staticmethod
    def command(argv):return subprocess.run(argv,check=True,capture_output=True,text=True,timeout=8,
                                             env={'PATH':'/usr/bin:/bin','LANG':'C','LC_ALL':'C','TZ':'UTC'})

    def secret(self,raw):
        fd=os.open(SECRET,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o640)
        with os.fdopen(fd,'wb')as f:
            os.fchown(f.fileno(),0,988)
            f.write(raw);f.flush();os.fsync(f.fileno())
        sync_parent(SECRET)

    def grant(self,line,expected):
        parent=cleanup.parent_fd(AUTHORIZED)
        try:
            current=AUTHORIZED.read_bytes();require(sha(current)==expected,'provision_grant_drift')
            require(not current or current.endswith(b'\n'),'provision_grant_file_missing_newline')
            atomic(AUTHORIZED,current+line,expected)
            cleanup.confirm_canonical_parent(AUTHORIZED,parent)
        finally:os.close(parent)


def prepare(bundle,plan,*,host=None,clock=time.time):
    if not isinstance(plan,dict) or plan.get('mode')=='disabled':return {'disabled':True,'prepared':False}
    p=checked_bundle(bundle,plan,clock());host=host or Local()
    cleanup.protected(BASE/'control',directory=True)
    lock=os.open(BASE/'control/ACCESS.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    try:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        previous=host.preflight(bundle,plan)
        folder=BASE/'access'/bundle['plan_id'];folder.mkdir(mode=0o700)
        sync_parent(folder)
        cleanup.create(folder/'PROVISION-CLAIM.json',{'schema_version':1,'plan_id':bundle['plan_id'],
            'candidate_commit':bundle['candidate_commit'],'issued_at':bundle['issued_at'],'expires_at':bundle['expires_at'],
            'normal_policy_sha256':normal.core.digest(p),'claimed_at':clock()})
        secret=(bundle['hmac_key_hex']+'\n').encode();public=(bundle['public_key']+'\n').encode()
        line=b'restrict,from="100.69.40.117",command="/usr/local/libexec/bmes-argus-recording-report-v1" '+public
        access={**cleanup.DEFAULT_MANIFEST,'mode':'revoke','policy_status':'APPROVED','approval':True,
            'role':'watchtower','plan_id':bundle['plan_id'],'candidate_commit':bundle['candidate_commit'],
            'issued_at':bundle['issued_at'],'expires_at':bundle['expires_at'],'collector_sha256':bundle['collector_sha256'],
            'machine_sha256':plan['machine_sha256'],'cleanup_source_sha256':sha((ROOT/'recovery/argus_access_cleanup.py').read_bytes()),
            'new_files':[{'path':str(SECRET),'sha256':sha(secret),'absent_before':True}],
            'grants':[{'path':str(AUTHORIZED),'line_sha256':sha(line.rstrip(b'\n')),'absent_before':True}]}
        try:
            cleanup.create(folder/'ACCESS.json',access)
            disabled={**p,'mode':'disabled'}
            atomic(POLICY,(json.dumps({**previous,normal.SECTION:disabled},sort_keys=True,indent=2)+'\n').encode(),plan['expected_before']['policy_sha256'])
            arm=host.arm(bundle,access)
            require(isinstance(arm,dict) and arm.get('armed') is True and arm.get('role')=='watchtower'
                    and arm.get('plan_id')==bundle['plan_id'] and arm.get('candidate_commit')==bundle['candidate_commit']
                    and arm.get('actual_access_verified') is True and arm.get('actual_current_binding_verified') is True
                    and arm.get('access_sha256')==normal.core.digest(access)
                    and arm.get('issued_at')==bundle['issued_at'] and arm.get('expires_at')==bundle['expires_at']
                    and arm.get('cleanup_due_at')==bundle['expires_at']-30
                    and normal.core._number(arm.get('observed_at')) and 0<=clock()-arm['observed_at']<=5,
                    'provision_cleanup_arm_evidence_invalid')
            cleanup.create(folder/'WATCHDOG-ARM.json',arm)
            require(clock()<bundle['expires_at']-650,'provision_deadline_headroom_lost')
            host.secret(secret);host.grant(line,plan['expected_before']['authorized_keys_sha256'])
            result={'prepared':True,'plan_id':bundle['plan_id'],'normal_policy_sha256':normal.core.digest(p),
                    'hmac_sha256':sha(secret),'public_key_sha256':sha(public),'observation_enabled':False,
                    'relay_enabled':False,'cleanup_armed':True,'access_sha256':normal.core.digest(access)}
            cleanup.create(folder/'PREPARED.json',result)
            return result
        except Exception:
            cleanup.create(folder/'PROVISION-UNKNOWN.json',{'plan_id':bundle['plan_id'],'outcome':'unknown',
                'reason':'provisioning_incomplete_no_retry','observation_enabled':False,'cleanup_required':True})
            return {'prepared':False,'plan_id':bundle['plan_id'],'outcome':'unknown','reason':'provisioning_incomplete_no_retry'}
    finally:os.close(lock)


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--plan',type=Path,required=True)
    parser.add_argument('--execute-approved-prepare',action='store_true',required=True);args=parser.parse_args()
    require(os.geteuid()==0,'root_provisioning_only');plan=cleanup.read_json(args.plan)
    if plan.get('mode')=='disabled':print('{"disabled":true,"prepared":false}');return 0
    raw=transport.read_active_input(sys.stdin.buffer,timeout=5)
    require(len(raw)<=65536,'private_bundle_too_large')
    bundle=transport.decode(raw)
    require(not signal.getitimer(signal.ITIMER_REAL)[0],'provision_deadline_already_armed')
    def expired(*_):raise TimeoutError('provision_independent_timeout')
    previous=signal.signal(signal.SIGALRM,expired);signal.setitimer(signal.ITIMER_REAL,60)
    try:result=prepare(bundle,plan)
    finally:
        signal.setitimer(signal.ITIMER_REAL,0);signal.signal(signal.SIGALRM,previous)
    print(json.dumps(result,sort_keys=True));return 0 if result.get('prepared') else 2


if __name__=='__main__':
    try:raise SystemExit(main())
    except Exception:
        print('{"prepared":false,"outcome":"unverified","reason":"provisioning_preflight_failed"}')
        raise SystemExit(2)
