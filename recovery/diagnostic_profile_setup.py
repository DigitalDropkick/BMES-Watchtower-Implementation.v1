"""TTY-only, create-only Argus diagnostic key entry; never enables execution.

Run only after separately reviewed registration/session setup and a root-owned
profile-setup plan. Secret input remains in process memory and a local pipe.
"""
import argparse
import contextlib
import getpass
import grp
import hashlib
import json
import os
from pathlib import Path
import pwd
import re
import sqlite3
import subprocess
import sys
import uuid

from .diagnostic_binding import decode, digest, require, verify_contract
from .diagnostic_hosts import require_actual_account

PROFILE = 'anthropic:bmes-argus-diagnostic'
AGENT = 'bmes-diagnostic'
SESSION = 'agent:bmes-diagnostic:subagent:bmes-recovery-diagnostics'
SETUP_CONTRACT = 'openclaw-2026.10.1-profile-setup-v1'


def allowed_state_file(name, phase):
    if name in {'DISABLED', 'PAUSE_REPAIRS', 'REGISTRATION-RESERVATION.json', 'REGISTRATION-RESULT.json'}:
        return True
    ident = r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}'
    if re.fullmatch(r'session-setup-'+ident+r'-(?:create|pin)\.(?:claim|created|restricted|result|unknown)\.json', name):
        return True
    return (phase != 'before' and name == 'PROFILE-SETUP-CLAIM.json'
            or phase == 'after' and name == 'PROFILE-SETUP-RESULT.json')


def safe_path(path, *, root_owned=False):
    path = Path(path)
    require(path.is_absolute(), 'unsafe_setup_path')
    for item in (path, *path.parents):
        require(not item.is_symlink(), 'symlink_setup_path')
    st = path.stat()
    require(not st.st_mode & 0o022, 'writable_setup_path')
    if root_owned:
        require(st.st_uid == 0, 'setup_not_root_owned')
    return path


def private_runtime_path(path):
    """Accept npm's owner-private group, never a different writer principal.

    The installed npm files are 0664/0775 under the runtime user's private
    primary group. Check every ancestor and group membership instead of changing
    production permissions or weakening protected configuration-file checks.
    The caller still verifies the exact pinned source hash before importing it.
    """
    path = Path(path)
    require(path.is_absolute(), 'unsafe_runtime_path')
    uid, gid = os.geteuid(), os.getegid()
    user = pwd.getpwuid(uid).pw_name
    members = set(grp.getgrgid(gid).gr_mem)
    members.update(account.pw_name for account in pwd.getpwall() if account.pw_gid == gid)
    require(members == {user}, 'runtime_group_not_private')
    for item in (path, *path.parents):
        require(not item.is_symlink(), 'symlink_runtime_path')
        st = item.stat()
        require(st.st_uid in (0, uid) and not st.st_mode & 0o002, 'untrusted_runtime_writer')
        if st.st_mode & 0o020:
            require(st.st_uid == uid and st.st_gid == gid, 'untrusted_runtime_group')
    require(path.is_file(), 'runtime_source_not_file')
    return path


def supplemental_contract(package, source):
    contract = decode(safe_path(source, root_owned=True).read_bytes())
    require(contract.get('contract') == SETUP_CONTRACT and contract.get('version') == '2026.10.1',
            'wrong_setup_contract')
    require(isinstance(contract.get('files'), dict) and 1 <= len(contract['files']) <= 128,
            'unbounded_setup_contract')
    require('dist/profiles-BR_uAEzD.mjs' in contract['files'], 'missing_writer_contract')
    for name, expected in contract['files'].items():
        require(not Path(name).is_absolute() and '..' not in Path(name).parts, 'unsafe_setup_contract')
        require(hashlib.sha256(private_runtime_path(package/name).read_bytes()).hexdigest() == expected,
                'setup_runtime_source_drift')


@contextlib.contextmanager
def database(path):
    path = safe_path(path)
    with contextlib.closing(sqlite3.connect(path.as_uri()+'?mode=ro', uri=True, timeout=2)) as db:
        db.execute('PRAGMA query_only=ON')
        db.execute('BEGIN')
        yield db


def auth_snapshot(db):
    row = db.execute("SELECT store_json FROM auth_profile_store WHERE store_key='primary'").fetchone()
    store = decode(row[0]) if row else {'version': 1, 'profiles': {}}
    row = db.execute("SELECT state_json FROM auth_profile_state WHERE state_key='primary'").fetchone()
    state = decode(row[0]) if row else {}
    require(isinstance(store.get('profiles'), dict), 'invalid_local_profile_store')
    return store, state


