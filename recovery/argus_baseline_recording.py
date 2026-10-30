"""Disabled finite recording collector for an authenticated frozen Argus cohort.

The caller loads protected receiver state immediately after a fresh accepted
passive roster and reserves the next shared sequence. This module does not
authenticate caller-supplied state, allocate sequences, send reports, install a
hook, mutate cameras or authorize a new observation window. Old finite entrypoints
and their six-view policy remain unchanged.
"""
import copy
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import pwd
import re
import socket
import sqlite3
import subprocess
import time

from . import argus_recording as recording
from . import boot_inventory as core
from . import boot_source_witness as presence
from .boot_inventory_capture import BINDINGS
from .isolated_observation import _schema


DEFAULT_POLICY = {'mode': 'disabled', 'policy_status': 'PROPOSED', 'approval': False,
    'system': 'argus-ser5', 'evaluator_policy': None, 'source_sha256': None,
    'machine_sha256': None, 'recorder_config_sha256': None, 'recorder_instance_sha256': None,
    'issued_at': None, 'expires_at': None, 'disable_file': None,
    'interval_seconds': 35, 'internal_seconds': 75, 'external_seconds': 90}
SOURCE_MODULES = ('argus_baseline_recording', 'argus_recording', 'active_video', 'recording_evidence',
                  'boot_source_witness', 'boot_inventory', 'boot_inventory_capture', 'isolated_observation')
OPTIONAL_SHARED_MODULES = ('argus_normal_transport', 'argus_startup_supervisor', 'argus_startup_runtime', 'staged/argus_normal_guard')
ENCODING_FORMATS = {'Raw Live': 'raw_mkv', 'Raw Record': 'raw_mkv', 'Encode': 'encoded_mp4'}
SAFE_SAMPLE_REASONS = {'unsupported_encoding', 'unsupported_prebuffer_or_segment', 'collection_budget_exhausted',
    'playable_candidate_unavailable', 'playable_candidate_stale', 'sample_unverified',
    'encoded_recording_not_finalized', 'recording_still_open', 'encoded_metadata_unavailable',
    'encoded_time_origin_unverified', 'encoded_keyframe_unavailable', 'encoded_video_decode_failed',
    'encoded_recording_changed', 'sample_format_mismatch'}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def sources(extra_modules=()):
    require(isinstance(extra_modules, (list, tuple)) and set(extra_modules) <= set(OPTIONAL_SHARED_MODULES),
            'unsupported_shared_source_module')
    return {name: hashlib.sha256((Path(__file__).parent / (name + '.py')).read_bytes()).hexdigest()
            for name in (*SOURCE_MODULES, *extra_modules)}


def verify_sources(manifest):
    require(isinstance(manifest, dict) and set(SOURCE_MODULES) <= set(manifest)
            and set(manifest) <= set(SOURCE_MODULES) | set(OPTIONAL_SHARED_MODULES)
            and all(core._hash(value) for value in manifest.values()), 'baseline_collector_source_drift')
    require(manifest == sources(tuple(set(manifest) - set(SOURCE_MODULES))), 'baseline_collector_source_drift')


