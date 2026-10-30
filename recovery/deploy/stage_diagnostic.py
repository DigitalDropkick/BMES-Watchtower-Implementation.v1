"""Install a reviewed diagnostic-only archive into a new, disabled host root.

No agent registration, credentials, services, grants, repair state, or model call.
All archive checks precede filesystem writes. A partial installation stays disabled
and cannot be overwritten by rerunning this installer.
"""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import pwd
import re
import socket
import stat
import tarfile

from recovery.diagnostic_hosts import host_profile


SOURCE_FILES = frozenset({
    'recovery/diagnostic_worker.py', 'recovery/diagnostic_contract.py',
    'recovery/bounded_process.py', 'recovery/openclaw_gateway.mjs',
    'recovery/openclaw_bound_gateway.mjs', 'recovery/diagnostic_binding.py',
    'recovery/diagnostic_smoke.py', 'recovery/diagnostic_runtime_probe.mjs',
    'recovery/diagnostic_registration.py', 'recovery/diagnostic_hosts.py',
    'recovery/connection_test.py', 'recovery/config/diagnostic-binding-proposed.json',
    'recovery/config/diagnostic-smoke-disabled.json',
    'recovery/config/openclaw-2026.10.1-contract.json',
    'recovery/config/diagnostic-disabled.json',
    'recovery/config/argus-diagnostic-disabled.json',
    'recovery/config/argus-diagnostic-binding-proposed.json',
    'recovery/config/argus-diagnostic-smoke-disabled.json',
    'recovery/deploy/verify_release.py', 'recovery/deploy/stage_diagnostic.py',
    'recovery/diagnostic_register.mjs', 'recovery/config/registration-runtime-contract.json',
    'recovery/diagnostic_profile_setup.py', 'recovery/diagnostic_profile_setup.mjs',
    'recovery/config/openclaw-2026.10.1-profile-setup-contract.json',
    'recovery/diagnostic_session_setup.mjs', 'recovery/config/openclaw-2026.10.1-session-setup-contract.json',
    'recovery/diagnostic_catalog_preflight.mjs', 'recovery/config/openclaw-2026.10.1-catalog-contract.json',
})
MAX_ARCHIVE = 2_000_000
MAX_EXPANDED = 4_000_000


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def decode(raw):
    def unique(pairs):
        value = {}
        for key, item in pairs:
            require(key not in value, 'duplicate_json_key')
            value[key] = item
        return value
    value = json.loads(raw, object_pairs_hook=unique)
    require(isinstance(value, dict), 'invalid_json_object')
    return value


def _inactive_config(config):
    if 'mode' in config:
        require(config['mode'] == 'disabled', 'enabled_configuration')
    if 'policy_status' in config:
        require(config['policy_status'] == 'PROPOSED', 'approved_configuration')
    for flag in ('approval', 'tool_free_session_approved', 'smoke_approved', 'connection_test_approved'):
        require(flag not in config or config[flag] is False, 'active_approval')
    for key in ('binding_file', 'binding_sha256', 'credential_sha256', 'gateway_config_sha256',
                'owner_selection_sha256', 'session_id', 'lifecycle_revision', 'smoke_approval_expires'):
        require(config.get(key) is None, 'live_binding_in_package')
    for key in ('allowed_actions', 'notification_routes', 'primary_routes', 'escalation_routes'):
        require(not config.get(key), 'active_route_in_package')

    def credentials(value):
        if isinstance(value, dict):
            for key, item in value.items():
                if key.lower() in {'key', 'api_key', 'apikey', 'token', 'password', 'secret',
                                   'access_token', 'refresh_token', 'client_secret'}:
                    require(item in (None, ''), 'credential_in_package')
                credentials(item)
        elif isinstance(value, list):
            for item in value:
                credentials(item)
    credentials(config)


def validate_archive(raw, expected_sha256, commit):
    require(isinstance(commit, str) and re.fullmatch('[0-9a-f]{40}', commit), 'invalid_commit')
    require(isinstance(expected_sha256, str) and re.fullmatch('[0-9a-f]{64}', expected_sha256), 'invalid_archive_digest')
    require(len(raw) <= MAX_ARCHIVE and hashlib.sha256(raw).hexdigest() == expected_sha256,
            'archive_hash_or_size_mismatch')
    files, expanded = {}, 0
    with tarfile.open(fileobj=io.BytesIO(raw), mode='r:gz') as archive:
        for member in archive:
            expanded += member.size
            require(member.type in (tarfile.REGTYPE, tarfile.AREGTYPE) and not member.sparse
                    and member.name in SOURCE_FILES | {'RELEASE.json'}
                    and member.name not in files and 0 <= member.size <= 1_000_000
                    and expanded <= MAX_EXPANDED and len(files) <= len(SOURCE_FILES),
                    'unsafe_archive_member')
            data = archive.extractfile(member).read()
            require(len(data) == member.size, 'truncated_archive_member')
            files[member.name] = data
    require(set(files) == SOURCE_FILES | {'RELEASE.json'}, 'unexpected_source_set')
    manifest = decode(files['RELEASE.json'])
    require(manifest.get('target') == 'diagnostic' and manifest.get('mode') == 'disabled'
            and manifest.get('commit') == commit and isinstance(manifest.get('files'), dict),
            'wrong_candidate_manifest')
    require(set(manifest['files']) == SOURCE_FILES, 'manifest_file_mismatch')
    for name, expected in manifest['files'].items():
        require(hashlib.sha256(files[name]).hexdigest() == expected, 'source_hash_mismatch')
        if name.startswith('recovery/config/'):
            _inactive_config(decode(files[name]))
    for prefix, system in (('', 'sentry-ser5'), ('argus-', 'argus-ser5')):
        config = decode(files['recovery/config/' + prefix + 'diagnostic-disabled.json'])
        host = host_profile(system)
        require(config.get('mode') == 'disabled' and config.get('system') == system
                and config.get('package_root') == host['package_root']
                and config.get('gateway_config') == host['gateway_config'], 'wrong_disabled_host_template')
    return files, manifest


