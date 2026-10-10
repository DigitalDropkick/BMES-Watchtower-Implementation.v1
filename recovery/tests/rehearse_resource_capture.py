"""LOCAL ONLY: exercise final accounting in a harmless systemd --user unit.

No SSH, sudo, camera/reporting/model code, production identity or credentials.
The real runtime account and production sandbox still need later host validation.
"""
import argparse
import json
from pathlib import Path
import subprocess
import uuid
from recovery.deploy.activation.resource_capture import capture, persist_accounting
from recovery.observation_window import write_new


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output-dir',required=True)
    base=Path(parser.parse_args().output_dir).resolve();base.mkdir(mode=0o700,exist_ok=False)
    unit='bmes-rp-'+uuid.uuid4().hex[:12]+'-sample-1'
    done=base/'command-complete.json';release=base/'resources-saved.json';account=base/'resources.json'
    child=['/usr/bin/python3','-B','-c','import time; b=bytearray(4*1024*1024); sum(range(100000)); time.sleep(0.1)']
    code=('from recovery.deploy.activation.resource_capture import held_command; from pathlib import Path; '
          'raise SystemExit(held_command('+repr(child)+',Path('+repr(str(release))+')))')
    repo=Path(__file__).resolve().parents[2]
    argv=['systemd-run','--user','--unit='+unit,'--property=Type=oneshot','--property=RemainAfterExit=yes',
          '--property=WorkingDirectory='+str(repo),'--property=StandardError=append:'+str(done),
          '--property=CPUAccounting=yes','--property=MemoryAccounting=yes','--property=CPUQuota=40%',
          '--property=MemoryMax=512M','--property=TimeoutStartSec=90','--property=TimeoutStopSec=2',
          '/usr/bin/python3','-B','-c',code]
    result=capture(unit,argv,lambda v:persist_accounting(account,release,v),
                   lambda:json.loads(done.read_bytes()) if done.exists() and done.stat().st_size else None,
                   manager=('systemctl','--user'))
    result['local_only']=True;result['production_account_and_sandbox_verified']=False
    result['stopped']=subprocess.run(['systemctl','--user','is-active',unit],capture_output=True).returncode!=0
    write_new(base/'RESULT.json',result,0o600)
    passed=(result['accounting_complete'] and result['returncode']==0 and result['stop_returncode']==0
            and not result['errors'] and result['stopped']
            and result['resources']['CPUQuotaPerSecUSec']=='400ms'
            and result['resources']['MemoryMax']=='536870912')
    print(json.dumps({'outcome':'PASS' if passed else 'FAIL','evidence':str(base/'RESULT.json'),
                      'resources':result['resources'],'stopped':result['stopped']}))
    raise SystemExit(not passed)


if __name__=='__main__':main()
