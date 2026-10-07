"""Strict field evidence shared by receiver, field guard and readiness gate.

This checks recording evidence. Live viewing still needs independent evidence
or the separate employee checklist; recent footage never proves live access.
No credentials are read and no recorder settings or video files are changed.
"""
import datetime as dt
import json
import math
from pathlib import Path

POLICY_PATH = Path('/etc/ddk-watchtower/blue-field-policy.json')
MAX_FUTURE_SECONDS = 30


def now():
    return dt.datetime.now(dt.timezone.utc)


def stamp():
    return now().replace(microsecond=0).isoformat().replace('+00:00', 'Z')


def parsed(value):
    if not isinstance(value, str):
        raise ValueError('timestamp must be a string')
    result = dt.datetime.fromisoformat(value.replace('Z', '+00:00'))
    if result.tzinfo is None:
        raise ValueError('timestamp must include timezone')
    return result.astimezone(dt.timezone.utc)


def age(value, current=None):
    seconds = ((current or now()) - parsed(value)).total_seconds()
    if seconds < -MAX_FUTURE_SECONDS:
        raise ValueError('timestamp is in the future')
    return max(0, seconds)


def number(value):
    return (type(value) in (int, float) and math.isfinite(value))


def load_policy():
    value = json.loads(POLICY_PATH.read_bytes())
    if not isinstance(value, dict):
        raise ValueError('policy must be an object')
    return value


def camera_mapping(system_policy):
    """The installed readiness workflow has four numbered camera slots."""
    mappings = system_policy.get('cameras') if isinstance(system_policy, dict) else None
    if not isinstance(mappings, list) or len(mappings) != 4:
        raise ValueError('expected camera policy must contain four slots')
    result = {}
    for mapping in mappings:
        if not isinstance(mapping, dict):
            raise ValueError('invalid camera mapping')
        slot, agent_id = mapping.get('slot'), mapping.get('agent_id')
        # Existing policies may use numeric strings; do not accept booleans/fractions.
        if isinstance(slot, bool) or isinstance(agent_id, bool):
            raise ValueError('invalid camera identifier')
        if str(slot) not in ('1', '2', '3', '4') or not str(agent_id).isdigit():
            raise ValueError('invalid camera identifier')
        slot, agent_id = int(slot), int(agent_id)
        if slot in result or agent_id <= 0 or agent_id in result.values():
            raise ValueError('duplicate camera mapping')
        result[slot] = agent_id
    if set(result) != {1, 2, 3, 4}:
        raise ValueError('missing expected camera slot')
    return result


def fresh_limit(policy):
    value = policy.get('report_fresh_seconds', 180)
    if not number(value) or not 30 <= value <= 600:
        raise ValueError('invalid report freshness policy')
    return value


