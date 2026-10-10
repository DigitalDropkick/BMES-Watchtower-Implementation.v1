"""Prepared root cleanup for a NEW repair candidate; no production activation.

A root-owned ACCESS.json records ONLY new grant line hashes and new file hashes.
No token/key values are logged. Conflicts fence operation and remain for the
operator; prior credentials, network grants, reports and databases are untouched.
"""
import hashlib
import json
import os
from pathlib import Path
import re

from .observation_window import write_new, replace_json
from .deploy.stage_repair_candidate import PARENTS, rollback


def revoke_line(path, line_sha256):
    p=Path(path)
    if p.is_symlink():return 'grant_symlink'
    raw=p.read_bytes();lines=raw.splitlines(keepends=True)
    matched=[l for l in lines if hashlib.sha256(l.rstrip(b'\r\n')).hexdigest()==line_sha256]
    if len(matched)>1:return 'duplicate_grant'
    if matched:
        kept=b''.join(l for l in lines if l not in matched)
        pending=p.with_name('authorized_keys.bmes-close-pending')
        fd=os.open(pending,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,p.stat().st_mode&0o777)
        with os.fdopen(fd,'wb') as f:f.write(kept);f.flush();os.fsync(f.fileno())
        os.chown(pending,p.stat().st_uid,p.stat().st_gid)
        if p.read_bytes()!=raw:
            pending.unlink();return 'concurrent_grant_change'
        os.replace(pending,p)
    return None


def close(root, *, access=None):
    root=Path(root)
    rollback(root)  # markers first, even if access cleanup later encounters drift
    m=json.loads((root/'INSTALLATION.json').read_bytes());role=m['role']
    # Tests pass a prevalidated synthetic manifest; CLI never offers this override.
    a=json.loads((root/'maintenance/ACCESS.json').read_bytes()) if access is None else access
    if a.get('role') != role or a.get('commit') != m['commit']:
        raise ValueError('wrong access audit')
    problems=[]
    allowed_auth={'watchtower':'/home/astro/.ssh/authorized_keys','sentry':'/home/ddropkick/.ssh/authorized_keys','worker':'/home/ddropkick/.ssh/authorized_keys'}
    grants=a.get('grants',[])
    for grant in grants:
        p=Path(grant['path'])
        if str(p)!=allowed_auth[role] or not re.fullmatch('[0-9a-f]{64}',grant['line_sha256']):
            problems.append('grant_scope');continue
        problem=revoke_line(p,grant['line_sha256'])
        if problem:problems.append(problem)
    for item in a.get('new_files',[]):
        p=Path(item['path'])
        safe_path=p.is_absolute() and '..' not in p.parts and not any(x.is_symlink() for x in [p,*p.parents])
        scoped=(p.is_relative_to(root/'maintenance/ssh') or p.is_relative_to(root/'maintenance/credentials')
                or (role=='watchtower' and str(p)=='/etc/ddk-watchtower/field-reporter-secrets/sentry-ser5')
                or str(p)=='/etc/sudoers.d/bmes-repair-'+m['commit'][:12])
        if not safe_path or not scoped or item.get('absent_before') is not True:
            problems.append('file_scope');continue
        if not p.exists():continue
        if hashlib.sha256(p.read_bytes()).hexdigest()!=item['sha256']:
            problems.append('credential_changed');continue
        p.unlink()
    for rel in ['pilot.json','worker.json','diagnostic.json','maintenance/collector.json','maintenance/normal-evidence.json']:
        path=root/rel
        if path.exists():
            value=json.loads(path.read_bytes());value['mode']='disabled';replace_json(path,value)
    # Withdraw only this candidate's active normal policy. Never restore a prior
    # database or overwrite another system/lease's policy after drift.
    if role=='watchtower':
        path=Path('/etc/ddk-watchtower/blue-field-policy.json')
        if path.exists():
            value=json.loads(path.read_bytes());normal=value.get('normal_recording',{})
            if normal.get('maintenance_window')==str(root/'maintenance/MAINTENANCE.json'):
                normal['mode']='disabled';replace_json(path,value)
    # An incomplete credential inventory is not a successful cleanup.
    for folder in ['maintenance/ssh','maintenance/credentials']:
        directory=root/folder
        if directory.exists() and any(p.name!='known_hosts' for p in directory.iterdir()):
            problems.append('unrevoked_candidate_credential')
    result=dict(disabled=True,credentials_revoked=not problems,problems=problems,commit=m['commit'],role=role)
    audit=root/'maintenance'/('CLOSED.json' if not problems else 'CLEANUP-CONFLICT.json')
    if not audit.exists():write_new(audit,result)
    return result


def main():
    import argparse
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--role',choices=list(PARENTS),required=True);p.add_argument('--commit',required=True)
    a=p.parse_args()
    if os.geteuid()!=0 or not re.fullmatch('[0-9a-f]{40}',a.commit):raise ValueError('approved root cleanup only')
    root=Path(PARENTS[a.role][0])/a.commit
    result=close(root)
    import subprocess
    prefix='bmes-rp-'+a.commit[:12]
    units=[prefix+'@'+r+'.timer' for r in ['source','sweep','diagnose','dispatch','verify','notify']] if a.role=='watchtower' else [prefix+'-collector.timer'] if a.role=='sentry' else []
    for unit in units:
        subprocess.run(['systemctl','stop',unit],capture_output=True,timeout=10,check=False)
    if a.role=='sentry':
        from .deploy.activation.resource_capture import cleanup_samples
        result['sample_units_stopped']=cleanup_samples(a.commit)
    print(json.dumps(result));raise SystemExit(not result['credentials_revoked'])


if __name__=='__main__':main()
