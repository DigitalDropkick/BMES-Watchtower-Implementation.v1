"""Prepared Argus-only finite report credentials. No activation or provider keys.

The required handoff callable is a private in-memory transport to the separately
approved Watchtower provisioner. Never serialize its input into logs or stdout.
"""
import copy
import fcntl
import hashlib
import json
import os
from pathlib import Path
import pwd
import socket
import signal
import stat
import time

from . import argus_access_cleanup as cleanup
from . import argus_startup_runtime as runtime
from . import boot_inventory as core
from .deploy import argus_window_artifacts as watchdog

CALLBACK_SECONDS = 10
CANDIDATE = '73d0c5351480875b44b8f9ebbb908c8da29a9cdd'
BASE = Path('/var/lib/bmes-argus-observation')
SENDER = Path('/home/bmesecurity/argus-normal-observation')
DEFAULT_REQUEST = {'schema_version':1,'mode':'disabled','policy_status':'PROPOSED','approval':False,
    'system':'argus-ser5','candidate_commit':CANDIDATE,'plan_id':None,'issued_at':None,'expires_at':None,
    'machine_sha256':None,'boot_id':None,'source_sha256':None,'cleanup_source_sha256':None,
    'helper_source_sha256':None,'watchdog_source_sha256':None,'expected_before':None,'startup_config':None}


def require(ok, reason):
    if not ok:raise ValueError(reason)


def sha(raw):return hashlib.sha256(raw).hexdigest()


def validate(request, now):
    require(isinstance(request,dict) and set(request)==set(DEFAULT_REQUEST),'provision_request_schema')
    require(request['schema_version']==1 and request['mode']=='provision' and request['policy_status']=='APPROVED'
        and request['approval'] is True and request['system']=='argus-ser5' and request['candidate_commit']==CANDIDATE,
        'provision_scope_unapproved')
    require(core._uuid(request['plan_id']) and core._uuid(request['boot_id'])
        and all(core._hash(request[k]) for k in ('machine_sha256','cleanup_source_sha256','helper_source_sha256','watchdog_source_sha256')),
        'provision_identity_binding')
    require(core._number(request['issued_at']) and core._number(request['expires_at'])
        and request['expires_at']-request['issued_at']==900 and request['issued_at']<=now<request['expires_at']-60,
        'provision_immutable_lease_invalid')
    expected=request['expected_before']
    require(isinstance(expected,dict) and set(expected)=={'startup_config_sha256','sender_policy_sha256','known_hosts_sha256'}
        and all(core._hash(v) for v in expected.values()),'provision_prior_hashes_required')
    config=request['startup_config']
    require(isinstance(config,dict) and config.get('mode')=='disabled' and config.get('policy_status')=='PROPOSED'
        and config.get('approval') is False,'provision_startup_must_stay_disabled')
    runtime.checked_config({**config,'mode':'observe','policy_status':'APPROVED','approval':True})
    p=config['normal_policy']
    require(set(p)==set(runtime.normal.DEFAULT_POLICY),'provision_normal_policy_schema')
    require(config['plan_id']==request['plan_id'] and config['issued_at']==request['issued_at']
        and config['expires_at']==request['expires_at'] and config['source_sha256']==request['source_sha256']
        and config['machine_sha256']==request['machine_sha256'] and p['candidate_commit']==CANDIDATE,
        'provision_configuration_mismatch')
    return p


class Crypto:
    def check(self):
        # Import only; this does not create a key. -E/-s and a trusted root
        # launcher are required. No dependency is installed automatically.
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        from cryptography.hazmat.primitives import serialization
        return Ed25519PrivateKey,serialization
    def generate(self,plan):
        keytype,serialization=self.check()
        key=keytype.generate()
        private=key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.OpenSSH,serialization.NoEncryption())
        public=key.public_key().public_bytes(serialization.Encoding.OpenSSH,serialization.PublicFormat.OpenSSH)
        return private,public+b' bmes-argus-observation:'+plan.encode()+b'\n',os.urandom(32).hex().encode()+b'\n'