def evaluate(payload, policy=None, current=None):
    """Never accept truthy strings or absent evidence as a pass."""
    issues = []
    current = current or now()
    if not isinstance(payload, dict):
        return 'degraded', ['field report is not an object']
    if payload.get('measurement_version') == 3:
        try:
            from recovery.normal_evidence import assess
            supplied = load_policy() if policy is None else policy
            expected = supplied.get('normal_recording', supplied)
            states = assess(payload, expected, current.timestamp())
            issues = ['Camera ' + str(i) + ' recording evidence ' + s for i, s in states.items() if s != 'recording']
            return ('healthy' if not issues else 'degraded'), issues
        except (ImportError, KeyError, TypeError, ValueError):
            return 'degraded', ['normal recording evidence unavailable']
    try:
        policy = load_policy() if policy is None else policy
        limit = fresh_limit(policy)
        system_policy = policy.get('systems', {}).get(payload.get('system_id'))
        mapping = camera_mapping(system_policy)
    except (OSError, ValueError, TypeError, AttributeError):
        return 'degraded', ['expected camera policy unavailable or invalid']
    try:
        if age(payload.get('observed_at'), current) > limit:
            issues.append('field evidence is stale')
    except (ValueError, TypeError, OverflowError):
        issues.append('field evidence timestamp invalid or future')

    agent = payload.get('agent')
    agent = agent if isinstance(agent, dict) else {}
    if agent.get('process_alive') is not True:
        issues.append('Agent DVR process not running or unverified')
    if agent.get('http_ok') is not True:
        issues.append('Agent DVR HTTP unavailable or unverified')

    storage = payload.get('storage')
    storage = storage if isinstance(storage, dict) else {}
    free = storage.get('free_percent')
    if not number(free) or not 0 <= free <= 100:
        issues.append('disk free space unverified')
    elif free < 10:
        issues.append('disk space below threshold')
    # A matching local baseline is useful, but must not be described as an
    # approved storage plan until the operator confirms the intended disk.
    if storage.get('mount_verified') is not True:
        issues.append('recording disk identity unverified or changed')
    if storage.get('baseline_confirmed') is not True:
        issues.append('intended recording disk not confirmed')

    raw_cameras = payload.get('cameras')
    cameras = {}
    if not isinstance(raw_cameras, list) or len(raw_cameras) > 64:
        issues.append('camera evidence missing or invalid')
        raw_cameras = []
    for camera in raw_cameras:
        if not isinstance(camera, dict):
            issues.append('invalid camera evidence entry')
            continue
        ident = camera.get('id')
        if isinstance(ident, bool) or not str(ident).isdigit():
            issues.append('invalid camera identifier')
            continue
        ident = int(ident)
        if ident in cameras:
            issues.append('duplicate camera evidence identifier')
        cameras[ident] = camera
    for slot, ident in sorted(mapping.items()):
        label = f'Camera {slot} (Agent ID {ident})'
        camera = cameras.get(ident)
        if camera is None:
            issues.append(label + ' missing')
            continue
        if camera.get('active') is not True:
            issues.append(label + ' disabled or active state unverified')
        if camera.get('recording_enabled') is not True:
            issues.append(label + ' recording disabled or unverified')
        if camera.get('recording_fresh') is not True:
            issues.append(label + ' recording stale or unverified')
        if camera.get('growing') is not True:
            issues.append(label + ' file growth not verified')
        if camera.get('playback_verified') is not True:
            issues.append(label + ' playback sample not verified')
        else:
            try:
                # Completed clips may be up to the configured segment length
                # old. The playback check itself must be current.
                if age(camera.get('playback_checked_at'), current) > limit:
                    issues.append(label + ' playback check stale')
            except (ValueError, TypeError, OverflowError):
                issues.append(label + ' playback check timestamp invalid')
        if camera.get('live_verified') is False:
            issues.append(label + ' live view check failed')
    return ('healthy' if not issues else 'degraded'), list(dict.fromkeys(issues))


def current_evidence(conn, system, policy=None):
    """Re-evaluate stored payloads; old receiver verdicts are not sufficient."""
    try:
        row = conn.execute('SELECT payload_json FROM blue_field_current WHERE system_id=?',
                           (system,)).fetchone()
        if row is None:
            return False, ['no field report received']
        payload = json.loads(row[0])
        if not isinstance(payload, dict) or payload.get('system_id') != system:
            return False, ['field report identity mismatch']
        state, issues = evaluate(payload, policy)
        return state == 'healthy', issues
    except (OSError, ValueError, TypeError, AttributeError):
        return False, ['field report or policy unreadable']
    except Exception as exc:
        # Missing field tables must block approval too, without hiding a fault.
        return False, ['field evidence unavailable: ' + type(exc).__name__]


def invalidate_active(conn, system):
    """Withdraw active setup evidence; retain completed setup history."""
    cycle = conn.execute('SELECT cycle_id FROM blue_setup_cycles WHERE system_name=? '
                         'AND completed_at IS NULL ORDER BY id DESC LIMIT 1', (system,)).fetchone()
    if not cycle:
        return
    cycle_id = cycle[0]
    conn.execute("UPDATE blue_readiness_checks SET status='FAIL', source='field_reporter', "
                 "updated_at=?, updated_by=? WHERE cycle_id=? AND system_name=? AND "
                 "(check_key LIKE 'recording_%_growing' OR "
                 "(check_key LIKE 'camera_%_live' AND source='field_reporter'))",
                 (stamp(), 'auto:' + system, cycle_id, system))
    conn.execute('DELETE FROM blue_confirmations WHERE cycle_id=? AND system_name=?',
                 (cycle_id, system))
    conn.commit()
