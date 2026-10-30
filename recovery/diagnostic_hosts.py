"""Reviewed diagnostic hosts only; this grants no recording or repair authority.

Keep paths in source rather than accepting arbitrary homes/executables from a job.
Existing Sentry bindings without a system retain their historical Sentry meaning.
Argus must name its system explicitly and uses a distinct credential profile.
"""
import os
import pwd


def host_profile(system='sentry-ser5'):
    hosts = {
        'sentry-ser5': ('bmess-ii', 'bmess2', 'sentry'),
        'argus-ser5': ('bmesecurity', 'bmesecurity-SER', 'argus'),
    }
    if system not in hosts:
        raise ValueError('unsupported_diagnostic_host')
    user, hostname, label = hosts[system]
    home = '/home/' + user
    return {
        'system': system, 'user': user, 'uid': 1000, 'hostname': hostname,
        'home': home, 'openclaw_home': home + '/.openclaw',
        'package_root': home + '/.npm-global/lib/node_modules/openclaw',
        'gateway_config': home + '/.openclaw/openclaw.json',
        'profile_id': 'anthropic:bmes-' + label + '-diagnostic',
        'agent_id': 'bmes-diagnostic',
        'session_key': 'agent:bmes-diagnostic:subagent:bmes-recovery-diagnostics',
        'diagnostic_parent': home + '/diagnostic-candidates',
    }


def require_actual_account(system):
    host = host_profile(system)
    account = pwd.getpwuid(os.getuid())
    if (os.getuid() != host['uid'] or account.pw_name != host['user']
            or account.pw_dir != host['home'] or os.uname().nodename != host['hostname']):
        raise ValueError('diagnostic_host_account_mismatch')
    return host
