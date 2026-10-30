"""Pure, inactive-by-default Argus boot-inventory qualification.

The caller must authenticate collector reports and protect durable state. Receipt
flags are an explicit trusted-ingress boundary, not authentication performed here.
No host access, clocks, timers, writes, approval records, or live collector wiring.
Inventory formation is independent of playable recording confidence. MP4 may not
have a completed playable segment during the five-minute inventory gate. Neither
result establishes physical scene suitability or a fault-free video timeline.
"""
import copy
import datetime as dt
import hashlib
import json
import math
import re
import uuid


DEFAULT_POLICY = {
    'mode': 'disabled', 'policy_status': 'PROPOSED', 'approval': False,
    'system': 'argus-ser5', 'qualification_delay_seconds': 300,
    'startup_capture_window_seconds': 120, 'report_fresh_seconds': 180, 'media_fresh_seconds': 1200,
    'min_devices': 4, 'max_devices': 5, 'max_views_per_device': 2,
    'max_total_views': 6, 'max_dual_view_devices': 1,
    'minimum_free_percent': 10,
    'collector_sha256': None, 'host_sha256': None, 'storage_sha256': None,
    'inventory_sha256': None, 'observation_deployment_id': None,
    'operational_state': 'DEPLOYED', 'operational_state_changed_at': None,
}
WARNING_CATEGORIES = {'timestamp', 'truncated_container', 'corrupt_video', 'missing_parameter_set', 'other'}


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                    allow_nan=False).encode()).hexdigest()


def _require(condition, reason):
    if not condition:
        raise ValueError(reason)


def _number(value):
    return type(value) in (int, float) and math.isfinite(value)


def _hash(value):
    return isinstance(value, str) and re.fullmatch('[0-9a-f]{64}', value) is not None


def _uuid(value):
    try:
        return isinstance(value, str) and str(uuid.UUID(value)) == value
    except (ValueError, AttributeError):
        return False


def _state_timestamp(value):
    try:
        parsed = dt.datetime.fromisoformat(value)
        return parsed.tzinfo is not None and parsed.utcoffset().total_seconds() == 0
    except (ValueError, TypeError, AttributeError):
        return False


def _policy(policy):
    _require(isinstance(policy, dict), 'invalid_policy')
    _require(policy.get('mode') == 'observe' and policy.get('policy_status') == 'APPROVED'
             and policy.get('approval') is True, 'policy_inactive')
    _require(policy.get('system') == 'argus-ser5' and policy.get('qualification_delay_seconds') == 300,
             'unsupported_scope_or_gate')
    _require(type(policy.get('min_devices')) is int and 1 <= policy['min_devices'] <= 5
             and policy.get('max_devices') == 5 and policy.get('max_views_per_device') == 2,
             'unresolved_device_policy')
    _require(policy.get('max_total_views') == 6 and policy.get('max_dual_view_devices') == 1,
             'unresolved_view_policy')
    _require(_number(policy.get('minimum_free_percent')) and 0 <= policy['minimum_free_percent'] <= 100,
             'unresolved_storage_policy')
    for name, maximum in [('startup_capture_window_seconds', 300), ('report_fresh_seconds', 180), ('media_fresh_seconds', 1200)]:
        _require(_number(policy.get(name)) and 0 < policy[name] <= maximum, 'invalid_time_policy')
    for name in ('collector_sha256', 'host_sha256', 'storage_sha256', 'inventory_sha256'):
        _require(_hash(policy.get(name)), 'missing_identity_binding')
    _require(_uuid(policy.get('observation_deployment_id')), 'missing_observation_binding')
    _require(policy.get('operational_state') == 'DEPLOYED'
             and _state_timestamp(policy.get('operational_state_changed_at')), 'missing_actual_operational_binding')
    _require('cycle_id' not in policy, 'human_cycle_must_not_be_synthesized')


