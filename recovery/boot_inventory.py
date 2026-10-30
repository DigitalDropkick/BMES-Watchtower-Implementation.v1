"""Pure, inactive-by-default Argus boot-inventory qualification.

The caller must authenticate collector reports and protect durable state. Receipt
flags are an explicit trusted-ingress boundary, not authentication performed here.
No host access, clocks, timers, writes, approval records, or live collector wiring.
Qualified means sampled recording evidence for the frozen device/view inventory;
it does not establish physical scene suitability or a fault-free video timeline.
"""
import copy
import hashlib
import json
import math
import re
import uuid


DEFAULT_POLICY = {
    'mode': 'disabled', 'policy_status': 'PROPOSED', 'approval': False,
    'system': 'argus-ser5', 'qualification_delay_seconds': 300,
    'startup_capture_window_seconds': 120, 'report_fresh_seconds': 180,
    'min_devices': 4, 'max_devices': 5, 'max_views_per_device': 2,
    'max_total_views': 6, 'max_dual_view_devices': 1,
    'collector_sha256': None, 'host_sha256': None, 'storage_sha256': None,
    'inventory_sha256': None, 'cycle_id': None,
}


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
    return isinstance(value, str) and str(uuid.UUID(value)) == value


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
    for name, maximum in [('startup_capture_window_seconds', 300), ('report_fresh_seconds', 180)]:
        _require(_number(policy.get(name)) and 0 < policy[name] <= maximum, 'invalid_time_policy')
    for name in ('collector_sha256', 'host_sha256', 'storage_sha256', 'inventory_sha256'):
        _require(_hash(policy.get(name)), 'missing_identity_binding')
    _require(_uuid(policy.get('cycle_id')), 'missing_cycle_binding')


def _state(state, policy):
    if state is None:
        return
    _require(isinstance(state, dict) and type(state.get('schema_version')) is int and state['schema_version'] == 1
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
    for key in ('collector_sha256', 'host_sha256', 'storage_sha256', 'inventory_sha256', 'cycle_id'):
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
    mapping, view_ids, complete = {}, set(), True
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
            complete = complete and measured and playable and _number(media) and start <= media <= observed
        mapping[device['device_id']] = sorted(current)
    _require(len(view_ids) <= policy['max_total_views']
             and sum(len(v) == 2 for v in mapping.values()) <= policy['max_dual_view_devices'],
             'unsupported_multi_view_inventory')
    complete = bool(complete and policy['min_devices'] <= len(mapping) <= policy['max_devices'])
    return report, receipt, dict(sorted(mapping.items())), complete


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
            'claim': 'sampled recording inventory only', **extra}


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
        if state.get('last_status') != 'qualified_sampled' or state.get('baseline') is None:
            return _result(state, 'unknown', state.get('last_reason', 'not_qualified'))
        return _result(state, 'qualified_sampled', 'fresh_exact_boot_inventory')
    except (ValueError, KeyError, TypeError, OverflowError) as error:
        reason = str(error) if isinstance(error, ValueError) else 'invalid_policy_or_state'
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
        report, receipt, mapping, complete = _observation(envelope, policy, now)
        prior = None
        if current and report['boot_id'] != current['boot_id']:
            _require(report['boot_started_at'] > current['boot_started_at'], 'old_boot_replayed')
            prior, current = current, None
        if current is None:
            current = {'schema_version': 1, 'policy_sha256': digest(policy), 'boot_id': report['boot_id'],
                       'boot_started_at': report['boot_started_at'], 'first_checkin_at': receipt['received_at'],
                       'qualification_due_at': receipt['received_at'] + 300, 'boot_inventory': None,
                       'baseline': None, 'last_sequence': 0, 'last_observed_at': report['boot_started_at'],
                       'last_received_at': report['boot_started_at']}
        _require(report['boot_started_at'] == current['boot_started_at'], 'boot_timestamp_drift')
        _require(report['sequence'] > current['last_sequence']
                 and report['observed_at'] > current['last_observed_at']
                 and receipt['received_at'] > current['last_received_at'], 'replayed_or_out_of_order_report')
        current.update(last_sequence=report['sequence'], last_observed_at=report['observed_at'],
                       last_received_at=receipt['received_at'], last_report_sha256=receipt['report_sha256'])
        if current['boot_inventory'] is None and complete and (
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
        elif not complete:
            status, reason = 'unknown', 'incomplete_recording_evidence'
        elif report['observed_at'] < current['qualification_due_at']:
            status, reason = 'unknown', 'five_minute_checkin_gate'
        else:
            if current['baseline'] is None:
                current['baseline'] = copy.deepcopy(current['boot_inventory'])
                current['baseline_established_at'] = receipt['received_at']
            status, reason = 'qualified_sampled', 'fresh_exact_boot_inventory'
        current.update(last_status=status, last_reason=reason)
        return _result(current, status, reason, differences=differences, previous_boot_state=prior)
    except (ValueError, KeyError, TypeError, OverflowError) as error:
        reason = str(error) if isinstance(error, ValueError) else 'malformed_observation'
        # A rejected observation cannot leave the caller holding cached healthy
        # confidence. Keep the frozen inventory and timing; a fresh report may
        # restore confidence, but a duplicate cannot qualify or renew the gate.
        if isinstance(current, dict) and isinstance(policy, dict) and policy.get('mode') != 'disabled':
            current.update(last_status='unknown', last_reason=reason)
        return _result(current, 'unknown', reason)
