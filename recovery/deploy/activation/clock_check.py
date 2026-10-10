"""Finite read-only clock check; no lease, installation, credential or model I/O.

An authenticated SSH channel is established BEFORE each timestamp exchange.
Every sample and failure is retained. Midpoints are descriptive estimates, not
proof of symmetric delay. The gate uses the worst endpoint of conservative
intervals, never a midpoint or a clamped value. Three samples/host, no reconnect.
"""
import json
import os
from pathlib import Path
import selectors
import shlex
import subprocess
import time
import uuid

from .context import HOSTS

SAMPLES = 3
LIMIT_SECONDS = 2.0
TOTAL_SECONDS = 40
REPLY_SECONDS = 4
FRESH_SECONDS = 10
STEP_NS = 20_000_000
NANO = 1_000_000_000

# Runs entirely from argv/in memory as the existing SSH login, without sudo.
# Wall timestamps bracket monotonic reads, including any local scheduling delay.
WORKER = r'''
import json,time,sys,pathlib,socket,signal
signal.alarm(40)
def stamp():
 a=time.time_ns();m=time.monotonic_ns();b=time.time_ns()
 return dict(wall_before_ns=a,monotonic_ns=m,wall_after_ns=b)
identity=dict(hostname=socket.gethostname(),boot_id=pathlib.Path('/proc/sys/kernel/random/boot_id').read_text().strip())
print(json.dumps(dict(version=1,identity=identity,stamp=stamp())),flush=True)
for seq in range(3):
 line=sys.stdin.buffer.readline(1025)
 if not line:break
 if len(line)>1024 or not line.endswith(b'\n'):raise ValueError('request framing')
 request=json.loads(line)
 if set(request)!={'nonce','seq'} or request['seq']!=seq or str(__import__('uuid').UUID(request['nonce']))!=request['nonce']:raise ValueError('request identity')
 print(json.dumps(dict(version=1,identity=identity,nonce=request['nonce'],seq=seq,stamp=stamp())),flush=True)
'''


def stamp():
    a=time.time_ns();m=time.monotonic_ns();b=time.time_ns()
    return dict(wall_before_ns=a,monotonic_ns=m,wall_after_ns=b)


def boot_id():
    return Path('/proc/sys/kernel/random/boot_id').read_text().strip()


class ProbeError(ValueError):
    pass


def check_stamp(s):
    if (not isinstance(s,dict) or set(s)!={'wall_before_ns','wall_after_ns','monotonic_ns'}
            or any(type(v) is not int or not 0<v<2**63 for v in s.values())
            or not 0<=s['wall_after_ns']-s['wall_before_ns']<=STEP_NS):
        raise ProbeError('invalid_or_discontinuous_timestamp')


def stable(stamps):
    for s in stamps:check_stamp(s)
    # Do not conceal clock steps by accepting a narrow network interval.
    origins=[s['wall_before_ns']-s['monotonic_ns'] for s in stamps]
    if max(origins)-min(origins)>STEP_NS:
        raise ProbeError('wall_monotonic_discontinuity')
    if any(b['monotonic_ns']<a['monotonic_ns'] for a,b in zip(stamps,stamps[1:])):
        raise ProbeError('monotonic_regression')


