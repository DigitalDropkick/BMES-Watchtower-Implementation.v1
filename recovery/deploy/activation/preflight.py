"""Read-only full activation-plan rehearsal, also mandatory before live claim."""
import hashlib
import json
from pathlib import Path
import uuid
from . import context as ctx
from .context import remote
from .configuration import configs


def collector_policy(root):
    from recovery.recording_evidence import inventory, disk, canonical
    from recovery.normal_collector import static_inventory
    root=Path(root);recorder=Path('/home/bmess-ii/agentdvr')
    cameras,port=inventory(recorder)
    obj=json.loads((recorder/'Media/XML/objects.json').read_bytes())
    if (port!=8090 or [c['id'] for c in cameras]!=[1,2,3,4]
            or [c['record_mode'] for c in cameras]!=[2,2,2,6]
            or not all(c['active'] and c['segment_seconds']==900 for c in cameras)
            or not all(c['recorder']['buffer']==0 for c in obj['cameras'])):
        raise ValueError('current recording policy differs; no setting change permitted')
    disks={c['media']:disk(c['media'])['identity'] for c in cameras}
    p=json.loads((root/'recovery/config/collector-disabled.json').read_bytes())
    p.update(json.loads((root/'maintenance/owner-policy.json').read_bytes()))
    p.update(mode='observe',policy_status='APPROVED',measurement_version=3,
             inventory_version='sentry-constant4-'+root.name[:12],
             static_inventory_digest=hashlib.sha256(canonical(static_inventory(cameras)).encode()).hexdigest(),
             disk_identity_digest=hashlib.sha256(canonical(disks).encode()).hexdigest(),disks=disks,
             baseline_source='existing_recorder_configuration',
             report_secret_file=str(root/'maintenance/credentials/report.secret'))
    return p


def existing_session(store=Path('/home/bmess-ii/.openclaw/agents/main/agent/openclaw-agent.sqlite')):
    """Installed 2026.9.3 uses SQLite; read only the exact session identity.

    No legacy JSON fallback, transcript read, session creation or migration.
    """
    import sqlite3
    import contextlib
    key='agent:main:subagent:bmes-recovery-diagnostics'
    with contextlib.closing(sqlite3.connect(Path(store).as_uri()+'?mode=ro',uri=True,timeout=2)) as db:
        db.execute('PRAGMA query_only=ON')
        row=db.execute('SELECT current_session_id,entry_valid FROM session_nodes WHERE session_key=?',(key,)).fetchone()
        if not row or row[1]!=1 or str(uuid.UUID(row[0]))!=row[0]:
            raise ValueError('existing diagnostic session unavailable or invalid')
        if not db.execute('SELECT 1 FROM session_windows WHERE session_id=? AND session_key=?',(row[0],key)).fetchone():
            raise ValueError('diagnostic session window identity differs')
    return {'session_key':key,'session_id':row[0]}


def unused_state(root):
    """Reject every prior ledger, including lowercase invocation.json.

    A prepared state directory contains only its two stop markers. Do not guess
    ledger filenames or treat an unrecognized future ledger as a fresh budget.
    """
    for name in ['pilot-state','worker-state','diagnostic-state','invocation-state','maintenance/runtime']:
        directory=Path(root)/name
        if not directory.is_dir() or directory.is_symlink():raise ValueError('missing/unsafe state directory')
        if any(p.name not in {'DISABLED','PAUSE_REPAIRS'} or not p.is_file() or p.is_symlink()
               for p in directory.iterdir()):raise ValueError('candidate state is not unused')


ROLE_CHECK=r'''
import pathlib,hashlib,json,sys,sqlite3,pwd,subprocess
r=pathlib.Path(ROOT);m=r/'maintenance';sys.path.insert(0,ROOT)
from recovery.owner_maintenance import authorization,authority
p=json.loads((m/'owner-policy.json').read_bytes());auth=authorization(p)
manifest=json.loads((r/'RELEASE.json').read_bytes())
assert manifest['commit']==COMMIT and manifest['mode']=='disabled'
assert all(hashlib.sha256((r/n).read_bytes()).hexdigest()==h for n,h in manifest['files'].items())
assert all((r/n).is_file() for n in ['DISABLED','pilot-state/DISABLED','pilot-state/PAUSE_REPAIRS','worker-state/DISABLED','worker-state/PAUSE_REPAIRS','diagnostic-state/DISABLED','maintenance/OBSERVATION_DISABLED'])
assert p['mode']=='disabled' and p['policy_status']=='PROPOSED'
assert not any((m/n).exists() for n in ['OWNER-ACTIVATION.json','LIVE-APPROVAL.json','MAINTENANCE.json','ACCESS.json','FAULT.json','CLOSED.json','REVOKED','DEPLOYED.json','ssh','credentials'])
from recovery.deploy.activation.preflight import unused_state
unused_state(r)
# All inert wrapper and finite scheduler files were installed/rehearsed already.
staged=json.loads((m/'DISABLED-INSTALLATION.json').read_bytes())
assert staged['role']==ROLE
assert all(hashlib.sha256(pathlib.Path(n).read_bytes()).hexdigest()==h for n,h in staged['files'].items())
if ROLE=='watchtower':
 for job in ['source','sweep','diagnose','dispatch','verify','notify']:
  name='bmes-rp-'+COMMIT[:12]+'@'+job+'.timer'
  v=subprocess.run(['systemctl','is-active','--quiet',name],capture_output=True)
  assert v.returncode!=0, 'pilot scheduler already active'
if ROLE=='watchtower':
 with sqlite3.connect('file:/opt/ddk-watchtower/data/watchtower.db?mode=ro',uri=True,timeout=2) as db:
  db.execute('PRAGMA query_only=ON');authority(db,auth)
 assert pathlib.Path('/etc/ddk-watchtower/telegram_chat_id').read_text().strip()==auth['owner_id']
 assert not pathlib.Path('/etc/ddk-watchtower/field-reporter-secrets/sentry-ser5').exists()
print(json.dumps({'candidate_unchanged':True,'unconsumed':True,'disabled':True,
 'pilot_id':auth['pilot_id'],'cycle_id':auth['cycle_id'],'setup_changed_at':auth['setup_changed_at'],
 'authorization_sha256':p['owner_authorization_sha256']}))
'''

