"""Hold the completed collection cgroup until its final accounting has been saved.

A finite wrapper preserves memory counters; RemainAfterExit retains unit metadata.
Do not combine it with --wait (which waits for deactivation). No --collect.
Only the exact newly reserved sample unit is stopped/reset after capture.
"""
import json
import math
import sys
from pathlib import Path
import re
import subprocess
import time

PROPERTIES = ['LoadState','ActiveState','SubState','Result','ExecMainStatus',
              'CPUUsageNSec','MemoryPeak','MemoryCurrent','CPUQuotaPerSecUSec',
              'MemoryMax','TimeoutStartUSec','TimeoutStopUSec','User','Type',
              'RemainAfterExit','NoNewPrivileges','ProtectSystem','ProtectHome','KillMode']


def accounting_complete(p):
    # UINT64_MAX and unloaded defaults are unknown, never zero usage.
    try:
        return (p.get('LoadState')=='loaded'
                and all(0<=int(p[k])<2**64-1 for k in ['CPUUsageNSec','MemoryPeak'])
                and int(p['MemoryPeak'])>0)
    except (KeyError,ValueError,TypeError):return False


def caps_verified(p):
    return all(p.get(k)==v for k,v in {
        'LoadState':'loaded','Type':'oneshot','RemainAfterExit':'yes','User':'bmess-ii',
        'CPUQuotaPerSecUSec':'400ms','MemoryMax':'536870912','TimeoutStartUSec':'1min 30s',
        'TimeoutStopUSec':'2s','NoNewPrivileges':'yes','ProtectSystem':'strict',
        'ProtectHome':'read-only','KillMode':'control-group'}.items())


def persist_accounting(account, release, value):
    from recovery.observation_window import write_new
    # Creation of the metric file alone is not a durable acknowledgment: its
    # name becomes visible before fsync. Signal only after write_new completes.
    write_new(account,value)
    write_new(release,{'resources_saved':True})


def held_command(command, release, *, runner=subprocess.run, emit=None):
    """Keep the collection cgroup alive for a bounded final metric snapshot.

    Even RemainAfterExit loses MemoryPeak once the cgroup has no processes on
    systemd 255. The wrapper holds it until the parent saves accounting (max 5s).
    The unit's original 90s timeout still caps both collection and handoff.
    """
    # PID1 opens the dedicated stderr receipt before the read-only sandbox.
    # The wrapper never needs a writable filesystem exception. Child stderr
    # stays discarded, as with the existing collector unit.
    result=runner(command,check=False,stderr=subprocess.DEVNULL)
    value={'returncode':result.returncode,'completed_at':time.time()}
    if emit is None:print(json.dumps(value),file=sys.stderr,flush=True)
    else:emit(value)
    deadline=time.monotonic()+5
    while time.monotonic()<deadline:
        if Path(release).is_file():return result.returncode
        time.sleep(.05)
    return 124  # Missing accounting acknowledgment is a failed collection.