def validate_policy(policy, state, sequence, now):
    require(set(policy) == set(DEFAULT_POLICY) and policy['mode'] == 'observe'
            and policy['policy_status'] == 'APPROVED' and policy['approval'] is True
            and policy['system'] == 'argus-ser5', 'baseline_collection_inactive_or_unsupported')
    p = policy['evaluator_policy']
    core._policy(p); core._state(state, p)
    require(isinstance(state, dict) and state['baseline'] is not None, 'no_frozen_boot_cohort')
    expected = {view for views in state['baseline'].values() for view in views}
    # A recording report cannot replace the fresh presence check. The passive
    # adapter emits these explicit unknown recording fields and source witnesses.
    require(state.get('last_reason') == 'incomplete_recording_evidence'
            and set(state['last_samples']) == expected
            and all(v.get('source_observed') is True and v.get('growth_bytes') is None
                    and v.get('decoded_frames') is None for v in state['last_samples'].values()),
            'fresh_exact_passive_roster_required')
    require(core._number(now) and state['last_observed_at'] <= now
            and now - state['last_observed_at'] <= p['report_fresh_seconds'], 'passive_roster_expired')
    require(type(sequence) is int and sequence == state['last_sequence'] + 1, 'shared_next_sequence_required')
    verify_sources(policy['source_sha256'])
    require(p['collector_sha256'] == core.digest(policy['source_sha256']), 'baseline_collector_source_drift')
    require(all(core._hash(policy[k]) for k in ('machine_sha256', 'recorder_config_sha256', 'recorder_instance_sha256')),
            'host_or_config_binding_missing')
    require(all(core._number(policy[k]) for k in ('issued_at', 'expires_at'))
            and 0 < policy['issued_at'] <= now < policy['expires_at']
            and policy['expires_at'] - policy['issued_at'] <= 1800, 'finite_baseline_window_required')
    require(now + 90 <= policy['expires_at'], 'baseline_window_headroom_insufficient')
    require((policy['interval_seconds'], policy['internal_seconds'], policy['external_seconds']) == (35, 75, 90),
            'unsupported_baseline_resource_policy')
    marker = policy['disable_file']
    require(isinstance(marker, str) and re.fullmatch(
        r'/run/bmes-argus-baseline-[0-9a-f]{32}/OBSERVATION_DISABLED', marker), 'unsafe_baseline_disable_marker')
    require(not Path(marker).is_symlink() and not Path(marker).exists(), 'baseline_collection_disabled')
    return p


def make_plan(p, state, metadata):
    """Exact frozen identities decide selection; counts/current availability do not."""
    require(metadata['configuration_sha256'] == p['inventory_sha256']
            and metadata['storage_sha256'] == p['storage_sha256']
            and metadata['host_sha256'] == p['host_sha256'], 'baseline_metadata_binding_drift')
    require(metadata['instance']['boot_id'] == state['boot_id']
            and metadata['instance']['boot_started_at'] == state['boot_started_at'], 'baseline_boot_drift')
    by_hash = {}
    for slot, descriptor in metadata['views'].items():
        require(type(slot) is int and core._hash(descriptor['view_id'])
                and descriptor['view_id'] not in by_hash, 'ambiguous_current_view_definition')
        by_hash[descriptor['view_id']] = (slot, descriptor)
    plan = []
    for device, views in sorted(state['baseline'].items()):
        for view in views:
            current = by_hash.get(view)
            # Even a defensive partial metadata reader must retain the expected
            # identity as unknown; never silently shorten the baseline.
            slot, descriptor = current if current else (None, {})
            reason = None
            if current is None or slot not in metadata['cameras']:
                reason = 'expected_view_definition_or_storage_mapping_missing'
            elif descriptor.get('enabled') is not True:
                reason = 'expected_view_disabled'
            elif descriptor.get('prebuffer') != 0 or descriptor.get('segment_seconds') != 900:
                reason = 'unsupported_prebuffer_or_segment'
            format_ = ENCODING_FORMATS.get(descriptor.get('encoder'))
            if reason is None and format_ is None:
                reason = 'unsupported_encoding'
            plan.append({'device_id': device, 'view_id': view, 'slot': slot, 'format': format_,
                         'recording_policy': descriptor.get('recording_policy', 'unknown'),
                         'unavailable_reason': reason})
    require(len(plan) == sum(map(len, state['baseline'].values())), 'frozen_view_count_changed')
    return plan