def analyze(record):
    """Pure analysis of ALL fixed samples; contradictory intervals always fail.

    Use the hull, not the best RTT or an intersection, for the acceptance bound.
    Add a 20ms stability margin per host (also used for wall/monotonic rejection).
    The intersection is checked only to reject contradictory evidence.
    """
    local=[record['started'],record['finished']]
    bounds={};details={}
    for role in ['sentry','watchtower']:
        host=record['hosts'][role];ready=host['ready'];samples=host['samples']
        if ready['version']!=1 or len(samples)!=SAMPLES:raise ProbeError('incomplete_samples')
        if not ready['identity']['hostname'] or str(uuid.UUID(ready['identity']['boot_id']))!=ready['identity']['boot_id']:
            raise ProbeError('invalid_host_identity')
        remote=[ready['stamp']];intervals=[];rtts=[]
        local.extend([host['connect_started'],host['ready_received']])
        for seq,s in enumerate(samples):
            r=s['response']
            if (r.get('version')!=1 or r.get('identity')!=ready['identity']
                    or type(r.get('seq')) is not int or r['seq']!=seq
                    or r.get('nonce')!=record['nonce']):raise ProbeError('uncorrelated_response')
            a,b,t=s['sent'],s['received'],r['stamp']
            for x in [a,b,t]:check_stamp(x)
            elapsed=b['monotonic_ns']-a['monotonic_ns']
            if not 0<=elapsed<=REPLY_SECONDS*NANO:raise ProbeError('reply_timeout')
            lo=t['wall_before_ns']-b['wall_after_ns']
            hi=t['wall_after_ns']-a['wall_before_ns']
            if lo>hi:raise ProbeError('invalid_interval')
            intervals.append([lo,hi]);rtts.append(elapsed/NANO)
            local.extend([a,b]);remote.append(t)
        stable(remote)
        if max(v[0] for v in intervals)>min(v[1] for v in intervals):
            raise ProbeError('contradictory_samples')
        lo=min(v[0] for v in intervals)-STEP_NS
        hi=max(v[1] for v in intervals)+STEP_NS
        bounds[role]=[lo,hi]
        details[role]=dict(sample_intervals_seconds=[[x/NANO for x in v] for v in intervals],
            conservative_interval_seconds=[lo/NANO,hi/NANO],
            midpoint_estimate_seconds=(lo+hi)/(2*NANO),half_width_seconds=(hi-lo)/(2*NANO),
            round_trip_seconds=rtts,setup_seconds=(host['ready_received']['monotonic_ns']-host['connect_started']['monotonic_ns'])/NANO)
    # Both endpoints must actually be different machines.
    if record['hosts']['sentry']['ready']['identity']==record['hosts']['watchtower']['ready']['identity']:
        raise ProbeError('same_host_for_both_roles')
    stable(sorted(local,key=lambda s:s['monotonic_ns']))
    duration=(record['finished']['monotonic_ns']-record['started']['monotonic_ns'])/NANO
    if not 0<=duration<=TOTAL_SECONDS:raise ProbeError('total_timeout')
    lo=(bounds['sentry'][0]-bounds['watchtower'][1])/NANO
    hi=(bounds['sentry'][1]-bounds['watchtower'][0])/NANO
    bound=max(abs(lo),abs(hi))
    return dict(hosts=details,relative_interval_seconds=[lo,hi],
                midpoint_estimate_seconds=(lo+hi)/2,half_width_seconds=(hi-lo)/2,
                absolute_bound_seconds=bound,limit_seconds=LIMIT_SECONDS,
                stability_margin_per_host_seconds=STEP_NS/NANO,duration_seconds=duration)