INVENTORY_CHECK=r'''
import pathlib,sys,json,hashlib
r=pathlib.Path(ROOT);sys.path.insert(0,ROOT)
from recovery.deploy.activation.preflight import collector_policy
from recovery.recording_evidence import canonical
p=collector_policy(r)
# Private disk mappings, paths and the existing session id stay host-local.
normal={k:v for k,v in p.items() if k not in ['disks','report_secret_file','static_inventory_digest']}
print(json.dumps({'normal_policy':normal,'inventory_sha256':p['static_inventory_digest'],
 'disk_sha256':p['disk_identity_digest'],
 'collector_sha256':hashlib.sha256(canonical(p).encode()).hexdigest(),'settings_changed':False}))
'''


def prepare(*, transport=None):
    transport=remote if transport is None else transport
    from .steps import VALIDATE_WATCHTOWER
    # Must precede readiness, claims, allowance construction and all live work.
    binding=transport('sentry',DIAGNOSTIC_CHECK)
    if binding.get('valid') is not True:
        raise ValueError('diagnostic runtime/provider/profile preparation incomplete')
    roles={role:transport(role,ROLE_CHECK) for role in ctx.ROOTS}
    first=roles['watchtower']
    if any(v!=first for v in roles.values()):raise ValueError('role authorization bindings differ')
    inventory=transport('sentry',INVENTORY_CHECK)
    inventory['session']=dict(session_key=binding['session_key'],session_id=binding['session_id'],
                              binding_sha256=binding['binding_sha256'])
    normal=inventory['normal_policy'];root=ctx.ROOTS['watchtower']
    normal.update(maintenance_window=root+'/maintenance/MAINTENANCE.json',disable_file=root+'/maintenance/OBSERVATION_DISABLED')
    if (normal['deployment_id']!=first['pilot_id'] or normal['cycle_id']!=first['cycle_id']
            or normal['owner_authorization_sha256']!=first['authorization_sha256']):
        raise ValueError('inventory authorization binding differs')
    # This is a schema rehearsal value, NOT an active expiry or reservation.
    # Actual expiry is materialized once by activate() after separate approval.
    allowance=str(uuid.uuid4())
    values=configs(first['pilot_id'],2700.0,inventory['session'],allowance,first['setup_changed_at'])
    checked=transport('watchtower','VALUES='+repr(values)+'\nNORMAL='+repr(normal)+'\n'+VALIDATE_WATCHTOWER)
    if checked.get('valid') is not True:raise ValueError('actual configuration rehearsal failed')
    return dict(normal=normal,session=inventory['session'],allowance=allowance,
                setup_changed_at=first['setup_changed_at'],pilot_id=first['pilot_id'],
                inventory_sha256=inventory['inventory_sha256'],disk_sha256=inventory['disk_sha256'],
                central_sha256=checked['central_sha256'],roles=roles)


DIAGNOSTIC_CHECK=r'''
import pathlib,subprocess,json
r=pathlib.Path(ROOT)
assert (r/'DISABLED').is_file() and (r/'diagnostic-state/DISABLED').is_file()
# Read-only check as the actual runtime account, no Gateway or provider request.
p=subprocess.run(['sudo','-n','-u','bmess-ii','/usr/bin/env','--chdir='+ROOT,
 '/usr/bin/python3','-B','-m','recovery.diagnostic_binding','--binding',
 str(r/'maintenance/diagnostic-binding.json')],capture_output=True,text=True,timeout=15)
v=json.loads(p.stdout)
assert p.returncode==0 and v.get('valid') is True, 'diagnostic binding not ready'
print(json.dumps(v))
'''

# Recheck after baseline and immediately before any intentional interruption.
# The same read-only check is valid after explicit activation clears stops.
ACTIVE_DIAGNOSTIC_CHECK=DIAGNOSTIC_CHECK.replace(
 "assert (r/'DISABLED').is_file() and (r/'diagnostic-state/DISABLED').is_file()",
 "assert not (r/'DISABLED').exists() and not (r/'diagnostic-state/DISABLED').exists()"
).replace("print(json.dumps(v))", """
c=json.loads((r/'diagnostic.json').read_bytes())
assert c['binding_sha256']==v['binding_sha256'] and c['session_id']==v['session_id']
print(json.dumps(v))
""")
