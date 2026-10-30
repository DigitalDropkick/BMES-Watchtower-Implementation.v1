"""Finite, disabled-by-default Argus startup observation orchestration.

No unit installer, clock setter, credential provisioner, camera control, model or
notification client lives here. A separately approved root-owned service supplies
an immutable lease and actual-account Runtime hooks. Report acknowledgments, not
local predictions alone, authorize use of the frozen receiver cohort.
"""
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import signal
import sqlite3
import stat
import time
import uuid

from . import argus_baseline_recording as recording
from . import argus_normal_transport as transport
from .staged import argus_normal_guard as normal

core = normal.core
STATE_ROOT = '/var/lib/bmes-argus-observation/startup-state'
DISABLE_FILE = '/var/lib/bmes-argus-observation/control/OBSERVATION_DISABLED'
SHARED_MODULES = ('argus_normal_transport', 'argus_startup_supervisor',
                  'argus_startup_runtime', 'staged/argus_normal_guard')
DEFAULT_CONFIG = {
    'mode': 'disabled', 'policy_status': 'PROPOSED', 'approval': False,
    'system': 'argus-ser5', 'plan_id': None, 'issued_at': None, 'expires_at': None,
    'normal_policy': None, 'source_sha256': None, 'machine_sha256': None,
    'recorder_config_sha256': None, 'recording_volume_path': None,
    'receiver_source_sha256': None, 'state_root': STATE_ROOT,
    'disable_file': DISABLE_FILE, 'unit_name': None, 'maximum_reports': 5,
    'roster_window_seconds': 10, 'pause_seconds': 185,
    'clock_bound_seconds': 2, 'cleanup_reserve_seconds': 30,
}


class Stop(ValueError):
    """Only fixed, nonsecret reason codes belong here."""


def require(condition, reason):
    if not condition:
        raise Stop(reason)


def active(config):
    return (isinstance(config, dict) and config.get('mode') == 'observe'
            and config.get('policy_status') == 'APPROVED' and config.get('approval') is True)


def validate(config, now):
    require(set(config) == set(DEFAULT_CONFIG) and active(config)
            and config['system'] == normal.SYSTEM, 'unsupported_startup_configuration')
    require(core._uuid(config['plan_id']), 'missing_plan_identity')
    require(all(core._number(config[k]) for k in ('issued_at', 'expires_at'))
            and 0 < config['issued_at'] <= now < config['expires_at']
            and 0 < config['expires_at'] - config['issued_at'] <= 1800,
            'immutable_finite_window_required')
    require(config['state_root'] == STATE_ROOT and config['disable_file'] == DISABLE_FILE
            and config['unit_name'] == 'bmes-argus-startup-' + uuid.UUID(config['plan_id']).hex[:12],
            'unsupported_startup_paths')
    require((config['maximum_reports'], config['roster_window_seconds'], config['pause_seconds'],
             config['clock_bound_seconds'], config['cleanup_reserve_seconds']) == (5, 10, 185, 2, 30),
            'unsupported_finite_limits')
    require(all(core._hash(config[k]) for k in ('machine_sha256', 'recorder_config_sha256', 'receiver_source_sha256')),
            'missing_startup_bindings')
    require(isinstance(config['recording_volume_path'], str)
            and Path(config['recording_volume_path']).is_absolute(), 'missing_private_storage_mapping')
    p = config['normal_policy']
    normal.capture._policy(p)
    require(set(p) == set(normal.DEFAULT_POLICY) and p['observation_deployment_id'] == config['plan_id']
            and p['observation_issued_at'] == config['issued_at']
            and p['observation_expires_at'] == config['expires_at']
            and p['startup_capture_window_seconds'] == 120
            and p['report_fresh_seconds'] == 180 and p['media_fresh_seconds'] == 1200,
            'receiver_lease_or_policy_mismatch')
    manifest = config['source_sha256']
    require(isinstance(manifest, dict)
            and set(manifest) == set(recording.SOURCE_MODULES) | set(SHARED_MODULES),
            'incomplete_startup_manifest')
    recording.verify_sources(manifest)
    require(p['collector_sha256'] == core.digest(manifest), 'receiver_manifest_mismatch')
    return p


