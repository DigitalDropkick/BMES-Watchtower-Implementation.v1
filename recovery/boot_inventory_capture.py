"""Inactive pure adapter for a future authenticated, passive Argus boot roster.

No files, sockets, probes, timers, keys, installation or current-boot backfill.
The caller authenticates the collector before constructing the trusted receipt,
and atomically persists the returned boot_inventory state before using it.
"""
import copy

from . import boot_inventory as core


CONTRACT = 'argus-passive-boot-roster-v1'
DEFAULT_POLICY = {**core.DEFAULT_POLICY, 'boot_inventory_strategy': 'observed_boot_cohort',
                  'boot_roster_contract': CONTRACT, 'max_configured_views': 64}
BINDINGS = ('system', 'collector_sha256', 'host_sha256', 'storage_sha256', 'inventory_sha256',
            'observation_deployment_id', 'operational_state', 'operational_state_changed_at')
VIEW_FIELDS = {'slot', 'enabled', 'device_id', 'view_id', 'source_address_id', 'stream_id', 'recording_policy'}
WITNESS_FIELDS = {'slot', 'device_id', 'view_id', 'source_address_id', 'stream_id',
                  'recorder_instance_sha256', 'socket_owner_verified', 'on_link_identity_verified',
                  'connected_at_start', 'connected_at_end', 'connecting_at_start', 'connecting_at_end',
                  'received_bytes_start', 'received_bytes_end', 'socket_byte_scope', 'started_at', 'observed_at'}
REPORT_FIELDS = set(BINDINGS) | {'schema_version', 'contract', 'configuration_unchanged',
    'boot_identity_verified', 'boot_id', 'boot_started_at', 'sequence', 'recorder_instance_sha256',
    'measurement_started_at', 'observed_at', 'storage', 'configured_views', 'witnesses'}


def _require(ok, reason):
    if not ok:
        raise ValueError(reason)


def _policy(policy):
    core._policy(policy)
    _require(policy.get('boot_inventory_strategy') == 'observed_boot_cohort'
             and policy.get('boot_roster_contract') == CONTRACT
             and policy.get('max_configured_views') == 64, 'unsupported_boot_roster_policy')