def _state(state, policy):
    if state is None:
        return
    _require(isinstance(state, dict) and type(state.get('schema_version')) is int and state['schema_version'] == 2
             and state.get('policy_sha256') == digest(policy), 'state_or_policy_drift')
    _require(_uuid(state.get('boot_id')) and _number(state.get('boot_started_at'))
             and _number(state.get('first_checkin_at'))
             and state['first_checkin_at'] >= state['boot_started_at']
             and state.get('qualification_due_at') == state['first_checkin_at'] + 300,
             'invalid_immutable_boot_gate')
    _require(state.get('baseline') is None or state['baseline'] == state.get('boot_inventory'),
             'baseline_changed_during_boot')
    _require(type(state.get('last_sequence')) is int and state['last_sequence'] > 0
             and _number(state.get('last_observed_at')) and _number(state.get('last_received_at'))
             and state['boot_started_at'] < state['last_observed_at'] <= state['last_received_at']
             and state['first_checkin_at'] <= state['last_received_at']
             and _hash(state.get('last_report_sha256')), 'invalid_durable_observation')
    _require(isinstance(state.get('last_samples'), dict) and len(state['last_samples']) <= 6
             and all(_hash(key) and isinstance(sample, dict)
                     and sample.get('status') in {'sampled_recording', 'unknown'}
                     for key, sample in state['last_samples'].items()), 'invalid_durable_samples')
    captured = state.get('boot_inventory')
    if captured is not None:
        _require(isinstance(captured, dict) and policy['min_devices'] <= len(captured) <= 5
                 and all(_hash(device) and isinstance(views, list) and 1 <= len(views) <= 2
                         and all(_hash(view) for view in views) and views == sorted(set(views))
                         for device, views in captured.items())
                 and sum(len(v) for v in captured.values()) == len({v for vs in captured.values() for v in vs})
                 and sum(len(v) for v in captured.values()) <= policy['max_total_views']
                 and sum(len(v) == 2 for v in captured.values()) <= policy['max_dual_view_devices']
                 and state.get('boot_inventory_sha256') == digest(captured)
                 and _hash(state.get('boot_capture_report_sha256'))
                 and _number(state.get('boot_capture_observed_at'))
                 and state['boot_started_at'] < state['boot_capture_observed_at']
                 <= state['boot_started_at'] + policy['startup_capture_window_seconds'], 'invalid_boot_capture_state')
    if state.get('baseline') is not None:
        _require(_number(state.get('baseline_established_at'))
                 and state['qualification_due_at'] <= state['baseline_established_at'] <= state['last_received_at'],
                 'invalid_baseline_time')


def _observation(envelope, policy, now):
    _require(isinstance(envelope, dict), 'missing_observation')
    report, receipt = envelope['report'], envelope['receipt']
    _require(isinstance(report, dict) and isinstance(receipt, dict), 'invalid_observation')
    _require(receipt.get('authenticated') is True and receipt.get('source') == 'trusted_collector'
             and receipt.get('collector_sha256') == policy['collector_sha256']
             and receipt.get('report_sha256') == digest(report), 'untrusted_or_uncorrelated_report')
    _require(type(report.get('schema_version')) is int and report['schema_version'] == 1 and report.get('system') == policy['system']
             and report.get('evidence_kind') == 'real-recording-measurement'
             and report.get('boot_identity_verified') is True
             and report.get('device_mapping_verified') is True, 'unverified_report_identity')
    for key in ('collector_sha256', 'host_sha256', 'storage_sha256', 'inventory_sha256',
                'observation_deployment_id', 'operational_state', 'operational_state_changed_at'):
        _require(report.get(key) == policy[key], 'report_binding_mismatch')
    _require(_uuid(report.get('boot_id')) and type(report.get('sequence')) is int
             and report['sequence'] > 0, 'invalid_boot_or_sequence')
    boot, start, observed, received = (report.get('boot_started_at'), report.get('measurement_started_at'),
                                      report.get('observed_at'), receipt.get('received_at'))
    _require(all(_number(t) for t in (boot, start, observed, received, now))
             and 0 < boot <= start < observed <= received <= now
             and observed - start <= 90 and now - observed <= policy['report_fresh_seconds'],
             'stale_future_or_incomplete_time')
    devices = report.get('devices')
    _require(isinstance(devices, list) and len(devices) <= 5, 'unsupported_device_count')
    storage = report.get('storage')
    _require(isinstance(storage, dict) and set(storage) == {'mount_verified', 'free_percent', 'available_bytes', 'total_bytes'}
             and type(storage['mount_verified']) is bool, 'invalid_storage_measurement')
    values = [storage[k] for k in ('free_percent', 'available_bytes', 'total_bytes')]
    _require(all(value is None for value in values) or all(_number(value) for value in values), 'incomplete_storage_measurement')
    if all(_number(value) for value in values):
        free, available, total = values
        _require(total > 0 and 0 <= available <= total and abs(free - 100 * available / total) <= .01,
                 'inconsistent_storage_measurement')
    storage_complete = (storage['mount_verified'] and all(_number(value) for value in values)
                        and storage['free_percent'] >= policy['minimum_free_percent'])
    mapping, view_ids, complete, present, samples = {}, set(), True, True, {}
    for device in devices:
        _require(isinstance(device, dict) and _hash(device.get('device_id'))
                 and device['device_id'] not in mapping, 'ambiguous_device_identity')
        views = device.get('views')
        _require(isinstance(views, list) and 1 <= len(views) <= 2, 'unsupported_view_count')
        current = []
        for view in views:
            _require(isinstance(view, dict) and _hash(view.get('view_id'))
                     and view['view_id'] not in view_ids, 'ambiguous_view_identity')
            view_ids.add(view['view_id']); current.append(view['view_id'])
            measured = view.get('growth_measured') is True and type(view.get('growth_bytes')) is int and view['growth_bytes'] > 0
            playable = view.get('decode_verified') is True and type(view.get('decoded_frames')) is int and view['decoded_frames'] > 0
            media = view.get('media_observed_at')
            _require(media is None or _number(media) and 0 < media <= observed, 'future_or_invalid_media_time')
            _require('source_observed' not in view or type(view['source_observed']) is bool, 'invalid_source_presence')
            fresh_media = _number(media) and boot <= media <= observed and now - media <= policy['media_fresh_seconds']
            recording_policy = view.get('recording_policy')
            _require(recording_policy in {'continuous', 'other', 'unknown'}, 'invalid_recording_policy')
            present = present and view.get('identity_observed') is True
            warnings = view.get('warning_counts', {})
            _require(isinstance(warnings, dict) and set(warnings) <= WARNING_CATEGORIES
                     and all(type(n) is int and 0 <= n <= 1000000 for n in warnings.values()), 'invalid_warning_counts')
            diagnostic_categories = view.get('diagnostic_categories', {})
            _require(isinstance(diagnostic_categories, dict)
                     and set(diagnostic_categories) <= {'sei_truncated', 'repeated_diagnostic_lines'}
                     and all(type(n) is int and 0 <= n <= 1000000 for n in diagnostic_categories.values()),
                     'invalid_diagnostic_categories')
            healthy = (measured and playable and fresh_media and view.get('identity_observed') is True
                       and view.get('recording_now') is True
                       and not diagnostic_categories.get('sei_truncated', 0)
                       and not any(value for category, value in warnings.items() if category != 'timestamp'))
            complete = complete and healthy and recording_policy == 'continuous'
            samples[view['view_id']] = {'status': 'sampled_recording' if healthy else 'unknown',
                'growth_measured': measured, 'playable_and_fresh': playable and fresh_media,
                'recording_now': view.get('recording_now'),
                'source_observed': view.get('source_observed'),
                'continuous_policy_verified': recording_policy == 'continuous',
                'growth_bytes': view.get('growth_bytes'), 'decoded_frames': view.get('decoded_frames'),
                'media_observed_at': media if _number(media) else None, 'warning_counts': warnings,
                'diagnostic_categories': diagnostic_categories}
        mapping[device['device_id']] = sorted(current)
    _require(len(view_ids) <= policy['max_total_views']
             and sum(len(v) == 2 for v in mapping.values()) <= policy['max_dual_view_devices'],
             'unsupported_multi_view_inventory')
    complete = bool(complete and storage_complete and policy['min_devices'] <= len(mapping) <= policy['max_devices'])
    inventory_complete = bool(present and report.get('inventory_complete') is True
                              and policy['min_devices'] <= len(mapping) <= policy['max_devices'])
    return report, receipt, dict(sorted(mapping.items())), complete, inventory_complete, samples


