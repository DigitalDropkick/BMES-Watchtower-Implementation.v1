"""Pure proposed config delta; never writes configuration or creates an agent.

10.1 treats the first explicit agent heartbeat as a replacement enrollment list.
Keep main explicitly enrolled with its unchanged inherited settings while disabling
the new diagnostic heartbeat. Both additions require future installation approval.
"""
from copy import deepcopy
from .diagnostic_binding import AGENT, HOME, require
from .diagnostic_hosts import host_profile


def proposed_config(current, system='sentry-ser5'):
    from pathlib import Path
    home = Path(host_profile(system)['openclaw_home'])
    entries = current.get('agents', {}).get('entries', {})
    require(set(entries) == {'main'} and 'list' not in current['agents'], 'roster_scope_drift')
    require(current['agents'].get('defaults', {}).get('heartbeat', {}).get('every') == '6h', 'heartbeat_scope_drift')
    require('heartbeat' not in entries['main'], 'heartbeat_enrollment_drift')
    result = deepcopy(current)
    result['agents']['entries']['main']['heartbeat'] = {}  # Preserve the entire inherited heartbeat, including prompt/route.
    result['agents']['entries'][AGENT] = {
        'agentDir': str(home/f'agents/{AGENT}/agent'),
        'workspace': str(home/'workspace-bmes-diagnostic'),
        'model': {'primary': 'anthropic/claude-sonnet-5-5', 'fallbacks': []},
        'tools': {'deny': ['*']}, 'heartbeat': {'every': '0m'},
    }
    return result