def verify_setup_snapshot(plan, config_raw, entry, local_store, local_state, shared, main):
    """Pure checks; returns only hashes and fixed nonsecret identity/status."""
    require(hashlib.sha256(config_raw).hexdigest() == plan['gateway_config_sha256'], 'setup_config_drift')
    config = decode(config_raw)
    require(plan.get('schema') == 1 and plan.get('system') == 'argus-ser5'
            and plan.get('approval') is True and plan.get('policy_status') == 'APPROVED'
            and plan.get('profile_id') == PROFILE, 'setup_not_approved')
    for field in ('session_id', 'lifecycle_revision'):
        require(str(uuid.UUID(plan[field])) == plan[field], 'invalid_setup_session')
    require(re.fullmatch('[0-9a-f]{64}', plan.get('owner_selection_sha256', '')) is not None,
            'missing_owner_selection')
    gateway = config.get('gateway', {})
    require(gateway.get('bind') == 'loopback' and gateway.get('port') == 18789
            and gateway.get('auth', {}).get('mode') == 'token'
            and isinstance(gateway['auth'].get('token'), str) and bool(gateway['auth']['token']),
            'unsupported_setup_gateway')
    agents = config.get('agents', {})
    require(set(agents.get('entries', {})) == {'main', AGENT}
            and agents['entries']['main'].get('heartbeat') == {}
            and agents.get('defaults', {}).get('heartbeat', {}).get('every') == '6h',
            'setup_registration_drift')
    agent = agents['entries'][AGENT]
    require(agent.get('agentDir') == '/home/bmesecurity/.openclaw/agents/bmes-diagnostic/agent'
            and agent.get('workspace') == '/home/bmesecurity/.openclaw/workspace-bmes-diagnostic'
            and agent.get('model') == {'primary': 'anthropic/claude-sonnet-5-5', 'fallbacks': []}
            and agent.get('tools', {}).get('deny') == ['*'] and agent.get('heartbeat') == {'every': '0m'},
            'setup_agent_drift')
    require('anthropic' not in config.get('models', {}).get('providers', {}), 'custom_provider_route')
    require(all(PROFILE not in order for order in config.get('auth', {}).get('order', {}).values()),
            'diagnostic_profile_in_global_order')
    expected = dict(sessionId=plan['session_id'], lifecycleRevision=plan['lifecycle_revision'],
                    providerOverride='anthropic', modelOverride='claude-sonnet-5-5', modelOverrideSource='user',
                    agentRuntimeOverride='openclaw', sendPolicy='deny', inheritedToolPolicyVersion=1,
                    inheritedToolDeny=['*'], toolOverrides={'webSearch': False})
    require(all(type(entry.get(k)) is type(v) and entry[k] == v for k, v in expected.items()),
            'setup_session_restrictions_drift')
    require(entry.get('authProfileOverride') in (None, PROFILE)
            and (entry.get('authProfileOverride') is None or entry.get('authProfileOverrideSource') == 'user'),
            'unexpected_existing_profile_pin')
    require(not any(entry.get(k) for k in ('modelOverrideFallbackOriginProvider', 'modelOverrideFallbackOriginModel',
                'fallbackNoticeSelectedModel', 'fallbackNoticeActiveModel', 'acp', 'acpSession')),
            'unexpected_session_fallback')
    require(isinstance(shared.get('profiles'), dict) and PROFILE not in shared['profiles'], 'shared_profile_collision')
    require(isinstance(local_store.get('profiles'), dict) and isinstance(local_state.get('order', {}), dict),
            'invalid_setup_auth_state')
    profile = local_store['profiles'].get(PROFILE)
    valid = (isinstance(profile, dict) and set(profile) == {'type', 'provider', 'key'}
             and profile.get('type') == 'api_key' and profile.get('provider') == 'anthropic'
             and isinstance(profile.get('key'), str) and 16 <= len(profile['key']) <= 4096)
    other_store = {'version': 1, **local_store,
                   'profiles': {k: v for k, v in local_store['profiles'].items() if k != PROFILE}}
    other_state = {'version': 1, **local_state,
                   'order': {k: v for k, v in local_state.get('order', {}).items() if k != 'anthropic'}}
    # These are host-local comparison facts, never raw credentials or conversations.
    return dict(system='argus-ser5', profile_id=PROFILE, session_id=plan['session_id'],
                lifecycle_revision=plan['lifecycle_revision'], gateway_config_sha256=plan['gateway_config_sha256'],
                plan_sha256=digest(plan), shared_sha256=digest(shared), main_sha256=digest(main),
                other_local_sha256=digest(other_store), other_state_sha256=digest(other_state),
                session_sha256=digest(entry), profile_exists=profile is not None, profile_valid=valid,
                credential_sha256=digest(profile) if valid else None,
                order_correct=local_state.get('order', {}).get('anthropic') == [PROFILE])