class ActualHost:
    """Host-local reads only. Existing bounded decoder always drops to UID1000."""
    def __init__(self, policy):
        account = pwd.getpwnam('bmesecurity')
        require(account.pw_uid == account.pw_gid == 1000 and account.pw_dir == '/home/bmesecurity', 'runtime_account_drift')
        # Verifies exact host/account, machine and inspected Agent binary; it
        # does not collect source sockets or contact a camera.
        self.reader = presence.ActualReader({'machine_sha256': policy['machine_sha256'], 'maximum_seconds': 75})

    def metadata(self, expected):
        instance = self.reader.instance()
        objects_path = recording.ROOT / 'Media/XML/objects.json'
        config_path = recording.ROOT / 'Media/XML/config.json'
        config_sha256 = hashlib.sha256(presence.bounded_read(config_path, 8388608)).hexdigest()
        objects = json.loads(presence.bounded_read(objects_path, 8388608))
        configured = presence.configuration(objects)
        files, port = recording.inventory(recording.ROOT)
        require(port == 8090, 'recorder_port_drift')
        cameras = {c['id']: c for c in files}
        originals = {c['id']: c for c in objects['cameras']}
        views = {}
        for slot, descriptor in configured['views'].items():
            c = originals[slot]
            views[slot] = {k: v for k, v in descriptor.items() if not k.startswith('_')}
            views[slot].update(encoder=c.get('gpuNew', {}).get('encoderMethod'),
                               prebuffer=c['recorder'].get('buffer'), segment_seconds=c['recorder'].get('maxrecordtime'))
        selected = [cameras[slot] for slot, row in views.items() if row['view_id'] in expected and slot in cameras]
        require(self.reader.end - time.monotonic() >= 5, 'collection_budget_exhausted')
        volumes = {path: recording.disk(path) for path in {c['media'] for c in selected}}
        require(len(volumes) == 1, 'expected_recording_volume_unverified')
        volume = next(iter(volumes.values()))
        final_instance = self.reader.instance()
        final_config = presence.configuration(json.loads(presence.bounded_read(objects_path, 8388608)))
        require(final_instance == instance and final_config['sha256'] == configured['sha256']
                and hashlib.sha256(presence.bounded_read(config_path, 8388608)).hexdigest() == config_sha256,
                'baseline_metadata_changed_during_read')
        return {'instance': instance, 'configuration_sha256': configured['sha256'],
            'recorder_config_sha256': config_sha256,
            'host_sha256': core.digest({'system': 'argus-ser5', 'host': socket.gethostname(), 'runtime_uid': 1000}),
            'storage_sha256': core.digest({path: value['identity'] for path, value in volumes.items()}),
            'storage': {'mount_verified': True, 'free_percent': volume['free_percent'],
                        'available_bytes': volume['available_bytes'], 'total_bytes': volume['total_bytes']},
            'views': views, 'cameras': cameras}

    def snapshot(self, camera, budget, prior=None):
        return recording.snapshot(recording.ROOT, camera, budget=budget, prior=prior)

    def status(self):
        return recording.recording_status()

    def sample(self, clip, format_, pid, budget, warnings, diagnostics, clock):
        require(clip['path'].suffix.lower() == ('.mp4' if format_ == 'encoded_mp4' else '.mkv'), 'sample_format_mismatch')
        runner = recording.decoder_runner(budget, warnings, diagnostics=diagnostics)
        value = (recording.sample_mp4(clip, pid, runner) if format_ == 'encoded_mp4'
                 else recording.raw_sample(clip, runner=runner, clock=clock))
        require(value is not None and value.get('container') == format_, 'sample_unverified')
        return value


