"""Read-only admission for the separately reviewed OpenClaw 2026.10.1 adapter.

No SDK credential loader, migration, RPC, environment fallback or secret output.
The credential fingerprint is host-local; only nonsecret binding fields leave here.
"""
import argparse
import contextlib
import hashlib
import json
import re
import sqlite3
import sys
import uuid
from pathlib import Path
from .diagnostic_hosts import host_profile, require_actual_account

VERSION = '2026.10.1'
CONTRACT = 'openclaw-2026.10.1-bmes-v1'
PACKAGE = Path('/home/bmess-ii/.npm-global/lib/node_modules/openclaw')
HOME = Path('/home/bmess-ii/.openclaw')
AGENT = 'bmes-diagnostic'
SESSION = 'agent:bmes-diagnostic:subagent:bmes-recovery-diagnostics'


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def decode(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, 'duplicate_json_binding')
            result[key] = value
        return result
    result = json.loads(raw, object_pairs_hook=unique)
    require(isinstance(result, dict), 'invalid_binding_object')
    return result


def validate(binding):
    require(isinstance(binding, dict), 'invalid_binding_object')
    host = host_profile(binding.get('system', 'sentry-ser5'))
    require(binding.get('contract') == CONTRACT and binding.get('runtime_version') == VERSION,
            'unsupported_runtime_contract')
    require(binding.get('approval') is True and binding.get('policy_status') == 'APPROVED', 'binding_not_approved')
    require(binding.get('agent_id') == AGENT and binding.get('session_key') == SESSION, 'wrong_session_scope')
    for key in ('session_id', 'lifecycle_revision'):
        require(str(uuid.UUID(binding[key])) == binding[key], 'invalid_session_identity')
    for key in ('provider', 'model', 'profile_id'):
        require(isinstance(binding.get(key), str) and re.fullmatch(r'[A-Za-z0-9_.:/-]{1,160}', binding[key]), 'unresolved_binding')
    suffix = ':bmes-argus-diagnostic' if host['system'] == 'argus-ser5' else ':bmes-sentry-diagnostic'
    require(binding['profile_id'] == binding['provider'] + suffix, 'wrong_dedicated_profile')
    if host['system'] == 'argus-ser5':
        require(binding['provider'] == 'anthropic' and binding['model'] == 'claude-sonnet-5-5',
                'unapproved_argus_provider_model')
    require(binding.get('auth_type') == 'api_key' and binding.get('agent_runtime') == 'openclaw'
            and binding.get('model_fallbacks') == [] and binding.get('profile_fallbacks') == [], 'fallback_not_forbidden')
    for key in ('credential_sha256', 'gateway_config_sha256', 'owner_selection_sha256'):
        require(isinstance(binding.get(key), str) and re.fullmatch('[0-9a-f]{64}', binding[key]), 'missing_binding_fingerprint')
    return binding


def verify_contract(package=PACKAGE, contract=None):
    contract = contract or json.loads(Path(__file__).with_name('config').joinpath('openclaw-2026.10.1-contract.json').read_bytes())
    require(contract['contract'] == CONTRACT and contract['version'] == VERSION, 'unsupported_contract_manifest')
    require(json.loads((package/'package.json').read_bytes()).get('version') == VERSION, 'runtime_version_drift')
    for name, expected in contract['files'].items():
        require(not Path(name).is_absolute() and '..' not in Path(name).parts, 'unsafe_contract_path')
        require(hashlib.sha256((package/name).read_bytes()).hexdigest() == expected, 'runtime_source_drift')
    return {'runtime_version': VERSION, 'contract': CONTRACT, 'contract_files_verified': len(contract['files'])}