def _difference(expected, current):
    expected, current = expected or {}, current or {}
    return {'missing_devices': sorted(set(expected) - set(current)),
            'extra_devices': sorted(set(current) - set(expected)),
            'changed_views': {device: {'missing': sorted(set(expected[device]) - set(current[device])),
                                       'extra': sorted(set(current[device]) - set(expected[device]))}
                              for device in sorted(set(expected) & set(current))
                              if expected[device] != current[device]}}


def _result(state, status, reason, **extra):
    return {'state': state, 'status': status, 'reason': reason,
            'baseline_established': bool(isinstance(state, dict) and state.get('baseline') is not None),
            'inventory_status': 'frozen' if isinstance(state, dict) and state.get('baseline') is not None else 'unknown',
            'current_view_measurements': state.get('last_samples', {}) if isinstance(state, dict) else {},
            'storage_measurement': state.get('last_storage') if isinstance(state, dict) else None,
            'claim': 'sampled recording only; no continuity, recovery, scene, or human approval proof', **extra}


def invalidate_samples(state):
    """Keep prior measurements as audit data, but never show cached confidence."""
    samples = state.get('last_samples') if isinstance(state, dict) else None
    if isinstance(samples, dict):
        state['last_samples'] = {key: dict(value, status='unknown') for key, value in samples.items()
                                 if isinstance(value, dict)}