def protected_ancestors(path):
    for parent in (path, *path.parents):
        info = parent.lstat()
        require(not parent.is_symlink() and info.st_uid == 0 and not info.st_mode & 0o022,
                'unprotected_root_path_ancestor')


def protected_state_root(root):
    protected_ancestors(root)
    info = root.lstat()
    require(stat.S_ISDIR(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o077
            and not root.is_symlink(), 'unprotected_startup_state_root')


class Ledger:
    """Exclusive immutable plan claim; every reserved sequence remains durable."""
    def __init__(self, config):
        root = Path(config['state_root'])
        protected_state_root(root)
        self.path = root / config['plan_id']
        try:
            self.path.mkdir(mode=0o700)
        except FileExistsError:
            raise Stop('plan_already_claimed') from None
        # Never reopen a partially created plan. Its directory is itself a
        # consumed claim, including a failure before SQLite initialization.
        self.db = sqlite3.connect(self.path / 'ledger.sqlite3')
        os.chmod(self.path / 'ledger.sqlite3', 0o600)
        self.db.execute('PRAGMA synchronous=FULL')
        self.db.executescript('''CREATE TABLE metadata(key TEXT PRIMARY KEY,value TEXT NOT NULL);
          CREATE TABLE jobs(sequence INTEGER PRIMARY KEY,kind TEXT NOT NULL,status TEXT NOT NULL,
                            payload TEXT,receipt TEXT);
          CREATE TABLE audit(id INTEGER PRIMARY KEY,kind TEXT NOT NULL,value TEXT NOT NULL);''')
        self.put('lease', config)
        self.put('claim', {'plan_id': config['plan_id'], 'issued_at': config['issued_at'],
                           'expires_at': config['expires_at'], 'configuration_sha256': core.digest(config)})
        self.db.commit()
        self._sync_directory(root)

    @staticmethod
    def _sync_directory(path):
        fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    def put(self, key, value):
        self.db.execute('INSERT INTO metadata VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',
                        (key, json.dumps(value, sort_keys=True, allow_nan=False)))
        self.db.commit()

    def audit(self, kind, value):
        self.db.execute('INSERT INTO audit(kind,value) VALUES (?,?)',
                        (kind, json.dumps(value, sort_keys=True, allow_nan=False)))
        self.db.commit()

    def reserve(self, kind):
        number = self.db.execute('SELECT COALESCE(MAX(sequence),0)+1 FROM jobs').fetchone()[0]
        require(number <= 5, 'finite_report_allowance_consumed')
        self.db.execute('INSERT INTO jobs(sequence,kind,status) VALUES (?,?,?)', (number, kind, 'reserved'))
        self.db.commit()
        return number

    def sending(self, number, payload):
        self.db.execute('UPDATE jobs SET status=?,payload=? WHERE sequence=?',
                        ('sending_unknown', json.dumps(payload, sort_keys=True), number))
        self.db.commit()

    def accepted(self, number, receipt, state, roster_boot):
        self.db.execute('UPDATE jobs SET status=?,receipt=? WHERE sequence=?',
                        ('accepted', json.dumps(receipt, sort_keys=True), number))
        self.db.execute('INSERT INTO metadata VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',
                        ('receiver_shadow', json.dumps({'state': state, 'roster_boot': roster_boot}, sort_keys=True)))
        self.db.commit()

    def finish(self, result):
        self.put('outcome', result)
        self.db.close()


class Engine:
    def __init__(self, config, hooks, ledger, *, clock=time.time, monotonic=time.monotonic, sleep=time.sleep):
        self.config, self.p, self.hooks, self.ledger = config, config['normal_policy'], hooks, ledger
        self.clock, self.monotonic, self.sleep = clock, monotonic, sleep
        self.start_wall, self.start_mono = clock(), monotonic()
        self.state = self.roster_boot = self.metadata = None
        self.evaluations = {}

    def check(self, headroom=0):
        now = self.clock()
        require(abs((now - self.start_wall) - (self.monotonic() - self.start_mono)) <= .5,
                'local_clock_step_detected')
        require(self.config['issued_at'] <= now
                and now + headroom + self.config['cleanup_reserve_seconds'] < self.config['expires_at'],
                'immutable_deadline_or_headroom_exhausted')
        marker = Path(self.config['disable_file'])
        require(not marker.exists() and not marker.is_symlink(), 'startup_observation_disabled')
        recording.verify_sources(self.config['source_sha256'])

    def check_host(self):
        measured = self.hooks.metadata()
        require(isinstance(measured, dict) and core._uuid(measured.get('boot_id'))
                and core._number(measured.get('boot_started_at'))
                and measured['boot_started_at'] <= self.clock(), 'unverified_host_boot')
        for key in ('inventory_sha256', 'host_sha256', 'storage_sha256'):
            require(measured.get(key) == self.p[key], 'host_binding_drift')
        require(measured.get('recorder_config_sha256') == self.config['recorder_config_sha256']
                and core._hash(measured.get('recorder_instance_sha256')), 'recorder_binding_drift')
        if self.metadata is not None:
            require(all(measured.get(k) == self.metadata[k] for k in
                        ('boot_id', 'boot_started_at', 'recorder_instance_sha256', 'inventory_sha256',
                         'host_sha256', 'storage_sha256', 'recorder_config_sha256')), 'host_instance_drift')
        else:
            self.metadata = measured
        return measured

    def exchange(self, request):
        transport.checked_payload(request)
        result = self.hooks.exchange(request)
        return transport.checked_receipt(request, result, result.get('http_status'))

    def preflight(self):
        self.check(22)
        self.check_host()
        request = {'system_id': normal.SYSTEM, 'contract': normal.PREFLIGHT_CONTRACT, 'request_id': str(uuid.uuid4())}
        begin, mono = self.clock(), self.monotonic()
        receipt = self.exchange(request)
        end, end_mono = self.clock(), self.monotonic()
        require(end >= begin and abs((end - begin) - (end_mono - mono)) <= .5, 'clock_probe_inconsistent')
        remote = receipt['received_at_unix']
        low, high = remote - end, remote - begin
        bound = max(abs(low), abs(high))
        self.ledger.audit('clock_preflight', {'request_id': request['request_id'], 'local_started_at': begin,
            'local_finished_at': end, 'monotonic_elapsed': end_mono - mono, 'receiver_time': remote,
            'offset_lower': low, 'offset_upper': high, 'conservative_bound': bound, 'receipt': receipt})
        require(bound <= self.config['clock_bound_seconds'], 'clock_bound_exceeded')
        require(receipt['ready'], 'receiver_not_ready')
        require(receipt['bindings'] == {k: self.p[k] for k in normal.capture.BINDINGS}
                and receipt['policy_sha256'] == core.digest(self.p)
                and receipt['receiver_source_sha256'] == self.config['receiver_source_sha256'], 'receiver_binding_drift')
        # The first finite normal trial requires no prior state under this new
        # identity. A future installation may archive old state explicitly; this
        # driver never deletes or adopts a different producer's durable history.
        require(receipt['state_ack'] == normal.state_ack(self.state, self.roster_boot), 'receiver_state_disagreement')
        self.check()
        return receipt

    def report(self, kind):
        self.check(115)
        self.preflight()
        number = self.ledger.reserve(kind)
        require(number == (self.state['last_sequence'] + 1 if self.state else 1), 'shared_sequence_disagreement')
        collected = self.hooks.collect(kind, number, copy.deepcopy(self.state))
        require(isinstance(collected, dict) and collected.get('report_ready') is True, 'collection_incomplete')
        evidence = collected['evidence']
        payload = {'system_id': normal.SYSTEM, 'contract': normal.CONTRACT, 'kind': kind,
            'observed_at': normal.stamp(evidence['observed_at']),
            'recorder_instance_sha256': collected['recorder_instance_sha256'], 'evidence': evidence}
        transport.checked_payload(payload)
        require(payload['recorder_instance_sha256'] == self.metadata['recorder_instance_sha256']
                and evidence['boot_id'] == self.metadata['boot_id']
                and evidence['boot_started_at'] == self.metadata['boot_started_at']
                and evidence['sequence'] == number
                and all(evidence[k] == self.p[k] for k in normal.capture.BINDINGS), 'collected_binding_drift')
        self.ledger.audit('collected_measurements', collected)
        # Repeat actual state/source/instance checks after collection, before any
        # report can leave the host. A drift retains this reserved sequence.
        self.preflight()
        self.ledger.sending(number, payload)
        receipt = self.exchange(payload)
        result, _, roster_boot = normal.advance_trusted(self.p, self.state, self.roster_boot,
                                                       payload, receipt['received_at_unix'])
        require(receipt['state_ack'] == normal.state_ack(result['state'], roster_boot), 'committed_state_disagreement')
        self.state, self.roster_boot = result['state'], roster_boot
        self.ledger.accepted(number, receipt, self.state, self.roster_boot)
        return self.preflight()['evaluation']

    def wait(self, seconds, *, reason):
        end = self.monotonic() + seconds
        self.ledger.audit('wait_started', {'reason': reason, 'seconds': seconds, 'started_at': self.clock()})
        while self.monotonic() < end:
            self.check(end - self.monotonic() + 115)
            self.sleep(min(30, end - self.monotonic()))
        self.ledger.audit('wait_finished', {'reason': reason, 'finished_at': self.clock()})

    def execute(self):
        self.check(650)
        self.hooks.arm()
        self.preflight()
        require(self.clock() + self.config['roster_window_seconds']
                <= self.metadata['boot_started_at'] + 120, 'authentic_boot_capture_window_missed')
        self.report('boot_roster')
        require(self.state.get('boot_inventory') is not None, 'boot_cohort_incomplete')
        # Use the full 300 monotonic seconds after correlated first acceptance.
        # This is conservative under the bounded clock; no wall-clock rewrite.
        self.wait(300, reason='original_five_minute_gate')
        self.report('boot_roster')
        require(self.state.get('baseline') is not None, 'frozen_cohort_unavailable')
        self.evaluations['fresh'] = self.report('recording')
        self.wait(self.config['pause_seconds'], reason='reporting_paused_only')
        self.evaluations['stale'] = self.preflight()['evaluation']
        stale = self.evaluations['stale']
        require(stale['field_state'] == 'report_stale'
                and all(v == 'unknown' for v in stale['view_states'].values()), 'stale_confidence_not_withdrawn')
        self.report('boot_roster')
        self.evaluations['resumed'] = self.report('recording')
        before, after = self.evaluations['fresh'], self.evaluations['resumed']
        recovered_views = sorted(k for k, v in before['view_states'].items()
                                 if v == 'sampled_recording' and after['view_states'].get(k) == 'sampled_recording')
        return {'outcome': 'PASS' if recovered_views else 'INCOMPLETE',
                'reason': 'finite_evidence_transition_demonstrated' if recovered_views else 'no_complete_sampled_transition',
                'sampled_transition_views': recovered_views,
                'all_views_qualified': before['status'] == after['status'] == 'qualified_sampled',
                'evaluations': self.evaluations}


def run(config, *, hooks=None, clock=time.time, monotonic=time.monotonic, sleep=time.sleep):
    if not active(config):
        return {'outcome': 'DISABLED', 'reason': 'startup_observation_disabled', 'observation_enabled': False}
    # No cleanup mutation occurs for an invalid or already-consumed plan.
    validate(config, clock())
    marker = Path(config['disable_file'])
    if marker.exists() or marker.is_symlink():
        return {'outcome': 'DISABLED', 'reason': 'startup_observation_disabled', 'observation_enabled': False}
    if hooks is None:
        from .argus_startup_runtime import Runtime
        hooks = Runtime(config)
    ledger = Ledger(config)
    engine = Engine(config, hooks, ledger, clock=clock, monotonic=monotonic, sleep=sleep)
    result = {'outcome': 'INCOMPLETE', 'reason': 'execution_interrupted', 'evaluations': {}}
    try:
        result = engine.execute()
    except Stop as exc:
        result.update(outcome='BLOCKED', reason=str(exc), evaluations=engine.evaluations)
    except (Exception, KeyboardInterrupt):
        # Runtime or provider exception values may contain host-local details.
        result.update(outcome='UNKNOWN', reason='execution_failed_or_interrupted', evaluations=engine.evaluations)
    finally:
        closed = False
        close_request = {'system_id': normal.SYSTEM, 'contract': normal.CLOSE_CONTRACT,
                         'request_id': str(uuid.uuid4()), 'observation_deployment_id': config['plan_id']}
        try:
            ledger.audit('closure_reserved', close_request)
        except Exception:
            pass
        try:
            receipt = engine.exchange(close_request)
            ledger.audit('closure_accepted', receipt)
            closed = receipt['closed'] is True
        except (Exception, KeyboardInterrupt):
            try:
                ledger.audit('closure_unknown', {'reason': 'close_delivery_unknown_no_retry'})
            except Exception:
                pass
        cleanup = {}
        try:
            cleanup = hooks.finish()
            ledger.audit('runtime_cleanup', cleanup)
            runtime_disabled = isinstance(cleanup, dict) and cleanup.get('disabled') is True
        except (Exception, KeyboardInterrupt):
            runtime_disabled = False
            try:
                ledger.audit('runtime_cleanup_unknown', {'reason': 'runtime_cleanup_failed'})
            except Exception:
                pass
        # Runtime validates this exact root-owned control path before arm.
        # Its marker is independent of the per-run marker and receiver closure.
        marker_disabled = False
        try:
            marker = Path(config['disable_file'])
            protected_ancestors(marker.parent)
            fd = os.open(marker, os.O_CREAT | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
            marker_disabled = True
        except (OSError, ValueError):
            pass
        accounted = (isinstance(cleanup, dict) and cleanup.get('accounting_complete') is True
                     and cleanup.get('caps_verified') is True and cleanup.get('loaded_during_capture') is True)
        result.update(resource_verification_complete=accounted,
                      resource_verification=cleanup if isinstance(cleanup, dict) else {})
        if not accounted and result['outcome'] == 'PASS':
            result.update(outcome='INCOMPLETE' if isinstance(cleanup, dict) and cleanup.get('caps_verified') is True else 'UNKNOWN',
                          reason='required_resource_verification_incomplete')
        result.update(plan_id=config['plan_id'], expires_at=config['expires_at'],
            receiver_closed=closed, runtime_disabled=runtime_disabled,
            sender_disabled=marker_disabled, observation_enabled=False if closed and marker_disabled and runtime_disabled else None,
            credential_revocation='not_performed_by_observation_supervisor',
            closure_unknown=not closed, independent_receiver_expiry=config['expires_at'])
        if not (closed and runtime_disabled and marker_disabled):
            result.update(outcome='UNKNOWN', reason='cleanup_incomplete_review_required')
        ledger.finish(result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', required=True)
    args = parser.parse_args()
    path = Path(args.config)
    require(str(path) == '/var/lib/bmes-argus-observation/startup-config.json', 'unsupported_startup_config_path')
    protected_ancestors(path.parent)
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and not path.is_symlink() and info.st_uid == 0
            and stat.S_IMODE(info.st_mode) == 0o600 and info.st_nlink == 1
            and info.st_size <= 65536, 'unprotected_startup_configuration')
    config = json.loads(path.read_text())
    if active(config):
        validate(config, time.time())
        def interrupted(_signum, _frame):
            raise Stop('independent_runtime_deadline_or_stop')
        signal.signal(signal.SIGTERM, interrupted)
        signal.signal(signal.SIGALRM, interrupted)
        signal.setitimer(signal.ITIMER_REAL, max(.001, config['expires_at'] - time.time() - 30))
    try:
        result = run(config)
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    return 0 if result['outcome'] in {'PASS', 'DISABLED'} else 2


if __name__ == '__main__':
    raise SystemExit(main())