def verify_snapshot(binding, entry, stores, gateway):
    """Pure strict admission. Pins alone DO NOT suppress 10.1 profile failover.

    Require agent-local auth order containing only the dedicated profile, with
    no shared duplicate or direct provider route. Never change main's auth order.
    """
    b = validate(binding)
    host = host_profile(b.get('system', 'sentry-ser5'))
    home = Path(host['openclaw_home'])
    require(isinstance(entry, dict) and isinstance(stores, list) and len(stores) == 2
            and all(isinstance(s, dict) and isinstance(s.get('profiles'), dict) for s in stores), 'invalid_runtime_snapshot')
    expected = dict(sessionId=b['session_id'], lifecycleRevision=b['lifecycle_revision'],
                    providerOverride=b['provider'], modelOverride=b['model'], modelOverrideSource='user',
                    authProfileOverride=b['profile_id'], authProfileOverrideSource='user',
                    agentRuntimeOverride='openclaw', sendPolicy='deny',
                    inheritedToolPolicyVersion=1, inheritedToolDeny=['*'], toolOverrides={'webSearch': False})
    require(all(type(entry.get(k)) is type(v) and entry[k] == v for k,v in expected.items()), 'session_binding_or_restrictions_drift')
    require(not any(entry.get(k) for k in ('modelOverrideFallbackOriginProvider', 'modelOverrideFallbackOriginModel',
                                         'fallbackNoticeSelectedModel', 'fallbackNoticeActiveModel', 'acp', 'acpSession')),
            'ambiguous_session_route')
    require(hashlib.sha256(gateway).hexdigest() == b['gateway_config_sha256'], 'gateway_config_drift')
    cfg = decode(gateway)
    g = cfg.get('gateway', {})
    require(g.get('bind') == 'loopback' and g.get('port') == 18789 and g.get('auth', {}).get('mode') == 'token'
            and isinstance(g['auth'].get('token'), str) and bool(g['auth']['token']), 'unsupported_gateway_auth')
    # Built-in provider route only. Custom provider API keys, aliases and proxy
    # routes require a separate review; this is not a general provider router.
    require(b['provider'] not in cfg.get('models', {}).get('providers', {}), 'custom_provider_route_unreviewed')
    require(b['provider'] in ('anthropic', 'xai', 'openai'), 'provider_contract_unreviewed')
    agents = cfg.get('agents', {})
    agent = agents.get('entries', {}).get(AGENT, {})
    require(set(agents.get('entries', {})) == {'main', AGENT}
            and agents['entries']['main'].get('heartbeat') == {}
            and agents.get('defaults', {}).get('heartbeat', {}).get('every') == '6h', 'heartbeat_preservation_unverified')
    require('list' not in agents and agent.get('model') == {'primary': b['provider']+'/'+b['model'], 'fallbacks': []}
            and agent.get('tools', {}).get('deny') == ['*']
            and agent.get('heartbeat') == {'every': '0m'}
            and agent.get('agentDir') == str(home/f'agents/{AGENT}/agent')
            and agent.get('workspace') == str(home/'workspace-bmes-diagnostic'), 'dedicated_agent_contract_drift')
    require(isinstance(stores[0].get('order'), dict) and stores[0]['order'].get(b['provider']) == [b['profile_id']], 'missing_local_single_profile_order')
    require(b['profile_id'] not in stores[1].get('profiles', {}), 'ambiguous_shared_profile')
    candidates = []
    for store in stores:
        require(isinstance(store, dict) and isinstance(store.get('profiles', {}), dict), 'invalid_profile_store')
        for ident, profile in store.get('profiles', {}).items():
            if ident == b['profile_id']:
                candidates.append((ident, profile))
    require(len(candidates) == 1 and candidates[0][0] == b['profile_id'], 'missing_or_ambiguous_profile')
    ident, profile = candidates[0]
    require(profile.get('provider') == b['provider'] and profile.get('type') == 'api_key'
            and set(profile) == {'provider', 'type', 'key'}
            and isinstance(profile.get('key'), str) and len(profile['key'].strip()) >= 16
            and not any(k in profile for k in ('keyRef', 'token', 'tokenRef', 'access', 'refresh', 'authFlow')),
            'unsupported_credential_binding')
    require(digest(profile) == b['credential_sha256'], 'credential_binding_drift')
    # The reviewed runtime gives agent-local order precedence over shared and
    # config orders. Production profiles may remain present but are excluded.
    metadata = cfg.get('auth', {}).get('profiles', {}).get(b['profile_id'])
    require(metadata is None or (metadata.get('provider') == b['provider'] and metadata.get('mode') == 'api_key'),
            'configured_profile_conflict')
    return {**{k: b[k] for k in ('contract', 'runtime_version', 'agent_id', 'session_key', 'session_id',
                                'lifecycle_revision', 'provider', 'model', 'profile_id', 'agent_runtime')},
            **{k: host[k] for k in ('system', 'user', 'home')}}