def evaluate(policy, state, now):
    """Withdraw confidence on expiry even when no agent/report is responsive."""
    state = copy.deepcopy(state)
    try:
        _policy(policy); _state(state, policy)
        _require(_number(now), 'invalid_evaluation_time')
        if not state:
            return _result(None, 'unknown', 'no_authenticated_boot_capture')
        observed = state.get('last_observed_at')
        _require(_number(observed) and observed <= now
                 and now - observed <= policy['report_fresh_seconds'], 'evidence_expired_or_future')
        missing_media = expired_media = False
        for sample in state.get('last_samples', {}).values():
            missing = not _number(sample.get('media_observed_at'))
            expired = not missing and now - sample['media_observed_at'] > policy['media_fresh_seconds']
            missing_media |= missing
            expired_media |= expired
            if missing or expired:
                sample.update(status='unknown', playable_and_fresh=False)
        # A missing sample is not an expired sample, and neither establishes or
        # replaces the reason an inventory was never qualified. Still withdraw
        # each affected view's confidence before returning that original reason.
        if state.get('last_status') != 'qualified_sampled' or state.get('baseline') is None:
            return _result(state, 'unknown', state.get('last_reason', 'not_qualified'))
        if missing_media:
            return _result(state, 'unknown', 'incomplete_recording_evidence')
        if expired_media:
            return _result(state, 'unknown', 'playable_media_expired')
        return _result(state, 'qualified_sampled', 'fresh_exact_boot_inventory')
    except (ValueError, KeyError, TypeError, OverflowError) as error:
        reason = str(error) if isinstance(error, ValueError) else 'invalid_policy_or_state'
        invalidate_samples(state)
        return _result(state, 'unknown', reason)


def advance(policy, state, envelope, now):
    """Consume one report without mutating caller state or doing any I/O.

    Persist returned state atomically in protected storage before using its status.
    A process restart loads that same state; it must not call this with an empty
    state to renew a boot gate. A new boot returns the preceding state separately
    for the caller's retained audit. The same boot never shrinks its inventory.
    """
    current = copy.deepcopy(state)
    try:
        _policy(policy); _state(current, policy)
        report, receipt, mapping, complete, inventory_complete, samples = _observation(envelope, policy, now)
        prior = None
        if current and report['boot_id'] != current['boot_id']:
            _require(report['boot_started_at'] > current['boot_started_at'], 'old_boot_replayed')
            prior, current = current, None
        if current is None:
            current = {'schema_version': 2, 'policy_sha256': digest(policy), 'boot_id': report['boot_id'],
                       'boot_started_at': report['boot_started_at'], 'first_checkin_at': receipt['received_at'],
                       'qualification_due_at': receipt['received_at'] + 300, 'boot_inventory': None,
                       'baseline': None, 'last_sequence': 0, 'last_observed_at': report['boot_started_at'],
                       'last_received_at': report['boot_started_at']}
        _require(report['boot_started_at'] == current['boot_started_at'], 'boot_timestamp_drift')
        _require(report['sequence'] > current['last_sequence']
                 and report['observed_at'] > current['last_observed_at']
                 and receipt['received_at'] > current['last_received_at'], 'replayed_or_out_of_order_report')
        current.update(last_sequence=report['sequence'], last_observed_at=report['observed_at'],
                       last_received_at=receipt['received_at'], last_report_sha256=receipt['report_sha256'],
                       last_samples=samples, last_storage=report['storage'])
        if current['boot_inventory'] is None and inventory_complete and (
                report['observed_at'] <= current['boot_started_at'] + policy['startup_capture_window_seconds']):
            current['boot_inventory'] = mapping
            current['boot_inventory_sha256'] = digest(mapping)
            current['boot_capture_report_sha256'] = receipt['report_sha256']
            current['boot_capture_observed_at'] = report['observed_at']
        expected = current['baseline'] if current['baseline'] is not None else current['boot_inventory']
        differences = _difference(expected, mapping)
        if current['boot_inventory'] is None:
            status, reason = 'unknown', 'no_authenticated_boot_capture'
        elif mapping != expected:
            status, reason = 'unknown', 'device_or_view_set_changed'
        elif not inventory_complete:
            status, reason = 'unknown', 'incomplete_inventory_evidence'
        elif report['observed_at'] < current['qualification_due_at']:
            status, reason = 'unknown', 'five_minute_checkin_gate'
        else:
            if current['baseline'] is None:
                current['baseline'] = copy.deepcopy(current['boot_inventory'])
                current['baseline_established_at'] = receipt['received_at']
            status, reason = (('qualified_sampled', 'fresh_exact_boot_inventory') if complete
                              else ('unknown', 'incomplete_recording_evidence'))
        current.update(last_status=status, last_reason=reason)
        return _result(current, status, reason, differences=differences, previous_boot_state=prior)
    except (ValueError, KeyError, TypeError, OverflowError) as error:
        reason = str(error) if isinstance(error, ValueError) else 'malformed_observation'
        # A rejected observation cannot leave the caller holding cached healthy
        # confidence. Keep the frozen inventory and timing; a fresh report may
        # restore confidence, but a duplicate cannot qualify or renew the gate.
        if isinstance(current, dict) and isinstance(policy, dict) and policy.get('mode') != 'disabled':
            current.update(last_status='unknown', last_reason=reason)
            invalidate_samples(current)
        return _result(current, 'unknown', reason)