def project(policy, envelope, now):
    """Select exact witnessed device/view identities, retaining all other slots.

    A validated source witness means positive bytes received on a recorder-owned
    socket plus the same bound view connected/not-connecting at both bounds.
    Connection existence, a cached neighbor, process state or an API flag alone
    is insufficient. This function validates that contract; it performs no probe.
    """
    _policy(policy)
    _require(isinstance(envelope, dict), 'missing_roster_envelope')
    report, receipt = envelope['report'], envelope['receipt']
    _require(isinstance(report, dict) and isinstance(receipt, dict), 'malformed_roster_envelope')
    _require(receipt.get('authenticated') is True and receipt.get('source') == 'trusted_collector'
             and receipt.get('collector_sha256') == policy['collector_sha256']
             and receipt.get('report_sha256') == core.digest(report), 'untrusted_roster_receipt')
    _require(set(report) == REPORT_FIELDS and type(report.get('schema_version')) is int and report['schema_version'] == 1
             and report.get('contract') == CONTRACT and report.get('configuration_unchanged') is True
             and report.get('boot_identity_verified') is True, 'unverified_roster_contract')
    _require(all(report.get(k) == policy[k] for k in BINDINGS), 'roster_binding_drift')
    _require(core._uuid(report.get('boot_id')) and type(report.get('sequence')) is int
             and report['sequence'] > 0 and core._hash(report.get('recorder_instance_sha256')),
             'invalid_roster_instance')
    boot, began, ended, received = (report.get('boot_started_at'), report.get('measurement_started_at'),
                                    report.get('observed_at'), receipt.get('received_at'))
    _require(all(core._number(t) for t in (boot, began, ended, received, now))
             and 0 < boot <= began < ended <= received <= now
             and 1 <= ended - began <= 90 and now - ended <= policy['report_fresh_seconds'],
             'stale_future_or_incomplete_roster_time')
    configured = report.get('configured_views')
    _require(isinstance(configured, list) and 0 < len(configured) <= 64, 'invalid_configured_roster')
    slots, view_ids = {}, set()
    for view in configured:
        _require(isinstance(view, dict) and set(view) == VIEW_FIELDS and type(view['slot']) is int
                 and 1 <= view['slot'] <= 256 and view['slot'] not in slots
                 and type(view['enabled']) is bool and core._hash(view['view_id'])
                 and view['view_id'] not in view_ids, 'duplicate_or_invalid_configured_view')
        for key in ('device_id', 'source_address_id', 'stream_id'):
            _require(view[key] is None or core._hash(view[key]), 'invalid_opaque_source_identity')
        _require(view['recording_policy'] in {'continuous', 'other', 'unknown'}, 'invalid_recording_policy')
        slots[view['slot']] = view; view_ids.add(view['view_id'])
    witnesses = report.get('witnesses')
    _require(isinstance(witnesses, list) and len(witnesses) <= 64, 'invalid_roster_witnesses')
    witnessed, reasons, seen_witnesses = {}, {}, set()
    for witness in witnesses:
        _require(isinstance(witness, dict) and set(witness) == WITNESS_FIELDS
                 and type(witness['slot']) is int and witness['slot'] in slots
                 and witness['slot'] not in seen_witnesses, 'ambiguous_roster_witness')
        slot, view = witness['slot'], slots[witness['slot']]
        seen_witnesses.add(slot)
        _require(all(witness[k] == view[k] and core._hash(witness[k]) for k in
                     ('device_id', 'view_id', 'source_address_id', 'stream_id'))
                 and witness['recorder_instance_sha256'] == report['recorder_instance_sha256'],
                 'witness_identity_or_recorder_mismatch')
        _require(witness['socket_byte_scope'] == 'physical_source_address', 'unsupported_socket_attribution')
        _require(all(type(witness[k]) is bool for k in ('socket_owner_verified', 'on_link_identity_verified',
                     'connected_at_start', 'connected_at_end', 'connecting_at_start', 'connecting_at_end')),
                 'invalid_source_witness_flag')
        first, last = witness['received_bytes_start'], witness['received_bytes_end']
        _require(type(first) is int and type(last) is int and 0 <= first <= last <= 2**64 - 1,
                 'invalid_source_byte_counters')
        _require(core._number(witness['started_at']) and core._number(witness['observed_at'])
                 and began <= witness['started_at'] < witness['observed_at'] <= ended
                 and witness['observed_at'] - witness['started_at'] >= 1,
                 'source_witness_outside_observation')
        positive = (last > first and witness['socket_owner_verified'] and witness['on_link_identity_verified']
                    and witness['connected_at_start'] and witness['connected_at_end']
                    and not witness['connecting_at_start'] and not witness['connecting_at_end'])
        if positive:
            witnessed[slot] = view
        else:
            reasons[slot] = 'no_complete_passive_presence_witness'
    admitted = {slot: view for slot, view in witnessed.items() if view['enabled']}
    # A shared address is not two physical cameras. Two streams count as two
    # views only with one unambiguous hardware identity and distinct streams.
    address_device, device_address, streams, groups = {}, {}, set(), {}
    for slot, view in sorted(admitted.items()):
        address, device, stream = view['source_address_id'], view['device_id'], view['stream_id']
        _require(address_device.get(address, device) == device, 'duplicate_address_with_conflicting_device_identity')
        _require(device_address.get(device, address) == address, 'one_device_with_ambiguous_addresses')
        _require((device, stream) not in streams, 'duplicate_stream_is_not_an_extra_view')
        address_device[address], device_address[device] = device, address
        streams.add((device, stream)); groups.setdefault(device, []).append(view)
    _require(len(groups) <= 5 and sum(len(v) for v in groups.values()) <= 6
             and all(len(v) <= 2 for v in groups.values())
             and sum(len(v) == 2 for v in groups.values()) <= 1, 'unsupported_boot_device_view_count')
    devices = []
    for device, views in sorted(groups.items()):
        devices.append({'device_id': device, 'views': [
            {'view_id': view['view_id'], 'identity_observed': True, 'source_observed': True,
             'recording_policy': view['recording_policy'], 'recording_now': None,
             'growth_measured': None, 'growth_bytes': None, 'decode_verified': None,
             'decoded_frames': None, 'media_observed_at': None, 'warning_counts': {}}
            for view in sorted(views, key=lambda v: v['view_id'])]})
    result = {key: policy[key] for key in BINDINGS}
    result.update(schema_version=1, evidence_kind='real-recording-measurement',
                  boot_identity_verified=True, device_mapping_verified=True,
                  inventory_complete=bool(policy['min_devices'] <= len(groups) <= 5),
                  boot_id=report['boot_id'], boot_started_at=boot, sequence=report['sequence'],
                  measurement_started_at=began, observed_at=ended, storage=copy.deepcopy(report['storage']), devices=devices)
    observation = {'report': result, 'receipt': {**receipt, 'report_sha256': core.digest(result)}}
    core._observation(observation, policy, now)
    unadmitted = {slot: ('configured_disabled' if not view['enabled'] else reasons.get(slot, 'presence_not_witnessed'))
                 for slot, view in slots.items() if slot not in admitted}
    classifications = {
        'strategy': 'observed_boot_cohort', 'configured_slots': sorted(slots),
        'enabled_slots': sorted(slot for slot, view in slots.items() if view['enabled']),
        'observed_slots': sorted(witnessed), 'candidate_slots': sorted(admitted),
        'unadmitted_slots': [{'slot': slot, 'reason': reason} for slot, reason in sorted(unadmitted.items())],
        'candidate_physical_devices': len(groups), 'candidate_views': len(admitted),
        'candidate_device_views': {device: sorted(v['view_id'] for v in views) for device, views in sorted(groups.items())},
        'initial_capture_within_boot_window': ended <= boot + policy['startup_capture_window_seconds'],
        'expected_device_views': None,
        'coverage_limit': 'Cannot detect a device/view already absent or failed before boot from this cohort alone; physical coverage remains unapproved.',
        'recording_proof': 'None. Source presence is independent of recorded growth, playback and continuous policy.'}
    return {'observation_envelope': observation, 'classification': classifications}


def advance_capture(policy, state, envelope, now):
    """Pass the roster into the existing serializable, five-minute boot gate.

    Persist result.state and the classification/audit atomically in the trusted
    ingress. Invalid input withdraws confidence without replacing the old cohort.
    No initial boot capture is manufactured from a late report.
    """
    try:
        projected = project(policy, envelope, now)
        result = core.advance(policy, state, projected['observation_envelope'], now)
        classification = projected['classification']
        classification['expected_device_views'] = copy.deepcopy((result.get('state') or {}).get('baseline'))
        return {**result, 'classification': classification, 'roster_report_sha256': core.digest(envelope['report'])}
    except (ValueError, TypeError, KeyError, OverflowError):
        current = copy.deepcopy(state)
        if isinstance(current, dict):
            current.update(last_status='unknown', last_reason='boot_roster_rejected')
            core.invalidate_samples(current)
        return core._result(current, 'unknown', 'boot_roster_rejected')
