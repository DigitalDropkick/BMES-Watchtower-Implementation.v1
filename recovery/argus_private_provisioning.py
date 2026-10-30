"""Prepare-only private pipe coordinator. Secrets never enter public receipts.

The root sidecar loader owns source/account verification before endpoint().
Only existing operator SSH is used. No transport/observation enable operation.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import selectors
import signal
import struct
import stat
import subprocess
import sys
import time
import threading
import uuid

MAX_FRAME=65536
HANDOFF_SECONDS=8
COORDINATOR_HANDOFF_SECONDS=6
ENDPOINT_SECONDS=30
CANDIDATE='73d0c5351480875b44b8f9ebbb908c8da29a9cdd'
WATCHTOWER_ADMIN_RUNTIME='/opt/bmes-argus-administration/runtime/'+CANDIDATE
BASE=Path('/var/lib/bmes-argus-observation')
TOOLS=Path('/opt/bmes-argus-window-tools')
HOSTS={'argus':('100.69.40.117','bmesecurity'),'watchtower':('100.96.25.43','astro')}
DEFAULT_CONFIG={'schema_version':1,'mode':'disabled','policy_status':'PROPOSED','approval':False,
    'system':'argus-ser5','plan_id':None,'tools_commit':None,'issued_at':None,'expires_at':None,'source_bindings':None}
BUNDLE_FIELDS={'schema_version','system','plan_id','candidate_commit','issued_at','expires_at','collector_sha256',
    'normal_policy','source_sha256','public_key','hmac_key_hex'}


def require(ok,reason):
    if not ok:raise ValueError(reason)


def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def is_uuid(value):
    try:return isinstance(value,str) and str(uuid.UUID(value))==value
    except (ValueError,TypeError,AttributeError):return False

def is_hash(value):return isinstance(value,str) and re.fullmatch('[0-9a-f]{64}',value) is not None

def pairs(rows):
    value={}
    for key,item in rows:
        require(key not in value,'private_duplicate_field');value[key]=item
    return value


def read_bytes(fd,count,deadline):
    data=bytearray();selector=selectors.DefaultSelector();selector.register(fd,selectors.EVENT_READ)
    os.set_blocking(fd,False)
    try:
        while len(data)<count:
            left=deadline-time.monotonic();require(left>0,'private_read_timeout')
            require(selector.select(left),'private_read_timeout')
            try:chunk=os.read(fd,count-len(data))
            except BlockingIOError:continue
            require(chunk,'private_unexpected_eof');data.extend(chunk)
        return bytes(data)
    finally:selector.close()


def receive(fd,deadline):
    size=struct.unpack('!I',read_bytes(fd,4,deadline))[0]
    require(0<size<=MAX_FRAME,'private_frame_limit')
    value=json.loads(read_bytes(fd,size,deadline),object_pairs_hook=pairs,
        parse_constant=lambda _:(_ for _ in ()).throw(ValueError('private_nonfinite_json')))
    require(isinstance(value,dict),'private_frame_schema')
    return value


def send(fd,value,deadline):
    raw=canonical(value);require(0<len(raw)<=MAX_FRAME,'private_frame_limit')
    pending=memoryview(struct.pack('!I',len(raw))+raw)
    selector=selectors.DefaultSelector();selector.register(fd,selectors.EVENT_WRITE);os.set_blocking(fd,False)
    try:
        while pending:
            left=deadline-time.monotonic();require(left>0,'private_write_timeout')
            require(selector.select(left),'private_write_timeout')
            try:amount=os.write(fd,pending)
            except BlockingIOError:continue
            require(amount>0,'private_write_failed');pending=pending[amount:]
    finally:selector.close()


def frame(kind,plan,transfer,payload):
    return {'schema_version':1,'kind':kind,'plan_id':plan,'transfer_id':transfer,'payload':payload}


def checked_frame(value,kind,plan,transfer):
    require(set(value)=={'schema_version','kind','plan_id','transfer_id','payload'}
        and type(value['schema_version']) is int and value['schema_version']==1 and value['kind']==kind and value['plan_id']==plan
        and value['transfer_id']==transfer and is_uuid(transfer) and isinstance(value['payload'],dict),
        'private_frame_correlation_failed')
    return value['payload']


def command(config,role):
    address,user=HOSTS[role];root=TOOLS/config['tools_commit'];binding=config['source_bindings'][role]
    # All variable argv fields are validated UUID/hex or these fixed paths.
    return ['/usr/bin/ssh','-T','-o','BatchMode=yes','-o','ConnectTimeout=5','-o','ConnectionAttempts=1',
        '-o','StrictHostKeyChecking=yes','-o','ClearAllForwardings=yes','-o','PermitLocalCommand=no',
        '-o','ProxyCommand=none','-o','ProxyJump=none','-o','ControlMaster=no','-o','ControlPath=none',
        '-o','Hostname='+address,'-l',user,'argus' if role=='argus' else address,'sudo','-n','/usr/bin/timeout','--kill-after=2s','40s','/usr/bin/python3','-E','-s','-B',
        str(root/'recovery/deploy/argus_bootstrap_loader.py'),'--private-endpoint','--role',role,
        '--plan-id',config['plan_id'],'--tools-commit',config['tools_commit'],
        '--tools-manifest-sha256',binding['tools_manifest_sha256'],
        '--installed-manifest-sha256',binding['installed_manifest_sha256']]


class Child:
    def __init__(self,argv):
        env={'PATH':'/usr/bin:/bin','LANG':'C','LC_ALL':'C','HOME':os.environ.get('HOME','/home/astro')}
        if os.environ.get('SSH_AUTH_SOCK'):env['SSH_AUTH_SOCK']=os.environ['SSH_AUTH_SOCK']
        self.process=subprocess.Popen(argv,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
            start_new_session=True,env=env)
    def send(self,value,deadline):send(self.process.stdin.fileno(),value,deadline)
    def receive(self,deadline):return receive(self.process.stdout.fileno(),deadline)
    def finish(self,deadline):
        self.process.stdin.close()
        remaining=deadline-time.monotonic();require(remaining>0,'private_child_timeout')
        require(self.process.wait(timeout=remaining)==0,'private_child_failed')
        os.set_blocking(self.process.stdout.fileno(),False)
        require(os.read(self.process.stdout.fileno(),1)==b'','private_trailing_output')
    def close(self):
        # A reaped PID is no longer an owned process-group target.
        if self.process.poll() is None:
            try:os.killpg(self.process.pid,signal.SIGTERM)
            except ProcessLookupError:pass
            try:self.process.wait(timeout=.25)
            except subprocess.TimeoutExpired:
                if self.process.poll() is None:
                    try:os.killpg(self.process.pid,signal.SIGKILL)
                    except ProcessLookupError:pass
                try:self.process.wait(timeout=1)
                except subprocess.TimeoutExpired:pass
        for stream in (self.process.stdin,self.process.stdout):
            if not stream.closed:stream.close()


def validate(config,now):
    require(isinstance(config,dict) and set(config)==set(DEFAULT_CONFIG) and type(config['schema_version']) is int and config['schema_version']==1
        and config['mode']=='prepare' and config['policy_status']=='APPROVED' and config['approval'] is True
        and config['system']=='argus-ser5' and is_uuid(config['plan_id'])
        and re.fullmatch('[0-9a-f]{40}',str(config['tools_commit'])),'private_coordinator_scope')
    require(all(type(config[k]) in (float,int) and math.isfinite(config[k]) for k in ('issued_at','expires_at'))
        and config['expires_at']-config['issued_at']==900 and config['issued_at']<=now<config['expires_at']-700,
        'private_coordinator_lease_headroom')
    bindings=config['source_bindings']
    require(isinstance(bindings,dict) and set(bindings)==set(HOSTS) and all(isinstance(v,dict)
        and set(v)=={'tools_manifest_sha256','installed_manifest_sha256'} and all(is_hash(x) for x in v.values())
        for v in bindings.values()),'private_coordinator_source_binding')


def public_argus(result,plan):
    require(result.get('plan_id')==plan and result.get('outcome') in {'PREPARED_DISABLED','UNKNOWN','DISABLED'}
        and result.get('observation_enabled') is False,'private_argus_result_invalid')
    state=result.get('credential_write_state')
    require(state in {'none','partial_or_unknown','complete'} and type(result.get('credentials_created')) in (bool,type(None))
        and type(result.get('credential_files_written')) is int and 0<=result['credential_files_written']<=3
        and type(result.get('handoff_confirmed')) is bool and type(result.get('cleanup_required')) is bool,
        'private_argus_receipt_invalid')
    require((state!='none' or (result['credentials_created'] is False and result['credential_files_written']==0))
        and (state!='complete' or (result['credentials_created'] is True and result['credential_files_written']==3)),
        'private_argus_write_state_contradiction')
    if result['outcome']=='PREPARED_DISABLED':
        require(result['credentials_created'] is True and state=='complete' and result['credential_files_written']==3
            and result['handoff_confirmed'] is True and is_hash(result.get('access_sha256')),
            'private_argus_success_contradiction')
    selected={key:result[key] for key in ('plan_id','outcome','observation_enabled','credential_write_state',
        'credential_files_written','credentials_created','handoff_confirmed','cleanup_required')}
    if result.get('access_sha256') is not None:
        require(is_hash(result['access_sha256']),'private_argus_access_hash');selected['access_sha256']=result['access_sha256']
    return selected


def public_watchtower(result,bundle):
    plan=bundle['plan_id']
    require(result.get('plan_id')==plan and type(result.get('prepared')) is bool,'private_watchtower_receipt_invalid')
    if not result['prepared']:
        return {'prepared':False,'plan_id':plan,'outcome':'UNKNOWN','reason':'peer_prepare_failed_or_unknown'}
    require(result.get('observation_enabled') is False and result.get('relay_enabled') is False
        and result.get('cleanup_armed') is True and is_hash(result.get('access_sha256')),
        'private_watchtower_enable_or_arm_drift')
    require(result.get('normal_policy_sha256')==hashlib.sha256(canonical(bundle['normal_policy'])).hexdigest()
        and result.get('hmac_sha256')==hashlib.sha256((bundle['hmac_key_hex']+'\n').encode()).hexdigest()
        and result.get('public_key_sha256')==hashlib.sha256((bundle['public_key']+'\n').encode()).hexdigest(),
        'private_watchtower_receipt_binding')
    return {key:result[key] for key in ('prepared','plan_id','normal_policy_sha256','hmac_sha256','public_key_sha256',
        'observation_enabled','relay_enabled','cleanup_armed','access_sha256')}


def validate_bundle(bundle,config):
    require(set(bundle)==BUNDLE_FIELDS and type(bundle['schema_version']) is int and bundle['schema_version']==1 and bundle['system']=='argus-ser5'
        and bundle['plan_id']==config['plan_id'] and bundle['candidate_commit']==CANDIDATE
        and bundle['issued_at']==config['issued_at'] and bundle['expires_at']==config['expires_at']
        and isinstance(bundle['normal_policy'],dict) and isinstance(bundle['source_sha256'],dict)
        and is_hash(bundle['collector_sha256']) and isinstance(bundle['public_key'],str)
        and re.fullmatch(r'ssh-ed25519 [A-Za-z0-9+/=]+ bmes-argus-observation:'+re.escape(config['plan_id']),bundle['public_key'])
        and isinstance(bundle['hmac_key_hex'],str) and re.fullmatch('[0-9a-f]{64}',bundle['hmac_key_hex']),
        'private_bundle_binding')


def write_new(path,value):
    fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as stream:stream.write(canonical(value)+b'\n');stream.flush();os.fsync(stream.fileno())
    fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)


def coordinate(config,state_root,*,factory=Child,commands=None,clock=time.time,monotonic=time.monotonic):
    if not isinstance(config,dict) or config.get('mode')=='disabled':
        return {'disabled':True,'prepared':False,'observation_enabled':False}
    validate(config,clock());state_root=Path(state_root)
    if not state_root.exists():state_root.mkdir(mode=0o700,parents=True)
    st=state_root.lstat();require(not state_root.is_symlink() and st.st_uid==os.geteuid()
        and st.st_mode&0o077==0,'private_coordinator_state_unprotected')
    folder=state_root/config['plan_id'];folder.mkdir(mode=0o700)
    transfer=str(uuid.uuid4());write_new(folder/'CLAIM.json',{'config':config,'transfer_id':transfer,'status':'unknown_no_retry'})
    result={'schema_version':1,'plan_id':config['plan_id'],'prepared':False,'outcome':'UNKNOWN',
        'reason':'private_prepare_failed_or_unknown','observation_enabled':False,'automatic_retry':False,
        'cleanup_required':False,'remote_roles_started':[]};children=[];deadline=monotonic()+32
    try:
        def launch(role):
            child=factory(commands[role] if commands else command(config,role));children.append(child)
            result['remote_roles_started'].append(role);result['cleanup_required']=True;return child
        argus=launch('argus');argus.send(frame('begin',config['plan_id'],transfer,{}),min(deadline,monotonic()+2))
        message=argus.receive(min(deadline,monotonic()+16))
        if message.get('kind')=='argus_result':
            own=public_argus(checked_frame(message,'argus_result',config['plan_id'],transfer),config['plan_id'])
            argus.finish(min(deadline,monotonic()+2));result['argus']=own
            result['reason']='argus_did_not_prepare';return result
        bundle=checked_frame(message,'bundle',config['plan_id'],transfer);validate_bundle(bundle,config)
        handoff_deadline=min(deadline,monotonic()+COORDINATOR_HANDOFF_SECONDS)
        wt=launch('watchtower');wt.send(frame('begin',config['plan_id'],transfer,{}),min(handoff_deadline,monotonic()+2))
        ready=checked_frame(wt.receive(min(handoff_deadline,monotonic()+5)),'ready',config['plan_id'],transfer)
        require(set(ready)=={'ready'} and ready['ready'] is True,'private_peer_not_ready')
        wt.send(frame('bundle',config['plan_id'],transfer,bundle),min(handoff_deadline,monotonic()+2))
        peer=public_watchtower(checked_frame(wt.receive(min(handoff_deadline,monotonic()+8)),'watchtower_result',config['plan_id'],transfer),bundle)
        wt.finish(min(handoff_deadline,monotonic()+2));result['watchtower']=peer
        argus.send(frame('peer_receipt',config['plan_id'],transfer,peer),min(handoff_deadline,monotonic()+2))
        own=public_argus(checked_frame(argus.receive(min(deadline,monotonic()+5)),'argus_result',config['plan_id'],transfer),config['plan_id'])
        argus.finish(min(deadline,monotonic()+2));result['argus']=own
        require(clock()<config['expires_at']-650,'private_coordinator_late_result')
        if peer['prepared'] and own['outcome']=='PREPARED_DISABLED' and own['handoff_confirmed']:
            result.update(prepared=True,outcome='PREPARED_DISABLED',reason='both_roles_prepared_disabled')
    except (Exception,KeyboardInterrupt):
        # Never include raw child output, bundle values, or exception text.
        result.update(prepared=False,outcome='UNKNOWN',reason='private_prepare_failed_or_unknown')
    finally:
        for child in reversed(children):child.close()
        write_new(folder/'RESULT.json',result)
    return result


def arm_argus(manifest,artifacts,cleanup,*,clock=time.time):
    require(os.geteuid()==0,'private_root_arm_required')
    plan=manifest['plan_id'];name='bmes-argus-access-cleanup-'+plan.replace('-','')[:12]
    require(clock()<manifest['expires_at']-60,'private_arm_too_late')
    cleanup.current_binding(manifest);expected=artifacts.artifacts(plan,manifest['issued_at'],manifest['expires_at'])
    directory=Path('/etc/systemd/system');cleanup.protected(directory,directory=True)
    def run(argv):
        output=subprocess.run(argv,capture_output=True,text=True,timeout=3,
            env={'PATH':'/usr/bin:/bin','LANG':'C','LC_ALL':'C','TZ':'UTC'})
        require(output.returncode==0 and len(output.stdout)<=16384,'private_watchdog_command_failed');return output.stdout
    for suffix in ('.timer','.service'):
        path=directory/(name+suffix)
        require(not path.exists() and not path.is_symlink(),'private_watchdog_name_already_used')
        require(run(['/usr/bin/systemctl','show',name+suffix,'-p','LoadState','--value']).strip()=='not-found',
                'private_watchdog_unit_already_loaded')
    folder=BASE/'access'/plan
    cleanup.create(folder/'WATCHDOG-INSTALL-CLAIM.json',{'plan_id':plan,'expires_at':manifest['expires_at'],'status':'unknown_no_retry'})
    for suffix in ('.service','.timer'):
        require(clock()<manifest['expires_at']-60,'private_arm_too_late')
        path=directory/(name+suffix);raw=expected['argus/'+path.name].encode()
        fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o644)
        with os.fdopen(fd,'wb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
    directory_fd=os.open(directory,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(directory_fd)
    finally:os.close(directory_fd)
    run(['/usr/bin/systemctl','daemon-reload'])
    run(['/usr/bin/systemctl','enable','--now',name+'.timer'])


def _endpoint(role,plan_id,modules,*,stdin=None,stdout=None,plan=None,arm=None,bootstrap_receipt=None):
    """Called only by the verified root sidecar loader; no public JSON output."""
    require(role in HOSTS and is_uuid(plan_id),'private_endpoint_scope')
    input_fd=(stdin or sys.stdin.buffer).fileno();output_fd=(stdout or sys.stdout.buffer).fileno()
    require(all(not os.isatty(fd) and (stat.S_ISFIFO(os.fstat(fd).st_mode) or stat.S_ISSOCK(os.fstat(fd).st_mode))
                for fd in (input_fd,output_fd)),'private_dedicated_pipes_required')
    first=receive(input_fd,time.monotonic()+5)
    transfer=first.get('transfer_id');checked_frame(first,'begin',plan_id,transfer)
    cleanup=modules['argus_report_provision'].cleanup
    if plan is None:
        path=BASE/'provision-requests'/plan_id/(role+'.json')
        plan=cleanup.read_json(path)
    require(plan.get('plan_id')==plan_id,'private_endpoint_plan_binding')
    if role=='watchtower':
        ready=(plan.get('mode')=='prepare' and plan.get('policy_status')=='APPROVED' and plan.get('approval') is True)
        if ready:
            require(isinstance(bootstrap_receipt,dict) and bootstrap_receipt.get('checked') is True
                and bootstrap_receipt.get('role')=='watchtower'
                and bootstrap_receipt.get('candidate_commit')==CANDIDATE
                and bootstrap_receipt.get('candidate_root')==WATCHTOWER_ADMIN_RUNTIME,
                'private_watchtower_verified_loader_required')
        send(output_fd,frame('ready',plan_id,transfer,{'ready':ready}),time.monotonic()+2)
        if not ready:return 2
        bundle=checked_frame(receive(input_fd,time.monotonic()+5),'bundle',plan_id,transfer)
        try:result=modules['argus_watchtower_provision'].prepare(bundle,plan,bootstrap_receipt=bootstrap_receipt)
        except (Exception,KeyboardInterrupt):result={'prepared':False,'plan_id':plan_id,'outcome':'UNKNOWN'}
        send(output_fd,frame('watchtower_result',plan_id,transfer,public_watchtower(result,bundle)),time.monotonic()+2)
        return 0
    def handoff(bundle):
        deadline=time.monotonic()+HANDOFF_SECONDS
        send(output_fd,frame('bundle',plan_id,transfer,bundle),deadline)
        return checked_frame(receive(input_fd,deadline),'peer_receipt',plan_id,transfer)
    try:
        result=modules['argus_report_provision'].prepare(plan,handoff=handoff,
            arm_cleanup=arm or (lambda manifest:arm_argus(manifest,modules['argus_window_artifacts'],cleanup)))
        if result.get('disabled'):
            result={'plan_id':plan_id,'outcome':'DISABLED','credentials_created':False,'credential_write_state':'none',
                'credential_files_written':0,'handoff_confirmed':False,'cleanup_required':False,'observation_enabled':False}
        output=public_argus(result,plan_id)
    except (Exception,KeyboardInterrupt):
        output={'plan_id':plan_id,'outcome':'UNKNOWN','credentials_created':None,'credential_write_state':'partial_or_unknown',
            'credential_files_written':0,'handoff_confirmed':False,'cleanup_required':True,'observation_enabled':False}
    send(output_fd,frame('argus_result',plan_id,transfer,output),time.monotonic()+2)
    return 0


def endpoint(role,plan_id,modules,**kwargs):
    # Own dedicated root subprocess only. This watchdog does not compete with
    # prepare()'s callback SIGALRM. The SSH launcher also enforces OS timeout40s.
    watchdog=threading.Timer(ENDPOINT_SECONDS,lambda:os._exit(124));watchdog.daemon=True;watchdog.start()
    try:return _endpoint(role,plan_id,modules,**kwargs)
    finally:watchdog.cancel()


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--config',type=Path,required=True)
    parser.add_argument('--state-root',type=Path,required=True);parser.add_argument('--execute-approved-prepare',action='store_true',required=True)
    args=parser.parse_args();info=args.config.lstat()
    require(not args.config.is_symlink() and info.st_uid==os.geteuid() and not info.st_mode&0o077
        and info.st_nlink==1 and info.st_size<=16384,'private_coordinator_config_unprotected')
    config=json.loads(args.config.read_bytes(),object_pairs_hook=pairs)
    result=coordinate(config,args.state_root)
    print(json.dumps(result,sort_keys=True,allow_nan=False));return 0 if result.get('prepared') or result.get('disabled') else 2


if __name__=='__main__':
    try:raise SystemExit(main())
    except Exception:
        print('{"prepared":false,"outcome":"UNKNOWN","reason":"private_coordinator_preflight_failed","observation_enabled":false}')
        raise SystemExit(2)