class Host:
    def check(self,request):
        require(os.geteuid()==0 and socket.gethostname()=='bmesecurity-SER','provision_wrong_host')
        account=pwd.getpwnam('bmesecurity')
        require((account.pw_uid,account.pw_gid,account.pw_dir)==(1000,1000,'/home/bmesecurity'),'provision_account_drift')
        with Path('/etc/machine-id').open('rb') as stream:machine=stream.read(129)
        require(0<len(machine)<=128,'provision_machine_identity_unbounded')
        with Path('/proc/sys/kernel/random/boot_id').open('rb') as stream:boot=stream.read(64).decode().strip()
        require(sha(machine)==request['machine_sha256'] and boot==request['boot_id'],'provision_machine_or_boot_drift')
        helper=Path(__file__);cleanup.protected(helper)
        require(sha(helper.read_bytes())==request['helper_source_sha256'],'provision_helper_source_drift')
        observer=Path(watchdog.__file__);cleanup.protected(observer)
        require(sha(observer.read_bytes())==request['watchdog_source_sha256'],'provision_watchdog_source_drift')
        root=Path('/opt/bmes-argus-observation/candidates')/CANDIDATE
        require(Path(runtime.__file__).resolve()==root/'recovery/argus_startup_runtime.py','provision_candidate_location')
        cleanup.protected(root,directory=True)
        for name,expected in request['source_sha256'].items():
            path=root/'recovery'/(name+'.py');cleanup.protected(path)
            require(sha(path.read_bytes())==expected,'provision_candidate_source_drift')
        path=root/'recovery/argus_access_cleanup.py';cleanup.protected(path)
        require(sha(path.read_bytes())==request['cleanup_source_sha256'],'provision_cleanup_source_drift')
    def read_protected(self,path):
        cleanup.protected(path);return Path(path).read_bytes()
    def control(self):cleanup.protected(BASE/'control',directory=True)
    def data_parent(self,path):
        fd=cleanup.parent_fd(path)
        try:cleanup.protected_credential_parent(fd);cleanup.confirm_canonical_parent(path,fd)
        finally:os.close(fd)
    def marker(self,path):
        p=Path(path);st=p.lstat()
        require(stat.S_ISREG(st.st_mode) and not p.is_symlink() and st.st_uid==0 and st.st_nlink==1,'provision_stop_marker_missing')
    def inspect(self,request):
        self.control();cleanup.protected(BASE/'startup-state',directory=True)
        self.marker(BASE/'control/OBSERVATION_DISABLED');self.marker(SENDER/'OBSERVATION_DISABLED')
        config=BASE/'startup-config.json';raw=self.read_protected(config)
        require(sha(raw)==request['expected_before']['startup_config_sha256'],'provision_startup_changed')
        old=json.loads(raw);require(old.get('mode')=='disabled' and old.get('approval') is False,'provision_startup_not_disabled')
        require(old.get('plan_id') is None,'provision_existing_plan_not_adopted')
        for path,key in ((SENDER/'transport-send.json','sender_policy_sha256'),(SENDER/'ssh/known_hosts','known_hosts_sha256')):
            self.data_parent(path);st=path.lstat()
            require(stat.S_ISREG(st.st_mode) and not path.is_symlink() and st.st_uid==0 and st.st_nlink==1
                    and not st.st_mode&0o022 and st.st_size<=65536,'provision_reporting_file_unprotected')
            value=path.read_bytes();require(sha(value)==request['expected_before'][key],'provision_reporting_file_changed')
            if key=='sender_policy_sha256':
                p=json.loads(value);require(p=={'mode':'disabled','policy_status':'PROPOSED','approval':False,
                    'expected_hostname':'bmesecurity-SER','role':'send'},'provision_sender_not_disabled')
        for path in cleanup.ROLES['argus']['files']:
            self.data_parent(path)
            require(not Path(path).exists() and not Path(path).is_symlink(),'provision_existing_credential')
        require(not (BASE/'startup-state'/request['plan_id']).exists(),'provision_observation_claim_exists')
        return raw
    def bind_disabled(self,config,original,folder):
        path=BASE/'startup-config.json';pending=folder/'STARTUP-DISABLED.json'
        cleanup.create(pending,config)
        require(path.read_bytes()==original,'provision_startup_changed_during_claim')
        os.replace(pending,path);sync(path.parent)
    def assert_disabled(self,request):
        self.marker(BASE/'control/OBSERVATION_DISABLED');self.marker(SENDER/'OBSERVATION_DISABLED')
        require(json.loads(self.read_protected(BASE/'startup-config.json'))==request['startup_config'],
                'provision_disabled_binding_changed')
        self.data_parent(SENDER/'transport-send.json')
        require(sha((SENDER/'transport-send.json').read_bytes())==request['expected_before']['sender_policy_sha256'],
                'provision_sender_changed')

    def arm_cleanup(self,manifest,callback,clock):
        # Callback output is not trusted. Verify exact files and PID1 state via
        # the separately hash-pinned read-only watchdog observer afterward.
        callback(manifest)
        return watchdog.observe_watchdog('argus',manifest['plan_id'],manifest['issued_at'],
            manifest['expires_at'],core.digest(manifest),clock=clock)

    def write_credential(self,path,value,public=False):
        path=Path(path);directory=cleanup.parent_fd(path)
        try:
            cleanup.protected_credential_parent(directory);cleanup.confirm_canonical_parent(path,directory)
            fd=os.open(path.name,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o644 if public else 0o600,dir_fd=directory)
            with os.fdopen(fd,'wb') as stream:
                os.fchown(stream.fileno(),1000,1000);stream.write(value);stream.flush();os.fsync(stream.fileno())
            os.fsync(directory);cleanup.confirm_canonical_parent(path,directory)
        finally:os.close(directory)


