"""Guarded overlay rollback; dry-run default. Never restore a database or old audit.

Run on the matching host as root through administrative SSH. --apply restores only
the saved changed source and the Sentry normal-policy section, after revocation and
PENDING checks. Existing monitoring, recorder, roles and human approvals are untouched.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import socket
import sqlite3
import subprocess


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def plan(directory):
    d=Path(directory)
    root={'bmess2':Path('/home/bmess-ii/bmes-repair-pilot'),
          'vps-vii-watchtower':Path('/opt/ddk-watchtower/bmes-repair-pilot')}.get(socket.gethostname())
    if os.geteuid()!=0 or not root or d.parent!=root/'observation-windows':raise ValueError('wrong authority/root')
    if not (d/'DISABLED').exists() or not (d/'CLOSED.json').exists():raise ValueError('window not closed')
    c=json.loads((d/'CLEANUP.json').read_bytes())
    if any(Path(p).exists() for p in c['files']):raise ValueError('credentials remain')
    if any(line.encode() in Path(p).read_bytes() for p,line in c['lines'].items()):raise ValueError('grant remains')
    staged=json.loads((d/'STAGED.json').read_bytes());installed=json.loads((d/'INSTALLED.json').read_bytes())
    copies=[];retained=[]
    for path,digest in installed['installed_hashes'].items():
        if sha(path)!=digest:raise ValueError('installed source changed: '+path)
        saved=Path(staged['backup'])/path.lstrip('/')
        if path in staged['prechange_hashes']:
            if sha(saved)!=staged['prechange_hashes'][path]:raise ValueError('backup changed')
            copies.append({'target':path,'backup':str(saved)})
        else:retained.append(path) # additive lifecycle source/audit stays inert.
    policy=None
    if socket.gethostname()=='vps-vii-watchtower':
        with sqlite3.connect('file:/opt/ddk-watchtower/data/watchtower.db?mode=ro',uri=True) as db:
            rows=dict(db.execute("SELECT check_key,status FROM blue_readiness_checks WHERE system_name='sentry-ser5' AND check_key LIKE 'recording_%_growing'"))
        if rows!={f'recording_{n}_growing':'PENDING' for n in range(1,5)}:raise ValueError('withdraw technical confidence before rollback')
        p=Path('/etc/ddk-watchtower/blue-field-policy.json');current=json.loads(p.read_bytes())
        old=json.loads((Path(staged['backup'])/str(p).lstrip('/')).read_bytes())
        section=current['normal_recording']
        if section['mode']!='disabled' or section['observation_window']!=str(d/'WINDOW.json'):raise ValueError('policy changed')
        if {k:v for k,v in current.items() if k!='normal_recording'}!={k:v for k,v in old.items() if k!='normal_recording'}:
            raise ValueError('intervening unrelated policy work; inspect before rollback')
        policy=(p,{**current,'normal_recording':old['normal_recording']})
    return {'restore_files':copies,'retain_inert_additions':retained,'restore_normal_policy_only':policy is not None,
            'database_restore':False,'refresh_services':(['ddk-watchtower-field-receiver.service','bmes-controls-bridge.service'] if policy else [])},policy


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--directory',type=Path,required=True);parser.add_argument('--apply',action='store_true')
    args=parser.parse_args();result,policy=plan(args.directory)
    if args.apply:
        for item in result['restore_files']:
            target=Path(item['target']);tmp=target.with_name(target.name+'.rollback-pending')
            if tmp.exists():raise ValueError('rollback temp exists')
            shutil.copy2(item['backup'],tmp);os.replace(tmp,target)
        if policy:
            p,value=policy;tmp=p.with_name(p.name+'.rollback-pending');st=p.stat()
            with tmp.open('x') as f:json.dump(value,f,indent=2);f.write('\n')
            os.chmod(tmp,st.st_mode & 0o777);os.chown(tmp,st.st_uid,st.st_gid);os.replace(tmp,p)
        for service in result['refresh_services']:
            subprocess.run(['systemctl','restart',service],check=True,timeout=20)
            subprocess.run(['systemctl','is-active','--quiet',service],check=True,timeout=5)
    print(json.dumps({'applied':args.apply,**result}))


if __name__=='__main__':main()
