#!/usr/bin/env python3
"""Install only the new bridge, after explicit approval of its Caddy path.

Never stops or edits existing Watchtower bot, timer, receiver or recorder units.
Never restores an old production database. Database backups remain host-local.
"""
import argparse
import ast
import datetime as dt
import hashlib
import hmac
import json
import os
import pwd
import re
import shutil
import sqlite3
import subprocess
import tempfile
import time
import urllib.request
import uuid
from pathlib import Path

ROOT = Path('/opt/bmes-controls-bridge')
CADDY = Path('/etc/caddy/Caddyfile')
UNIT = Path('/etc/systemd/system/bmes-controls-bridge.service')
DATABASE = Path('/opt/ddk-watchtower/data/watchtower.db')
ROUTE = 'reverse_proxy /controls/v1/rpc 127.0.0.1:8795'
TABLE_SQL = 'CREATE TABLE IF NOT EXISTS bmes_controls_actions (request_id TEXT PRIMARY KEY,actor_id TEXT NOT NULL,command TEXT NOT NULL,request_hash TEXT NOT NULL,result_json TEXT NOT NULL,created_at TEXT NOT NULL)'
NATIVE_AST_HASHES = {'5c80b796d6ad5641aef285e7610bd3cb414cddb09b06800467102f8f3811aba8'}


def digest(data): return hashlib.sha256(data).hexdigest()


def reviewed_native(source):
    # Installed source has comment/formatting differences from the supplied
    # fixture. Compare the complete Python syntax tree, including literals.
    try: tree = ast.dump(ast.parse(source), include_attributes=False)
    except (SyntaxError, ValueError, TypeError): return False
    return digest(tree.encode()) in NATIVE_AST_HASHES


def routed(original):
    if original.count('watchtower.digital-dropkick.com {') != 1: raise RuntimeError('Expected unique Watchtower virtual host')
    if ROUTE in original: return original
    if '/controls/' in original: raise RuntimeError('Existing controls path needs review')
    matches = list(re.finditer(r'(?m)^(\s*)respond "Not found" 404\s*$', original))
    if len(matches) != 1: raise RuntimeError('Expected unique reviewed fallback route')
    match = matches[0]
    start = original.index('watchtower.digital-dropkick.com {')
    level, end = 0, None
    for i in range(original.index('{', start), len(original)):
        level += (original[i] == '{') - (original[i] == '}')
        if level == 0: end = i; break
    if end is None or not start < match.start() < end: raise RuntimeError('Fallback is not inside Watchtower host')
    return original[:match.start()] + match.group(1) + ROUTE + '\n' + original[match.start():]


def run(args, **options):
    result = subprocess.run(args, capture_output=True, text=True, timeout=40, **options)
    if result.returncode: raise RuntimeError('Command failed: ' + ' '.join(args[:3]))
    return result.stdout.strip()