@contextlib.contextmanager
def readonly(path):
    with contextlib.closing(sqlite3.connect(path.as_uri()+'?mode=ro', uri=True, timeout=2)) as db:
        db.execute('PRAGMA query_only=ON')
        db.execute('BEGIN')
        yield db


def inspect(binding, home=None, package=None, contract=None):
    validate(binding)
    host = host_profile(binding.get('system', 'sentry-ser5'))
    home = Path(home) if home is not None else Path(host['openclaw_home'])
    package = Path(package) if package is not None else Path(host['package_root'])
    runtime = verify_contract(package, contract)
    with readonly(home/f'agents/{AGENT}/agent/openclaw-agent.sqlite') as db:
        row = db.execute('SELECT current_session_id,entry_valid,entry_json FROM session_nodes WHERE session_key=?', (SESSION,)).fetchone()
        require(row is not None and row[0] == binding['session_id'] and row[1] == 1, 'missing_session')
        require(db.execute('SELECT 1 FROM session_windows WHERE session_id=? AND session_key=?', (row[0], SESSION)).fetchone(), 'missing_session_window')
        entry = decode(row[2])
        row = db.execute("SELECT store_json FROM auth_profile_store WHERE store_key='primary'").fetchone()
        local = decode(row[0]) if row else {}
        row = db.execute("SELECT state_json FROM auth_profile_state WHERE state_key='primary'").fetchone()
        require(row is not None, 'missing_agent_auth_order_state')
        local['order'] = decode(row[0]).get('order', {})
    with readonly(home/'state/openclaw.sqlite') as db:
        owner = db.execute("SELECT value_json FROM config_machine_state WHERE state_key='auth.sharedStore'").fetchone()
        require(owner is not None and decode(owner[0]) == {'location': 'state-db'}, 'unsupported_auth_store_owner')
        row = db.execute("SELECT value_json FROM config_machine_state WHERE state_key='authProfiles.store'").fetchone()
        shared = decode(row[0]) if row else {}
    checked = verify_snapshot(binding, entry, [local, shared], (home/'openclaw.json').read_bytes())
    return {**checked, **runtime, 'binding_sha256': digest(binding), 'valid': True}


def check_file(path, expected_digest=None):
    path = Path(path)
    require(path.is_absolute() and not path.is_symlink(), 'unsafe_binding_path')
    st = path.stat()
    require(st.st_uid == 0 and not st.st_mode & 0o022, 'binding_not_root_owned')
    binding = decode(path.read_bytes())
    require_actual_account(binding.get('system', 'sentry-ser5'))
    if expected_digest is not None:
        require(digest(binding) == expected_digest, 'binding_file_drift')
    return inspect(binding)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument('--binding')
    group.add_argument('--runtime-only', action='store_true')
    p.add_argument('--expected-digest')
    p.add_argument('--system', choices=['sentry-ser5', 'argus-ser5'], default='sentry-ser5',
                   help='Reviewed host for a read-only runtime-only check; bindings select their own host.')
    args = p.parse_args()
    try:
        if args.runtime_only:
            host = require_actual_account(args.system)
            print(json.dumps({**verify_contract(Path(host['package_root'])), 'system': args.system,
                              'runtime_verified': True, 'binding_verified': False}, sort_keys=True))
            return 0
        print(json.dumps(check_file(args.binding, args.expected_digest), sort_keys=True))
        return 0
    except (ValueError, KeyError, TypeError, AttributeError, OSError, sqlite3.Error):
        # Never reflect credential, SQL, model or raw configuration values.
        print('{"valid":false,"reason":"runtime_or_binding_check_failed"}')
        return 1


if __name__ == '__main__':
    sys.exit(main())