def collect_baseline(policy, frozen_state, sequence, *, host=None, clock=time.time, monotonic=time.monotonic, sleep=time.sleep):
    """Prepare one recording envelope using the caller's shared durable sequence.

    Return audit alongside evidence. Only evidence is passed to authenticated
    normal intake, with its real recorder_instance_sha256 wrapper. A producer
    result is not a receiver acceptance or a proof of recording continuity.
    """
    if policy.get('mode') != 'observe' or policy.get('policy_status') != 'APPROVED' or policy.get('approval') is not True:
        return {'disabled': True, 'report_ready': False}
    p = validate_policy(policy, frozen_state, sequence, clock())
    began, tick = clock(), monotonic()
    budget = recording.Budget(75, monotonic)
    actual = host if host is not None else ActualHost(policy)
    expected = {v for vs in frozen_state['baseline'].values() for v in vs}
    initial = actual.metadata(expected)
    require(initial['recorder_config_sha256'] == policy['recorder_config_sha256'], 'recorder_config_drift')
    require(core.digest(initial['instance']) == policy['recorder_instance_sha256'], 'passive_recorder_instance_drift')
    plan = make_plan(p, frozen_state, initial)
    captures, rows, audit = {}, {}, {}
    for item in plan:
        view = item['view_id']
        # Presence was independently measured by the fresh authenticated passive
        # roster. Zero/missing file growth cannot erase that truth or substitute
        # for recording proof. A missing/disabled definition is still unknown.
        present = item['unavailable_reason'] not in {
            'expected_view_definition_or_storage_mapping_missing', 'expected_view_disabled'}
        # Do not repeat source_observed=true in a recording report: only the
        # passive projection may carry that marker into the next worker's gate.
        rows[view] = {'view_id': view, 'identity_observed': present,
            'recording_policy': item['recording_policy'],
            'recording_now': None, 'growth_measured': False, 'growth_bytes': None,
            'decode_verified': None, 'decoded_frames': None, 'media_observed_at': None,
            'warning_counts': recording.warning_categories(''),
            'diagnostic_categories': {'sei_truncated': 0, 'repeated_diagnostic_lines': 0}}
        audit[view] = {'slot': item['slot'], 'format': item['format'], 'growth_reason': item['unavailable_reason'],
                       'sample_reason': item['unavailable_reason'], 'growth_started_at': None,
                       'growth_observed_at': None, 'rollovers': None,
                       'passive_observed_at': frozen_state['last_observed_at'],
                       'passive_report_sha256': frozen_state['last_report_sha256']}
        if item['unavailable_reason']:
            continue
        try:
            audit[view]['growth_started_at'] = clock()
            captures[view] = actual.snapshot(initial['cameras'][item['slot']], budget)
        except (OSError, ValueError, KeyError, sqlite3.Error, subprocess.SubprocessError):
            audit[view]['growth_reason'] = 'snapshot_unavailable'
    wait_until = monotonic() + 35
    for item in plan:
        view, row = item['view_id'], rows[item['view_id']]
        if item['unavailable_reason']:
            continue
        try:
            require(budget.remaining() >= 15, 'collection_budget_exhausted')
            candidates = [c for c in captures.get(view, {}).values() if c.get('indexed') and core._number(c.get('created'))]
            if item['format'] == 'encoded_mp4':
                candidates = [c for c in candidates if c.get('indexed_bytes') == c.get('size', 0) > 0]
            require(candidates, 'playable_candidate_unavailable')
            clip = max(candidates, key=lambda c: c['created'])
            estimate = clip['created'] + (max(0, clip['duration'] - 2)
                       if item['format'] == 'encoded_mp4' and core._number(clip.get('duration')) else 0)
            require(0 <= clock() - estimate <= p['media_fresh_seconds'], 'playable_candidate_stale')
            sample = actual.sample(clip, item['format'], initial['instance']['recorder_pid'], budget,
                                   row['warning_counts'], row['diagnostic_categories'], clock)
            require(core._number(sample.get('sample_offset_seconds')) and sample['sample_offset_seconds'] >= 0,
                    'sample_unverified')
            media = dt.datetime.fromisoformat(sample['recording_started_at']).timestamp() + sample['sample_offset_seconds']
            checked = dt.datetime.fromisoformat(sample['checked_at']).timestamp()
            require(sample.get('container') == item['format'] and sample.get('zero_buffer') is True
                    and type(sample.get('decoded_frames')) is int and sample['decoded_frames'] > 0
                    and began <= checked <= clock() and frozen_state['boot_started_at'] <= media <= checked
                    and clock() - media <= p['media_fresh_seconds']
                    and (item['format'] != 'encoded_mp4' or sample.get('closed_fd_verified') is True), 'sample_unverified')
            row.update(decode_verified=True, decoded_frames=sample['decoded_frames'], media_observed_at=media)
        except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError, subprocess.SubprocessError) as error:
            audit[view]['sample_reason'] = (str(error) if type(error) is ValueError and str(error) in SAFE_SAMPLE_REASONS
                                           else 'sample_unavailable_or_incomplete')
    remaining = wait_until - monotonic()
    if remaining > 0:
        sleep(min(remaining, budget.remaining()))
    try:
        status = actual.status()
    except (OSError, ValueError, KeyError, TypeError):
        status = {}
    for item in plan:
        view, row = item['view_id'], rows[item['view_id']]
        row['recording_now'] = status.get(item['slot']) if type(status.get(item['slot'])) is bool else None
        if item['unavailable_reason']:
            continue
        try:
            require(budget.remaining() >= 1, 'collection_budget_exhausted')
            later = actual.snapshot(initial['cameras'][item['slot']], budget, prior=captures.get(view))
            require(view in captures and later, 'growth_snapshot_missing')
            ended = clock(); started = audit[view]['growth_started_at']
            require(core._number(started) and 30 <= ended - started <= 90, 'growth_interval_incomplete')
            amount, rollover, reason = recording.measured_growth(captures[view], later, started, ended)
            row.update(growth_measured=amount is not None, growth_bytes=amount)
            audit[view].update(growth_observed_at=ended, rollovers=rollover,
                               growth_reason='no_growth_observed' if amount == 0 else reason)
        except (OSError, ValueError, KeyError, TypeError, sqlite3.Error, subprocess.SubprocessError):
            audit[view]['growth_reason'] = 'growth_unavailable_or_incomplete'
    final = actual.metadata(expected)
    require(final['recorder_config_sha256'] == policy['recorder_config_sha256'], 'recorder_config_drift')
    make_plan(p, frozen_state, final)
    require(final['instance'] == initial['instance'], 'recorder_restarted_during_collection')
    require(budget.remaining() >= 0 and monotonic() - tick <= 75 and clock() < policy['expires_at']
            and clock() - frozen_state['last_observed_at'] <= p['report_fresh_seconds']
            and not Path(policy['disable_file']).exists() and not Path(policy['disable_file']).is_symlink(),
            'baseline_window_or_roster_expired')
    evidence = {key: p[key] for key in BINDINGS}
    evidence.update(schema_version=1, evidence_kind='real-recording-measurement',
        boot_identity_verified=True, device_mapping_verified=True,
        inventory_complete=all(v['identity_observed'] for v in rows.values()),
        boot_id=frozen_state['boot_id'], boot_started_at=frozen_state['boot_started_at'],
        sequence=sequence, measurement_started_at=began, observed_at=clock(), storage=final['storage'],
        devices=[{'device_id': device, 'views': [rows[v] for v in views]}
                 for device, views in sorted(frozen_state['baseline'].items())])
    _schema(evidence)
    # Internal schema check only. No authenticated receiver receipt is created
    # or exposed by this producer-side validation.
    core._observation({'report': evidence, 'receipt': {'authenticated': True, 'source': 'trusted_collector',
        'collector_sha256': p['collector_sha256'], 'report_sha256': core.digest(evidence), 'received_at': clock()}}, p, clock())
    return {'report_ready': True, 'evidence': evidence, 'view_audit': audit,
            'recorder_instance_sha256': core.digest(final['instance']),
            'baseline_sha256': core.digest(frozen_state['baseline']),
            'boot_capture_report_sha256': frozen_state['boot_capture_report_sha256'],
            'elapsed_seconds': monotonic() - tick, 'source_sha256': policy['source_sha256'],
            'claim': 'Producer measurements only; no intake, boot history, continuous timeline, recovery or human approval claimed.'}