def sync(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)


def bounded_callback(callback,value):
    require(signal.getitimer(signal.ITIMER_REAL)==(0.0,0.0),'provision_existing_alarm_conflict')
    def expired(*_):raise TimeoutError('provision_callback_timeout')
    previous=signal.signal(signal.SIGALRM,expired)
    signal.setitimer(signal.ITIMER_REAL,CALLBACK_SECONDS)
    try:return callback(value)
    finally:
        signal.setitimer(signal.ITIMER_REAL,0);signal.signal(signal.SIGALRM,previous)


def prepare(request,*,handoff=None,arm_cleanup=None,host=None,crypto=None,clock=time.time):
    if not isinstance(request,dict) or request.get('mode')=='disabled':
        return {'disabled':True,'credentials_created':False}
    p=validate(request,clock())
    require(callable(handoff),'provision_private_handoff_required')
    require(callable(arm_cleanup),'provision_independent_cleanup_required')
    host=host or Host();crypto=crypto or Crypto()
    host.check(request);crypto.check();original=host.inspect(request)
    lockpath=BASE/'control/ACCESS.lock'
    fd=os.open(lockpath,os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    try:
        cleanup.protected(lockpath);fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        host.check(request);original=host.inspect(request)
        access=BASE/'access'
        if not access.exists():access.mkdir(mode=0o700);sync(BASE)
        cleanup.protected(access,directory=True)
        folder=access/request['plan_id'];folder.mkdir(mode=0o700);sync(access)
        claim={'schema_version':1,'system':'argus-ser5','role':'argus','plan_id':request['plan_id'],
            'request_sha256':core.digest(request),'issued_at':request['issued_at'],'expires_at':request['expires_at'],
            'status':'provisioning_unknown_no_retry'}
        cleanup.create(folder/'PROVISION-CLAIM.json',claim)
        result={**claim,'credentials_created':False,'credential_write_state':'none','credential_files_written':0,'handoff_confirmed':False,'observation_enabled':False,
                'cleanup_required':False,'outcome':'UNKNOWN'}
        try:
            host.bind_disabled(request['startup_config'],original,folder)
            private,public,hmac=crypto.generate(request['plan_id'])
            require(isinstance(private,bytes) and private.startswith(b'-----BEGIN OPENSSH PRIVATE KEY-----\n')
                and len(private)<=16384 and isinstance(public,bytes) and public.startswith(b'ssh-ed25519 ')
                and public.endswith(b' bmes-argus-observation:'+request['plan_id'].encode()+b'\n')
                and len(public)<=1024 and isinstance(hmac,bytes) and len(hmac)==65
                and hmac.endswith(b'\n') and all(c in b'0123456789abcdef' for c in hmac[:-1]),'provision_crypto_output_invalid')
            files=list(zip(cleanup.ROLES['argus']['files'],(private,public,hmac)))
            manifest={**cleanup.DEFAULT_MANIFEST,'mode':'revoke','policy_status':'APPROVED','approval':True,
                'role':'argus','plan_id':request['plan_id'],'candidate_commit':CANDIDATE,
                'issued_at':request['issued_at'],'expires_at':request['expires_at'],'collector_sha256':p['collector_sha256'],
                'machine_sha256':request['machine_sha256'],'cleanup_source_sha256':request['cleanup_source_sha256'],
                'new_files':[{'path':name,'sha256':sha(value),'absent_before':True} for name,value in files]}
            cleanup.validate(manifest,'argus',request['plan_id'])
            cleanup.create(folder/'ACCESS.json',manifest)
            result.update(access_sha256=core.digest(manifest),cleanup_required=True)
            require(clock()<request['expires_at']-60,'provision_lease_expired')
            # Never hold the revoker lock during external administration/I/O.
            fcntl.flock(fd,fcntl.LOCK_UN)
            try:
                arm=host.arm_cleanup(manifest,lambda value:bounded_callback(arm_cleanup,value),clock)
            finally:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
            require(not (folder/'CLEANUP-CLAIM.json').exists(),'provision_cleanup_already_claimed')
            require(clock()<request['expires_at']-60,'provision_lease_expired')
            cleanup.current_binding(manifest)
            host.assert_disabled(request)
            require(arm.get('armed') is True and arm.get('actual_access_verified') is True
                and arm.get('actual_current_binding_verified') is True and arm.get('access_sha256')==core.digest(manifest)
                and arm.get('plan_id')==request['plan_id'] and arm.get('expires_at')==request['expires_at'],
                'provision_watchdog_receipt_invalid')
            cleanup.create(folder/'CLEANUP-ARM.json',arm)
            for name,value in files:
                require(clock()<request['expires_at']-60,'provision_lease_expired')
                result.update(credentials_created=None,credential_write_state='partial_or_unknown')
                host.write_credential(name,value,public=name.endswith('.pub'))
                result['credential_files_written']+=1
            result.update(credentials_created=True,credential_write_state='complete')
            host.check(request)
            require(clock()<request['expires_at']-60,'provision_lease_expired')
            # Durably mark uncertainty BEFORE handing secrets to another role.
            cleanup.create(folder/'HANDOFF-CLAIM.json',{'plan_id':request['plan_id'],'access_sha256':core.digest(manifest),
                'status':'handoff_unknown_no_retry'})
            bundle={'schema_version':1,'system':'argus-ser5','plan_id':request['plan_id'],'candidate_commit':CANDIDATE,
                'issued_at':request['issued_at'],'expires_at':request['expires_at'],'collector_sha256':p['collector_sha256'],
                'normal_policy':copy.deepcopy(p),'source_sha256':copy.deepcopy(request['source_sha256']),'public_key':public.decode().strip(),'hmac_key_hex':hmac.decode().strip()}
            fcntl.flock(fd,fcntl.LOCK_UN)
            try:receipt=bounded_callback(handoff,bundle)
            finally:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
            require(not (folder/'CLEANUP-CLAIM.json').exists(),'provision_cleanup_already_claimed')
            require(clock()<request['expires_at']-60,'provision_lease_expired')
            cleanup.current_binding(manifest)
            host.assert_disabled(request)
            for name,value in files:
                require(sha(Path(name).read_bytes())==sha(value),'provision_credential_changed_during_handoff')
            require(isinstance(receipt,dict) and receipt.get('prepared') is True
                and receipt.get('plan_id')==request['plan_id'] and receipt.get('normal_policy_sha256')==core.digest(p)
                and receipt.get('hmac_sha256')==sha(hmac) and receipt.get('public_key_sha256')==sha(public),
                'provision_handoff_unknown')
            result.update(handoff_confirmed=True,outcome='PREPARED_DISABLED')
        except (Exception,KeyboardInterrupt):
            # Never emit an exception string or a crypto/transport result body.
            result['outcome']='UNKNOWN';result['reason']='provision_failed_or_unknown_no_retry'
        finally:
            cleanup.create(folder/'PROVISION-RESULT.json',result)
        return result
    finally:os.close(fd)
