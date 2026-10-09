"""Additive DISABLED installation only; no units, grants, app patches or DB writes.

Production invocation requires root. Local tests call stage() with a temporary
parent and the current uid/gid; that rehearsal has no host installation authority.
Rollback retains source/state and creates stop markers; it never restores a DB.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import pwd
import re

from .install_disabled import read_release
from recovery.observation_window import write_new

PARENTS={'watchtower':('/opt/ddk-watchtower/repair-candidates','ddk-watchtower'),
         'sentry':('/home/bmess-ii/repair-candidates','bmess-ii'),
         'worker':('/home/ddropkick/repair-candidates','ddropkick')}
SAMPLER='05fddc363c97ce34fb66758c5df1ce7baed7bdf72c0334c329945c26459c1e37'


def stage(archive, expected, parent, uid, gid, role):
    contents,manifest=read_release(archive,expected)
    commit=manifest['commit']
    if (manifest.get('target') != 'repair-pilot' or not re.fullmatch('[0-9a-f]{40}',commit)
            or manifest['files'].get('recovery/active_video.py') != SAMPLER or role not in PARENTS):
        raise ValueError('wrong reviewed candidate or sampler')
    parent=Path(parent)
    if not parent.is_absolute() or any(p.is_symlink() for p in [parent,*parent.parents]):
        raise ValueError('unsafe candidate root')
    destination=parent/commit
    if destination.exists() or destination.is_symlink(): raise ValueError('candidate already present')
    parent.mkdir(mode=0o755,parents=True,exist_ok=True)
    destination.mkdir(mode=0o755)
    # Fail closed even if installation ends midway.
    (destination/'DISABLED').touch(mode=0o644)
    for name,raw in contents.items():
        target=destination/name;target.parent.mkdir(mode=0o755,parents=True,exist_ok=True)
        fd=os.open(target,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o644)
        with os.fdopen(fd,'wb') as f:f.write(raw)
    write_new(destination/'RELEASE.json',manifest)
    for folder in ['pilot-state','worker-state','diagnostic-state','invocation-state','maintenance/runtime']:
        d=destination/folder;d.mkdir(mode=0o750,parents=True,exist_ok=True);os.chown(d,uid,gid)
        (d/'DISABLED').touch(mode=0o640);(d/'PAUSE_REPAIRS').touch(mode=0o640)
    (destination/'maintenance/OBSERVATION_DISABLED').touch(mode=0o644)
    units=destination/'proposed-units';units.mkdir(mode=0o755)
    if role in {'watchtower','sentry'}:
        names=['bmes-repair-pilot@.service','bmes-repair-pilot@.timer'] if role=='watchtower' else ['sentry-evidence-proposed.service','sentry-evidence-proposed.timer']
        old='/opt/ddk-watchtower/bmes-repair-pilot' if role=='watchtower' else '/home/bmess-ii/bmes-repair-pilot'
        for name in names:
            key='recovery/deploy/'+name
            if key not in contents:continue  # minimal isolated archive fixtures
            text=contents[key].decode().replace(old,str(destination))
            if role=='sentry':
                text=text.replace('/DISABLED','/maintenance/OBSERVATION_DISABLED').replace('--policy collector.json','--policy maintenance/collector.json')
            prefix='bmes-rp-'+commit[:12]
            text=text.replace('bmes-repair-pilot@',prefix+'@').replace('sentry-evidence-proposed',prefix+'-collector')
            output_name=name.replace('bmes-repair-pilot@',prefix+'@').replace('sentry-evidence-proposed',prefix+'-collector')
            (units/output_name).write_text(text)
    write_new(destination/'INSTALLATION.json',dict(mode='disabled',role=role,commit=commit,uid=uid,gid=gid,
                                                archive_sha256=expected,files=manifest['files'],generated_units={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in units.iterdir()}))
    return dict(destination=str(destination),commit=commit,mode='disabled',files=len(contents))


def rollback(destination):
    destination=Path(destination)
    m=json.loads((destination/'INSTALLATION.json').read_bytes())
    if destination.name != m['commit']: raise ValueError('not a candidate installation')
    for rel in ['DISABLED','pilot-state/DISABLED','pilot-state/PAUSE_REPAIRS','worker-state/DISABLED',
                'worker-state/PAUSE_REPAIRS','diagnostic-state/DISABLED','maintenance/OBSERVATION_DISABLED','maintenance/runtime/STOP']:
        p=destination/rel
        if p.is_symlink():raise ValueError('symlink stop marker')
        p.touch(mode=0o640,exist_ok=True)
    return {'mode':'disabled','retained':str(destination),'production_files_changed':False}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('command',choices=['stage','rollback'])
    p.add_argument('--role',choices=list(PARENTS),required=True);p.add_argument('--archive');p.add_argument('--sha256');p.add_argument('--commit')
    a=p.parse_args()
    if os.geteuid()!=0:raise PermissionError('production staging requires approved root operator')
    parent,account=PARENTS[a.role];u=pwd.getpwnam(account)
    if a.command=='stage':result=stage(a.archive,a.sha256,parent,u.pw_uid,u.pw_gid,a.role)
    else:
        if not re.fullmatch('[0-9a-f]{40}',a.commit or ''):raise ValueError('exact commit required')
        result=rollback(Path(parent)/a.commit)
    print(json.dumps(result))


if __name__=='__main__':main()
