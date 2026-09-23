#!/usr/bin/env python3
"""Guarded rollback of this first bridge installation; never restores the DB."""
import argparse
import json
import os
import tempfile
from pathlib import Path
from install import CADDY, ROOT, atomic_bytes, digest, run


def original_route(record, current, backup):
    if record.get('oldTarget') is not None or record.get('oldUnit'):
        raise RuntimeError('This rollback is for the first installation; review the previous bridge release for upgrades')
    if digest(backup) != record['caddyBefore']:
        raise RuntimeError('Backup does not match installation record')
    if digest(current) not in (record['caddyBefore'], record['caddyAfter']):
        raise RuntimeError('Caddy changed after installation; preserve it and reconcile the one controls route manually')
    return backup


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--record', required=True, type=Path)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    record_path = args.record.resolve()
    if not record_path.is_relative_to(ROOT/'backups'):
        raise RuntimeError('Use the host-local installation backup record')
    record = json.loads(record_path.read_bytes())
    before = CADDY.read_bytes()
    original = original_route(record, before, (record_path.parent/'Caddyfile').read_bytes())
    if not args.apply:
        print('Rollback preflight passed. Apply restores the unchanged original Caddy route, reloads Caddy, and stops/disables only the new bridge. Database, receipts, backups, code and credentials are retained.')
        return
    if os.geteuid() != 0: raise RuntimeError('Run under sudo on Watchtower')
    with tempfile.NamedTemporaryFile(prefix='bmes-controls-rollback-') as temporary:
        temporary.write(original); temporary.flush()
        run(['caddy','validate','--config',temporary.name,'--adapter','caddyfile'])
    if CADDY.read_bytes() != before: raise RuntimeError('Concurrent Caddy change preserved; review again')
    stat = CADDY.stat()
    atomic_bytes(CADDY, original, stat.st_mode & 0o777, stat.st_uid, stat.st_gid)
    run(['systemctl','reload','caddy'])
    run(['systemctl','disable','--now','bmes-controls-bridge.service'])
    print('Bridge route removed and new service disabled. No database restored or recording/bot service changed.')


if __name__ == '__main__': main()