class Channel:
    def __init__(self,host,deadline):
        self.buffer=b'';self.deadline=deadline
        self.process=subprocess.Popen(['ssh','-T','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes',
            '-o','ConnectTimeout=8','-o','ControlMaster=no','-o','ControlPath=none',
            '-o','ServerAliveInterval=5','-o','ServerAliveCountMax=1',host,
            '/usr/bin/python3 -u -B -c '+shlex.quote(WORKER)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
        self.selector=selectors.DefaultSelector();self.selector.register(self.process.stdout,selectors.EVENT_READ)

    def read(self,seconds):
        end=min(self.deadline,time.monotonic()+seconds)
        while b'\n' not in self.buffer:
            remaining=end-time.monotonic()
            if remaining<=0 or not self.selector.select(remaining):raise ProbeError('transport_timeout')
            chunk=os.read(self.process.stdout.fileno(),4097)
            if not chunk:raise ProbeError('transport_closed')
            self.buffer+=chunk
            if len(self.buffer)>4096:raise ProbeError('oversize_response')
        line,self.buffer=self.buffer.split(b'\n',1)
        return line.decode('utf-8')

    def send(self,value):
        self.process.stdin.write((json.dumps(value)+'\n').encode());self.process.stdin.flush()

    def close(self):
        self.selector.close()
        try:self.process.stdin.close()
        except OSError:pass
        try:self.process.wait(timeout=1)
        except subprocess.TimeoutExpired:
            self.process.terminate()
            try:self.process.wait(timeout=1)
            except subprocess.TimeoutExpired:self.process.kill();self.process.wait(timeout=1)
        self.process.stdout.close()


def measure(*,factory=Channel):
    record=dict(version=1,method='authenticated-channel-intervals-v1',nonce=str(uuid.uuid4()),
                local_boot_id=boot_id(),started=stamp(),hosts={},outcome='FAIL',failure=None)
    channels={};deadline=time.monotonic()+TOTAL_SECONDS
    try:
        for role in ['sentry','watchtower']:
            host=record['hosts'][role]={'target':HOSTS[role],'connect_started':stamp(),'samples':[]}
            channel=channels[role]=factory(HOSTS[role],deadline)
            host['ready_raw']=channel.read(10);host['ready_received']=stamp()
            host['ready']=json.loads(host['ready_raw'])
        for seq in range(SAMPLES):
            for role in ['sentry','watchtower']:
                sample={'seq':seq,'sent':stamp()};record['hosts'][role]['samples'].append(sample)
                channels[role].send({'nonce':record['nonce'],'seq':seq})
                sample['response_raw']=channels[role].read(REPLY_SECONDS);sample['received']=stamp()
                sample['response']=json.loads(sample['response_raw'])
        record['finished']=stamp();record['analysis']=analyze(record)
        if record['analysis']['absolute_bound_seconds']>LIMIT_SECONDS:raise ProbeError('clock_bound_exceeds_two_seconds')
        record['outcome']='PASS'
    except (ProbeError,OSError,ValueError,KeyError,TypeError,AttributeError,IndexError) as exc:
        record['failure']=str(exc) if isinstance(exc,ProbeError) else 'invalid_protocol_or_transport_'+type(exc).__name__
    finally:
        record.setdefault('finished',stamp())
        for role,channel in channels.items():
            if getattr(channel,'buffer',b''):
                record['hosts'][role]['unconsumed_protocol_bytes']=channel.buffer.decode('utf-8',errors='replace')
            try:channel.close()
            except (OSError,subprocess.TimeoutExpired):
                record['outcome']='FAIL';record['failure']='transport_cleanup_failed_'+role
    return record


def require_fresh(record):
    if record.get('outcome')!='PASS':raise ProbeError('clock_check_failed')
    computed=analyze(record)
    if computed!=record.get('analysis') or computed['absolute_bound_seconds']>LIMIT_SECONDS:
        raise ProbeError('clock_result_changed')
    if record['local_boot_id']!=boot_id():raise ProbeError('clock_check_boot_changed')
    now=stamp();then=record['finished'];stable([then,now])
    if not 0<=(now['monotonic_ns']-then['monotonic_ns'])/NANO<=FRESH_SECONDS:
        raise ProbeError('clock_check_stale')
    return computed['absolute_bound_seconds']


def checked(save,label):
    record=measure();save(label,record)  # Preserve failures before raising.
    require_fresh(record)
    return record


def main():
    import argparse
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',required=True)
    args=p.parse_args();path=Path(args.output)
    # Reserve the local evidence file first; never overwrite a prior measurement.
    with path.open('x') as f:
        os.chmod(path,0o600);record=measure();json.dump(record,f,indent=2,allow_nan=False);f.write('\n');f.flush();os.fsync(f.fileno())
    print(json.dumps({'outcome':record['outcome'],'failure':record['failure'],'analysis':record.get('analysis'),'output':str(path)}))
    raise SystemExit(record['outcome']!='PASS')


if __name__=='__main__':main()