def atomic_bytes(path, data, mode=0o600, uid=0, gid=0):
    fd, name = tempfile.mkstemp(prefix='.bmes-controls-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream: stream.write(data); stream.flush(); os.fsync(stream.fileno())
        os.chmod(name, mode); os.chown(name, uid, gid); os.replace(name, path)
    finally:
        if os.path.exists(name): os.unlink(name)


def as_runtime(script, args, runtime):
    def identity():
        os.setgroups([]); os.setgid(runtime.pw_gid); os.setuid(runtime.pw_uid)
    run(['/usr/bin/python3', '-c', script, *map(str, args)], preexec_fn=identity)


def verify_local_bridge(secret):
    raw = b'{"command":"health"}'
    for attempt in range(20):
        timestamp, nonce = str(int(time.time())), str(uuid.uuid4())
        signed = b'POST\n/controls/v1/rpc\n'+timestamp.encode()+b'\n'+nonce.encode()+b'\n'+raw
        headers = {'Content-Type':'application/json','X-BMES-Time':timestamp,'X-BMES-Nonce':nonce,'X-BMES-Signature':hmac.new(secret,signed,hashlib.sha256).hexdigest()}
        try:
            request=urllib.request.Request('http://127.0.0.1:8795/controls/v1/rpc',data=raw,headers=headers)
            with urllib.request.urlopen(request,timeout=2) as response: value=json.load(response)
            if value.get('service')=='bmes-watchtower-bridge' and value.get('databaseReadable') is True: return
        except (OSError,ValueError): pass
        time.sleep(.2)
    raise RuntimeError('New bridge did not pass its signed loopback health check')


def install(source, secret_path, approved_route=False):
    if os.geteuid() != 0: raise RuntimeError('Run the reviewed installer under sudo on Watchtower')
    if not approved_route: raise RuntimeError('Explicit approval for the additional controls path is required')
    if not secret_path.is_file() or len(secret_path.read_bytes().strip()) < 32: raise RuntimeError('Dedicated bridge key is missing or too short')
    runtime = pwd.getpwnam('ddk-watchtower')
    native = Path('/opt/ddk-watchtower/app/blue_readiness.py')
    if not reviewed_native(native.read_bytes()): raise RuntimeError('Installed readiness source differs from the reviewed/tested baseline')
    original = CADDY.read_bytes(); candidate = routed(original.decode()).encode(); original_stat = CADDY.stat()
    ROOT.mkdir(mode=0o755, exist_ok=True)
    current = ROOT / 'current'
    if current.exists() and not current.is_symlink(): raise RuntimeError('Existing current path is not a managed symlink')
    old_target = os.readlink(current) if current.is_symlink() else None
    old_unit = UNIT.read_bytes() if UNIT.is_file() else None
    old_active = subprocess.run(['systemctl','is-active','--quiet','bmes-controls-bridge.service']).returncode == 0
    old_enabled = subprocess.run(['systemctl','is-enabled','--quiet','bmes-controls-bridge.service'],capture_output=True).returncode == 0
    credential = Path('/etc/bmes-controls-bridge/bridge_secret')
    if credential.exists() and credential.read_bytes().strip() != secret_path.read_bytes().strip(): raise RuntimeError('Existing bridge key differs; refusing credential rotation')
    with tempfile.NamedTemporaryFile(prefix='bmes-controls-caddy-', delete=True) as check:
        check.write(candidate); check.flush()
        run(['caddy', 'validate', '--config', check.name, '--adapter', 'caddyfile'])
    stamp = dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    backup = ROOT / 'backups' / stamp
    backup.mkdir(parents=True, mode=0o700, exist_ok=False)
    # Back up as the database owner to preserve WAL/SHM ownership. Lock down the
    # backup directory immediately afterward; do not export its private data.
    os.chown(backup, runtime.pw_uid, runtime.pw_gid)
    try:
        as_runtime("import sqlite3,sys; a=sqlite3.connect('file:'+sys.argv[1]+'?mode=ro',uri=True); b=sqlite3.connect(sys.argv[2]); a.backup(b); assert b.execute('PRAGMA quick_check').fetchone()[0]=='ok'; b.close(); a.close()", [DATABASE, backup/'watchtower.db'], runtime)
    finally: os.chown(backup, 0, 0); os.chmod(backup, 0o700)
    os.chmod(backup/'watchtower.db', 0o600)
    (backup/'Caddyfile').write_bytes(original); os.chmod(backup/'Caddyfile',0o600)
    if old_unit: (backup/'previous.service').write_bytes(old_unit)
    release_hash = digest((source/'controls_bridge.py').read_bytes() + (source/'vendor/blue_field_evidence.py').read_bytes())[:16]
    release = ROOT/'releases'/release_hash
    release.mkdir(parents=True, mode=0o755, exist_ok=True); (release/'vendor').mkdir(mode=0o755,exist_ok=True)
    for relative in ('controls_bridge.py', 'vendor/blue_field_evidence.py'):
        destination = release/relative; data = (source/relative).read_bytes()
        if destination.exists() and destination.read_bytes() != data: raise RuntimeError('Release hash collision or source drift')
        if not destination.exists(): atomic_bytes(destination, data, 0o644)
    (backup/'record.json').write_text(json.dumps({'backup':str(backup),'release':str(release),'oldTarget':old_target,'oldUnit':old_unit is not None,'oldActive':old_active,'oldEnabled':old_enabled,'caddyBefore':digest(original),'caddyAfter':digest(candidate),'recordedAt':stamp},indent=2)+'\n')
    caddy_changed = False
    try:
        credential.parent.mkdir(mode=0o700,exist_ok=True)
        if not credential.exists(): atomic_bytes(credential, secret_path.read_bytes().strip()+b'\n')
        as_runtime("import sqlite3,sys; d=sqlite3.connect(sys.argv[1],timeout=10); d.execute(sys.argv[2]); d.commit(); expected=['request_id','actor_id','command','request_hash','result_json','created_at']; assert [r[1] for r in d.execute('PRAGMA table_info(bmes_controls_actions)')]==expected; d.close()", [DATABASE,TABLE_SQL],runtime)
        link = ROOT/('.current-'+stamp); link.symlink_to(release); os.replace(link,current)
        atomic_bytes(UNIT,(source/'bmes-controls-bridge.service').read_bytes(),0o644)
        run(['systemctl','daemon-reload']); run(['systemctl','enable','--now','bmes-controls-bridge.service'])
        if old_active: run(['systemctl','restart','bmes-controls-bridge.service'])
        run(['systemctl','is-active','--quiet','bmes-controls-bridge.service'])
        verify_local_bridge(secret_path.read_bytes().strip())
        if CADDY.read_bytes() != original: raise RuntimeError('Caddy changed during installation; preserving concurrent work')
        atomic_bytes(CADDY,candidate,original_stat.st_mode & 0o777,original_stat.st_uid,original_stat.st_gid); caddy_changed=True
        run(['systemctl','reload','caddy'])
        print('INSTALLED. Host-local backup and rollback record: '+str(backup))
        print('Existing bot, receiver and monitoring units were not restarted. Verify signed HTTP and real-user actions separately.')
    except Exception:
        failures=[]
        def restore(name, action):
            try: action()
            except Exception: failures.append(name)
        def restore_route():
            if caddy_changed:
                if digest(CADDY.read_bytes())!=digest(candidate): raise RuntimeError('Concurrent Caddy change preserved')
                atomic_bytes(CADDY,original,original_stat.st_mode & 0o777,original_stat.st_uid,original_stat.st_gid)
                run(['systemctl','reload','caddy'])
        def restore_files():
            if current.is_symlink() and os.readlink(current)==str(release):
                if old_target:
                    link=ROOT/('.rollback-'+stamp); link.symlink_to(old_target); os.replace(link,current)
                else: current.unlink()
            if UNIT.is_file() and UNIT.read_bytes()==(source/'bmes-controls-bridge.service').read_bytes():
                if old_unit: atomic_bytes(UNIT,old_unit,0o644)
                else: UNIT.unlink()
        restore('Caddy routing',restore_route)
        restore('stop new bridge',lambda: run(['systemctl','stop','bmes-controls-bridge.service']))
        if not old_enabled: restore('disable new bridge',lambda: run(['systemctl','disable','bmes-controls-bridge.service']))
        restore('previous bridge files',restore_files)
        restore('systemd reload',lambda: run(['systemctl','daemon-reload']))
        if old_active: restore('restart previous bridge',lambda: run(['systemctl','start','bmes-controls-bridge.service']))
        print('INSTALL FAILED. Action receipt table and backups retained; no whole database was restored. Record: '+str(backup))
        if failures: print('REQUIRES ATTENTION: '+', '.join(failures))
        raise


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--apply',action='store_true')
    parser.add_argument('--approved-controls-route',action='store_true')
    parser.add_argument('--secret-file',type=Path)
    args=parser.parse_args()
    if not args.apply:
        native=Path('/opt/ddk-watchtower/app/blue_readiness.py')
        print(json.dumps({'operation':'preflight_only','databaseExists':DATABASE.is_file(),'readinessReviewed':native.is_file() and reviewed_native(native.read_bytes()),'caddyPresent':CADDY.is_file(),'additionalRoute':ROUTE,'service':'bmes-controls-bridge.service'},indent=2))
        if CADDY.is_file(): routed(CADDY.read_text()); print('Caddy route structure accepted; no changes made.')
        return
    if not args.secret_file: parser.error('--secret-file is required for apply')
    install(Path(__file__).parent,args.secret_file,args.approved_controls_route)


if __name__=='__main__': main()