def _ancestors(destination, runtime_uid):
    for parent in destination.parents:
        if parent.is_symlink():
            raise ValueError('symlink_installation_ancestor')
        if parent.exists():
            metadata = parent.stat()
            require(parent.is_dir() and metadata.st_uid in (0, runtime_uid)
                    and not metadata.st_mode & 0o022, 'unprotected_installation_ancestor')


def _directory(path, uid, gid, mode):
    path.mkdir(mode=mode)
    os.chown(path, uid, gid)
    os.chmod(path, mode)


def _write(path, raw, uid, gid, mode=0o640):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode)
    with os.fdopen(fd, 'wb') as output:
        output.write(raw)
        output.flush()
        os.fchown(output.fileno(), uid, gid)
        os.fchmod(output.fileno(), mode)
        os.fsync(output.fileno())


def stage(archive, expected_sha256, system, commit, destination=None):
    require(os.geteuid() == 0, 'root_operator_required')
    host = host_profile(system)
    require(socket.gethostname() == host['hostname'], 'wrong_installation_host')
    account = pwd.getpwnam(host['user'])
    require(account.pw_uid == host['uid'] and account.pw_dir == host['home'], 'wrong_runtime_account')
    require(isinstance(commit, str) and re.fullmatch('[0-9a-f]{40}', commit), 'invalid_commit')
    target = Path(host['diagnostic_parent']) / commit
    if destination is not None:
        require(str(destination) == str(target), 'wrong_installation_root')
    require(not target.exists() and not target.is_symlink(), 'candidate_already_present')
    _ancestors(target, account.pw_uid)
    archive = Path(archive)
    require(not archive.is_symlink(), 'symlink_archive')
    with os.fdopen(os.open(archive, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as source:
        metadata = os.fstat(source.fileno())
        require(stat.S_ISREG(metadata.st_mode) and metadata.st_size <= MAX_ARCHIVE, 'invalid_archive_file')
        raw = source.read(MAX_ARCHIVE + 1)
    files, manifest = validate_archive(raw, expected_sha256, commit)

    # First writes occur only after all validation. Do not alter existing parents.
    if not target.parent.exists():
        _directory(target.parent, 0, account.pw_gid, 0o750)
    _directory(target, 0, account.pw_gid, 0o750)
    _write(target / 'DISABLED', b'Diagnostic installation; activation is separately gated.\n', 0, account.pw_gid)
    _write(target / 'PAUSE_REPAIRS', b'', 0, account.pw_gid)
    _directory(target / 'maintenance', 0, account.pw_gid, 0o750)
    state = target / 'diagnostic-state'
    _directory(state, account.pw_uid, account.pw_gid, 0o700)
    # Administrative refresh receipts are separate from model invocation state.
    _directory(target / 'catalog-state', account.pw_uid, account.pw_gid, 0o700)
    for marker in ('DISABLED', 'PAUSE_REPAIRS'):
        _write(state / marker, b'', account.pw_uid, account.pw_gid, 0o600)
    for name, data in sorted(files.items()):
        file = target / name
        missing = []
        parent = file.parent
        while parent != target and not parent.exists():
            missing.append(parent)
            parent = parent.parent
        for directory in reversed(missing):
            _directory(directory, 0, account.pw_gid, 0o750)
        _write(file, data, 0, account.pw_gid)
    selected = 'argus-' if system == 'argus-ser5' else ''
    config = files['recovery/config/' + selected + 'diagnostic-disabled.json']
    _write(target / 'diagnostic.json', config, 0, account.pw_gid)
    installed = {name: hashlib.sha256((target / name).read_bytes()).hexdigest()
                 for name in manifest['files']}
    require(installed == manifest['files'], 'installed_hash_mismatch')
    result = {'installed': str(target), 'system': system, 'commit': commit,
              'archive_sha256': expected_sha256, 'mode': 'disabled', 'root_owner': 0,
              'runtime_user': host['user'], 'runtime_uid': account.pw_uid,
              'source_hashes': installed, 'config_sha256': hashlib.sha256(config).hexdigest(),
              'stop_markers': ['DISABLED', 'PAUSE_REPAIRS', 'diagnostic-state/DISABLED',
                               'diagnostic-state/PAUSE_REPAIRS'],
              'credentials_created': False, 'allowances_created': False,
              'services_changed': False}
    _write(target / 'INSTALLATION.json', (json.dumps(result, indent=2, sort_keys=True) + '\n').encode(),
           0, account.pw_gid)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', required=True)
    parser.add_argument('--sha256', required=True)
    parser.add_argument('--system', choices=('sentry-ser5', 'argus-ser5'), required=True)
    parser.add_argument('--commit', required=True)
    parser.add_argument('--destination')
    args = parser.parse_args()
    print(json.dumps(stage(args.archive, args.sha256, args.system, args.commit, args.destination), sort_keys=True))


if __name__ == '__main__':
    main()
