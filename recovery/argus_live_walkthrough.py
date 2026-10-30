"""One finite SSH observation -> isolated intake walkthrough; no production intake.

The explicit command authorizes this already-reviewed finite operation only. The
collector never controls cameras. The local HMAC authenticates this adapter to
its private store, not a production reporting route. No boot capture is invented.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import secrets
import signal
import threading
import time
import uuid

from . import argus_observation_trial as trial
from .isolated_observation import (DEFAULT_POLICY, DATABASE_NAME, ObservationStore,
                                   adapt_collector, canonical, render_html, sign)

PAUSE_SECONDS = 185
SAFE_FAILURE_REASONS = {
    'fixed_observation_deadline_headroom_exhausted', 'unsupported_finite_lease',
    'duplicate_collection_callback', 'isolated_intake_rejected_measurement',
    'collection_did_not_reach_intake', 'collector_contract_or_binding_drift',
    'collector_inventory_or_storage_drift', 'collector_source_drift',
    'resource_wrapper_drift', 'collection_safety_or_accounting_incomplete',
    'operational_state_drift', 'operational_state_drift_during_collection',
    'lease_closed_or_expired', 'invalid_finite_lease', 'operator_interrupted',
}


def write_bytes(path, value):
    """Create-only, private, durable artifacts; never overwrite a prior trial."""
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, 'wb') as handle:
        handle.write(value); handle.flush(); os.fsync(handle.fileno())
    descriptor = os.open(Path(path).parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def write_json(path, value):
    write_bytes(path, canonical(value) + b'\n')


def intake_policy(lease, directory, key):
    """Bind the separate intake to the actual freshly prepared finite lease."""
    inventory = lease['preflight']['inventory']
    return {**DEFAULT_POLICY, 'mode': 'observe', 'policy_status': 'APPROVED', 'approval': True,
            'collector_sha256': hashlib.sha256(canonical(lease['source_sha256'])).hexdigest(),
            'host_sha256': lease['preflight']['host_sha256'],
            'inventory_sha256': inventory['inventory_sha256'], 'storage_sha256': inventory['storage_sha256'],
            'observation_deployment_id': str(uuid.UUID(lease['identifier'])),
            'operational_state': lease['operational_state']['state'],
            'operational_state_changed_at': lease['operational_state']['changed_at'],
            'disable_file': str(directory / 'OBSERVATION_DISABLED'),
            'authentication_key_sha256': hashlib.sha256(key).hexdigest(),
            'observation_issued_at': lease['issued_at'], 'observation_expires_at': lease['expires_at'],
            'collector_policy_sha256': lease['collector_policy_sha256'],
            'operational_binding_sha256': lease['collector_policy']['operational_binding_sha256'],
            'collector_instance': lease['collector_policy']['instance'],
            'view_slots': {opaque: int(slot) for slot, opaque in inventory['view_digests'].items()},
            'provenance': 'verified_ssh_capture'}


def public_measurement(result):
    """Explicit export allowlist; paths, full policy and credentials stay private."""
    report = result['measurement']
    inventory = report['inventory']
    sample_fields = ('recording_started_at', 'sample_offset_seconds', 'checked_at',
                     'decoded_frames', 'zero_buffer', 'container', 'closed_fd_verified')
    row_fields = ('id', 'growth_bytes', 'growth_measured', 'rollovers', 'growth_started_at',
                  'growth_observed_at', 'growth_reason', 'recording_now', 'sample_reason',
                  'warnings', 'diagnostic_categories', 'confidence', 'source_observed')
    views = []
    for row in report['views']:
        value = {key: row[key] for key in row_fields if key in row}
        value['sample'] = ({key: row['sample'][key] for key in sample_fields if key in row['sample']}
                           if row.get('sample') else None)
        views.append(value)
    accounting = result.get('accounting', {})
    return {'scope': 'isolated_verified_ssh_capture', 'production_intake': False,
            'measurement_started_at': report['measurement_started_at'], 'observed_at': report['observed_at'],
            'elapsed_seconds': report.get('elapsed_seconds'), 'views': views,
            'storage': {k: inventory['storage'][k] for k in ('mount_verified', 'free_percent', 'available_bytes', 'total_bytes')},
            'recording_modes': inventory.get('recording_modes'), 'schedule_enabled': inventory.get('schedule_enabled'),
            'global_schedule_entry_count': inventory.get('global_schedule_entry_count'),
            'accounting_complete': accounting.get('accounting_complete'),
            'resource_caps_verified': accounting.get('caps_verified'),
            'accounting_elapsed_seconds': accounting.get('elapsed_seconds'),
            'accounting_captured_at': accounting.get('captured_at'),
            'collection_completed_at': accounting.get('command_completed', {}).get('completed_at'),
            'resources': {k: v for k, v in accounting.get('resources', {}).items()
                          if k in {'CPUUsageNSec', 'MemoryPeak', 'MemoryCurrent', 'TasksCurrent',
                                   'IOReadBytes', 'IOWriteBytes', 'RuntimeMaxUSec'}},
            'preservation_matched': result.get('preservation_matched'),
            'claim': 'Sampled evidence only; no continuous timeline, boot baseline, repair or deployment proof.'}


class Progress:
    """Console-only heartbeat, including while the bounded SSH call is running."""
    def __init__(self, emit, clock):
        self.emit, self.clock, self.stage = emit, clock, 'preflight'
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self._run, daemon=True)

    def _send(self):
        try:
            self.emit({'event': 'observation_progress', 'stage': self.stage, 'at': self.clock()})
        except Exception:
            # Closed stdout must never prevent the independent shutdown path.
            pass

    def _run(self):
        while not self.stop.wait(30):
            self._send()

    def set(self, stage):
        self.stage = stage; self._send()

    def __enter__(self):
        self.thread.start(); self._send(); return self

    def __exit__(self, *_):
        self.stop.set(); self.thread.join(timeout=1)


def assessment(snapshots, receipts, measurements):
    first, stale, resumed = (snapshots.get(k, {}) for k in ('fresh', 'stale', 'resumed'))
    before = first.get('current_view_measurements', {})
    middle = stale.get('current_view_measurements', {})
    after = resumed.get('current_view_measurements', {})
    transitioned = [view for view in before if before[view]['status'] == 'sampled_recording'
                    and middle.get(view, {}).get('status') == 'unknown'
                    and after.get(view, {}).get('status') == 'sampled_recording']
    expiry = bool(middle) and all(v['status'] == 'unknown' for v in middle.values())
    expiry = expiry and bool(stale.get('last_report')) and (
        stale['evaluated_at'] - stale['last_report']['observed_at'] > stale['report_fresh_seconds'])
    rollover = any(type(v.get('rollovers')) is int and v['rollovers'] > 0
                   for report in measurements for v in report['views'])
    return {'two_authenticated_local_receipts': len(receipts) == 2 and all(r.get('accepted') is True for r in receipts),
            'real_time_expiry_observed': bool(expiry), 'fresh_stale_fresh_views': transitioned,
            'natural_rollover_observed': rollover,
            'boot_baseline_established': resumed.get('baseline_established', False),
            'overall_sampled_status': resumed.get('status', 'unknown')}


def run(directory, *, export_directory=None, trial_api=trial, clock=time.time,
        monotonic=time.monotonic, sleep=time.sleep, emit=lambda _: None):
    """Prepare once, collect at most twice, use real default receipt time, close.

    Clock/SSH substitutions are test seams; the CLI exposes no clock override.
    A caller cannot resume this operation using an existing directory or lease.
    """
    directory = Path(directory)
    if not directory.is_absolute() or directory.exists() or directory.is_symlink():
        raise ValueError('new_absolute_private_run_required')
    export = Path(export_directory) if export_directory else None
    if export is not None:
        if not export.is_absolute() or export.exists() or export.is_symlink():
            raise ValueError('new_absolute_export_required')
        export.mkdir(mode=0o700)
    lease = store = intake = None
    started = monotonic()
    snapshots, receipts, measurements = {}, [], []
    failure, interrupted, cleanup, failure_stage, failure_reason = None, False, None, None, None

    def save(name, data, html=False):
        write_bytes(directory / name, data.encode() if html else canonical(data) + b'\n')
        if export is not None:
            write_bytes(export / name, data.encode() if html else canonical(data) + b'\n')

    def headroom(seconds):
        if clock() >= lease['expires_at'] - seconds or monotonic() - started >= 1800 - seconds:
            raise ValueError('fixed_observation_deadline_headroom_exhausted')

    def wait_until(target, *, monotonic_target=False, reserve=170):
        now = monotonic if monotonic_target else clock
        while now() < target:
            headroom(reserve)
            sleep(min(30, target - now()))

    with Progress(emit, clock) as progress:
        try:
            lease = trial_api.prepare(directory, clock=clock)
            if lease['expires_at'] - lease['issued_at'] != 1800 or lease['maximum_collections'] != 2:
                raise ValueError('unsupported_finite_lease')
            intake = directory / 'intake'; intake.mkdir(mode=0o700)
            key = secrets.token_bytes(32)
            write_bytes(intake / 'local-hmac.key', key)
            policy = intake_policy(lease, intake, key)
            write_json(intake / 'policy.json', policy)
            store = ObservationStore(intake / DATABASE_NAME, policy, key, create=True)
            target = trial_api.rollover_start(lease, clock())
            progress.set('waiting_for_natural_rollover')
            wait_until(target, reserve=480)

            def collect(number, label):
                headroom(170)
                progress.set('collecting_' + label)
                callback_count = 0

                def arrived(result, ssh_received_at):
                    nonlocal callback_count
                    callback_count += 1
                    if callback_count != 1:
                        raise ValueError('duplicate_collection_callback')
                    report = adapt_collector(result['measurement'], policy, number)
                    raw = canonical(report)
                    # Never use SSH or measurement time as the intake receipt.
                    receipt = store.ingest(raw, sign(raw, key))
                    receipts.append(receipt)
                    write_json(intake / ('adapted-' + label + '.json'), report)
                    write_json(intake / ('receipt-' + label + '.json'), receipt)
                    public = public_measurement(result)
                    measurements.append(public)
                    save(label + '-measurement.json', public)
                    save(label + '-receipt.json', {**receipt, 'ssh_received_at': ssh_received_at})
                    if receipt.get('accepted') is not True:
                        raise ValueError('isolated_intake_rejected_measurement')
                    snapshots[label] = store.status()
                    save(label + '-status.json', snapshots[label])
                    save(label + '.html', render_html(snapshots[label]), html=True)

                trial_api.collect_once(directory, number, clock=clock, on_receipt=arrived)
                if callback_count != 1:
                    raise ValueError('collection_did_not_reach_intake')

            collect(1, 'fresh')
            progress.set('paused_for_evidence_expiry')
            wait_until(monotonic() + PAUSE_SECONDS, monotonic_target=True, reserve=170)
            snapshots['stale'] = store.status()
            save('stale-status.json', snapshots['stale'])
            save('stale.html', render_html(snapshots['stale']), html=True)
            collect(2, 'resumed')
        except BaseException as error:
            # Arbitrary exception text could contain a command/path/credential.
            failure = type(error).__name__
            failure_stage = progress.stage
            failure_reason = str(error) if str(error) in SAFE_FAILURE_REASONS else None
            interrupted = isinstance(error, (KeyboardInterrupt, InterruptedError))
        finally:
            progress.set('closing_isolated_observation')
            if intake is not None:
                try:
                    marker = intake / 'OBSERVATION_DISABLED'
                    if not marker.exists():
                        write_json(marker, {'disabled_at': clock()})
                except BaseException:
                    failure = failure or 'LocalDisableFailed'
            if lease is not None:
                try:
                    cleanup = trial_api.close(directory, clock=clock)
                except BaseException:
                    cleanup = {'disabled': None, 'reason': 'cleanup_unconfirmed', 'finite_unit_timeout_seconds': 90}
            if store is not None:
                try:
                    snapshots['final'] = store.status()
                    save('final-status.json', snapshots['final'])
                    final_html = render_html(snapshots['final'])
                    if snapshots['final']['observation_enabled'] is False:
                        final_html = final_html.replace('<h1>Argus isolated observation</h1>',
                            '<h1>Argus isolated observation</h1><p><strong>Observation disabled.</strong> '
                            'The measurements below are retained historical evidence.</p>')
                    save('index.html', final_html, html=True)
                except Exception:
                    failure = failure or 'FinalExportFailed'

    checks = assessment(snapshots, receipts, measurements)
    checks['local_intake_disabled'] = bool(intake and (intake / 'OBSERVATION_DISABLED').is_file())
    checks['remote_collection_disabled'] = bool(cleanup and cleanup.get('disabled') is True)
    complete = all(checks[k] for k in ('two_authenticated_local_receipts', 'real_time_expiry_observed',
                                      'fresh_stale_fresh_views', 'natural_rollover_observed',
                                      'local_intake_disabled', 'remote_collection_disabled'))
    report = {'scope': 'finite_isolated_readonly_observation', 'outcome': 'FAIL' if failure else 'PASS' if complete else 'PARTIAL',
              'failure_class': failure, 'failure_stage': failure_stage, 'failure_reason': failure_reason, 'interrupted': interrupted, 'checks': checks,
              'receipts': receipts, 'snapshots': snapshots,
              'cleanup': {k: cleanup.get(k) for k in ('disabled', 'reason', 'finite_unit_timeout_seconds')} if cleanup else None,
              'normal_watchtower_intake_used': False, 'credentials_provisioned_on_hosts': False,
              'notifications_sent': False, 'model_calls': 0, 'camera_changes': 0,
              'claim': 'Isolated intake and sampled evidence only. Unknowns remain unknown. No repair or continuous recording proof.'}
    if lease is not None:
        save('EXECUTION-RESULT.json', report)
    elif export is not None:
        write_json(export / 'EXECUTION-RESULT.json', report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute-approved-finite-observation', action='store_true')
    parser.add_argument('--private-parent', type=Path, default=Path.cwd() / '.local/argus-20261030/final-observation')
    parser.add_argument('--export-directory', type=Path, help='New directory for redacted snapshots only')
    args = parser.parse_args()
    if not args.execute_approved_finite_observation:
        parser.error('--execute-approved-finite-observation is required; nothing has run')
    parent = args.private_parent.absolute()
    parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    trial.protected_directory(parent)
    directory = parent / str(uuid.uuid4())
    old_handlers = {}

    def interrupted(*_):
        raise InterruptedError('operator_interrupted')

    for name in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
        old_handlers[name] = signal.signal(name, interrupted)
    try:
        result = run(directory, export_directory=args.export_directory,
                     emit=lambda row: print(json.dumps(row, sort_keys=True), flush=True))
        print(json.dumps({'outcome': result['outcome'], 'private_directory': str(directory),
                          'checks': result['checks']}, sort_keys=True), flush=True)
        return 130 if result['interrupted'] else 0 if result['outcome'] == 'PASS' else 1
    finally:
        for name, handler in old_handlers.items():
            signal.signal(name, handler)


if __name__ == '__main__':
    raise SystemExit(main())