def capture(unit, argv, persist, completed, *, runner=subprocess.run,
            launcher=subprocess.Popen, manager=('systemctl',)):
    """Save complete-workload counters while the wrapper keeps its cgroup alive."""
    if not re.fullmatch(r'bmes-rp-[a-f0-9]{12}-sample-[1-9][0-9]*',unit):raise ValueError('unscoped sample unit')
    if ('--wait' in argv or '--collect' in argv or '--property=RemainAfterExit=yes' not in argv
            or '--property=Type=oneshot' not in argv or '--unit='+unit not in argv):
        raise ValueError('accounting retention must be explicit')
    began=time.monotonic();result={'unit':unit,'started':time.time(),'returncode':None,'resources':{},'errors':[]}
    process=None
    def query():
        q=runner([*manager,'show',unit,*[arg for p in PROPERTIES for arg in ('-p',p)]],capture_output=True,text=True,timeout=3)
        if q.returncode:raise ValueError('accounting_query_failed')
        return {k:v for line in q.stdout.splitlines() if '=' in line for k,v in [line.split('=',1)]}
    try:
        try:
            process=launcher(argv,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            while True:
                receipt=completed()
                if receipt is not None:
                    if (set(receipt)!={'returncode','completed_at'} or type(receipt['returncode']) is not int
                            or type(receipt['completed_at']) not in (int,float)
                            or not math.isfinite(receipt['completed_at'])):
                        raise ValueError('invalid_command_receipt')
                    result['command_completed']=receipt;break
                if process.poll() is not None:raise ValueError('unit_exited_before_accounting_handoff')
                if time.monotonic()-began>=98:raise subprocess.TimeoutExpired('collection',98)
                time.sleep(.1)
        except (OSError,ValueError,subprocess.TimeoutExpired) as exc:
            result['errors'].append('collection_'+type(exc).__name__)
        try:result['resources']=query()
        except (OSError,ValueError,subprocess.TimeoutExpired) as exc:result['errors'].append('accounting_'+type(exc).__name__)
        result['captured_at']=time.time()
        result['accounting_complete']=(accounting_complete(result['resources'])
            and 'command_completed' in result and result['resources'].get('ActiveState')=='activating')
        result['caps_verified']=caps_verified(result['resources'])
        persist(result)  # Durably save, THEN signal the bounded wrapper to exit.
        if process:
            try:result['returncode']=process.wait(timeout=6)
            except subprocess.TimeoutExpired:result['errors'].append('unit_completion_timeout')
        try:result['terminal_resources']=query()
        except (OSError,ValueError,subprocess.TimeoutExpired):result['errors'].append('terminal_accounting_unavailable')
        result['finished']=time.time();result['elapsed_seconds']=time.monotonic()-began
    finally:
        try:
            proc=runner([*manager,'stop',unit],capture_output=True,text=True,timeout=6)
            result['stop_returncode']=proc.returncode
        except (OSError,subprocess.TimeoutExpired) as exc:
            result['stop_returncode']=None;result['errors'].append('stop_'+type(exc).__name__)
        if process and process.poll() is None:
            process.terminate()
            try:process.wait(timeout=1)
            except subprocess.TimeoutExpired:process.kill();process.wait(timeout=1)
        if result.get('terminal_resources',result.get('resources',{})).get('ActiveState')=='failed':
            try:
                proc=runner([*manager,'reset-failed',unit],capture_output=True,text=True,timeout=3)
                result['reset_failed_returncode']=proc.returncode
            except (OSError,subprocess.TimeoutExpired) as exc:result['errors'].append('reset_'+type(exc).__name__)
    return result


def cleanup_samples(commit, *, runner=subprocess.run):
    """Independent lease cleanup also fences retained sample units after a crash."""
    if not re.fullmatch('[0-9a-f]{40}',commit):raise ValueError('full candidate required')
    prefix='bmes-rp-'+commit[:12]+'-sample-'
    listed=runner(['systemctl','list-units','--all','--plain','--no-legend',prefix+'*.service'],capture_output=True,text=True,timeout=5,check=True)
    units=[]
    for line in listed.stdout.splitlines():
        name=line.split()[0]
        match=re.fullmatch(re.escape(prefix)+r'([1-9][0-9]*)\.service',name)
        if not match or not 1<=int(match[1])<=34:raise ValueError('unexpected sample unit; no broad stop')
        units.append(name)
    if units:
        runner(['systemctl','stop',*units],capture_output=True,text=True,timeout=8,check=True)
        # Successful units may already have unloaded; a nonzero reset is benign.
        runner(['systemctl','reset-failed',*units],capture_output=True,text=True,timeout=5)
    return units


def collect(root, number):
    from recovery.maintenance import check,preflight_remote
    from recovery.observation_window import write_new
    r=Path(root);m=r/'maintenance'
    if not re.fullmatch(r'/home/bmess-ii/repair-candidates/[0-9a-f]{40}',str(r)) or type(number) is not int or not 1<=number<=34:
        raise ValueError('unscoped collection')
    policy=json.loads((m/'collector.json').read_bytes());check(policy,reserve=140);preflight_remote(policy)
    unit='bmes-rp-'+r.name[:12]+'-sample-'+str(number)
    out=m/'runtime'/('sample-'+str(number)+'.json');account=m/'runtime'/('sample-'+str(number)+'-resources.json')
    done=m/'runtime'/('sample-'+str(number)+'-command-complete.json')
    release=m/'runtime'/('sample-'+str(number)+'-resources-saved.json')
    if any(p.exists() for p in [out,account,done,release]):raise ValueError('sample already reserved')
    argv=['systemd-run','--unit='+unit,'--property=Type=oneshot','--property=RemainAfterExit=yes',
        '--property=User=bmess-ii','--property=WorkingDirectory='+str(r),
        '--property=TimeoutStartSec=90','--property=TimeoutStopSec=2','--property=KillMode=control-group',
        '--property=CPUQuota=40%','--property=MemoryMax=512M','--property=CPUAccounting=yes',
        '--property=MemoryAccounting=yes','--property=Nice=10','--property=NoNewPrivileges=yes',
        '--property=ProtectSystem=strict','--property=ProtectHome=read-only','--property=PrivateTmp=yes',
        '--property=UMask=0077','--property=StandardOutput=append:'+str(out),'--property=StandardError=append:'+str(done),
        '/usr/bin/python3','-B','-m','recovery.deploy.activation.resource_capture','--number',str(number)]
    value=capture(unit,argv,lambda value:persist_accounting(account,release,value),
                  lambda:json.loads(done.read_bytes()) if done.exists() and done.stat().st_size else None)
    try:value['result']=json.loads(out.read_bytes()) if out.exists() and out.stat().st_size else None
    except (OSError,ValueError):value['result']=None;value['errors'].append('invalid_collection_output')
    # The first receipt is immutable; closure is a separate append-only record.
    write_new(m/'runtime'/('sample-'+str(number)+'-resource-closure.json'),value)
    return value


def main():
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--number',type=int,required=True);args=p.parse_args()
    root=Path.cwd()
    if not re.fullmatch(r'/home/bmess-ii/repair-candidates/[0-9a-f]{40}',str(root)) or not 1<=args.number<=34:
        raise ValueError('unscoped collection wrapper')
    base=root/'maintenance/runtime'/('sample-'+str(args.number))
    done=base.with_name(base.name+'-command-complete.json');release=base.with_name(base.name+'-resources-saved.json')
    if release.exists() or not done.is_file() or done.stat().st_size:raise ValueError('invalid collection handoff')
    code=held_command(['/usr/bin/python3','-B','-m','recovery.normal_transport','observe','--policy','maintenance/collector.json'],release)
    raise SystemExit(code)


if __name__=='__main__':main()