def inspect_setup(root, phase='before'):
    host = require_actual_account('argus-ser5')
    root = safe_path(root, root_owned=True)
    require(root.parent == Path(host['diagnostic_parent']) and re.fullmatch('[0-9a-f]{40}', root.name),
            'wrong_setup_root')
    state = safe_path(root/'diagnostic-state')
    for marker in (root/'DISABLED', root/'PAUSE_REPAIRS', state/'DISABLED', state/'PAUSE_REPAIRS'):
        require(safe_path(marker).is_file(), 'setup_must_remain_disabled')
    for record in state.iterdir():
        require(allowed_state_file(record.name, phase) and safe_path(record).is_file(),
                'existing_setup_or_invocation_state')
    diagnostic = decode(safe_path(root/'diagnostic.json', root_owned=True).read_bytes())
    require(diagnostic.get('mode') == 'disabled' and diagnostic.get('approval') is False,
            'diagnostic_allowance_not_disabled')
    plan = decode(safe_path(root/'maintenance/profile-setup.json', root_owned=True).read_bytes())
    require(plan.get('candidate_commit') == root.name, 'setup_candidate_drift')
    package = Path(host['package_root'])
    verify_contract(package)
    supplemental_contract(package, root/'recovery/config/openclaw-2026.10.1-profile-setup-contract.json')
    home = Path(host['openclaw_home'])
    raw = safe_path(home/'openclaw.json').read_bytes()
    with database(home/f'agents/{AGENT}/agent/openclaw-agent.sqlite') as db:
        row = db.execute('SELECT current_session_id,entry_valid,entry_json FROM session_nodes WHERE session_key=?',
                         (SESSION,)).fetchone()
        require(row is not None and row[0] == plan['session_id'] and row[1] == 1, 'missing_setup_session')
        require(db.execute('SELECT 1 FROM session_windows WHERE session_id=? AND session_key=?',
                           (row[0], SESSION)).fetchone(), 'missing_setup_session_window')
        entry = decode(row[2]); local_store, local_state = auth_snapshot(db)
    with database(home/'state/openclaw.sqlite') as db:
        row = db.execute("SELECT value_json FROM config_machine_state WHERE state_key='auth.sharedStore'").fetchone()
        require(row and decode(row[0]) == {'location': 'state-db'}, 'unexpected_shared_store_owner')
        row = db.execute("SELECT value_json FROM config_machine_state WHERE state_key='authProfiles.store'").fetchone()
        shared = decode(row[0]) if row else {'profiles': {}}
    with database(home/'agents/main/agent/openclaw-agent.sqlite') as db:
        main = auth_snapshot(db)
    result = verify_setup_snapshot(plan, raw, entry, local_store, local_state, shared, main)
    if phase in ('before', 'staged'):
        require(not result['profile_exists'], 'existing_profile_no_retry')
        require(not local_store['profiles'] and not local_state.get('order'), 'diagnostic_auth_not_empty')
    elif phase == 'after':
        require(result['profile_valid'] and result['order_correct'], 'profile_setup_incomplete')
    else:
        raise ValueError('invalid_setup_phase')
    return result


def enter_key(root, *, inspect=inspect_setup, prompt=getpass.getpass, run=subprocess.run):
    require(sys.stdin.isatty() and sys.stderr.isatty(), 'interactive_tty_required')
    inspect(root, 'before')  # All host/runtime/approval checks precede secret input.
    secret = prompt('Dedicated Argus diagnostic Anthropic API key (hidden): ')
    require(isinstance(secret, str) and 16 <= len(secret) <= 4096
            and not any(c.isspace() for c in secret), 'invalid_secret_input')
    try:
        completed = run(['/usr/bin/node', str(root/'recovery/diagnostic_profile_setup.mjs')],
                        input=secret, text=True, capture_output=True, timeout=45,
                        cwd=root, env={'PATH': '/usr/bin:/bin', 'HOME': '/home/bmesecurity', 'LANG': 'C.UTF-8'})
    finally:
        secret = None
    # Never forward child stdout/stderr; accept only this small closed status shape.
    require(completed.returncode == 0, 'profile_setup_unknown')
    result = decode(completed.stdout)
    require(result == {'status': 'profile-created-disabled', 'profile_id': PROFILE}, 'unverified_setup_receipt')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inspect', choices=['before', 'staged', 'after'])
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    try:
        result = inspect_setup(root, args.inspect) if args.inspect else enter_key(root)
        print(json.dumps(result, sort_keys=True))
        return 0
    except (Exception, KeyboardInterrupt):
        print('{"status":"blocked-or-unknown","profile_id":"anthropic:bmes-argus-diagnostic"}')
        return 1


if __name__ == '__main__':
    sys.exit(main())
