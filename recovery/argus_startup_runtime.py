"""Uninstalled Argus finite startup hooks: fixed reads/workers/sender only.

Requires an already running, approved capped unit. Never installs or launches a
unit, changes a camera, reads a reporting key as root, invokes a model, or sends a
staff notification. The engine owns durable claims, sequence and receiver state.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import pwd
import re
import socket
import stat
import subprocess
import sys
import time
import uuid

from . import argus_baseline_recording as recording
from . import argus_normal_transport as transport
from . import boot_inventory as core
from . import boot_inventory_capture as capture
from . import boot_source_witness as presence
from .staged import argus_normal_guard as normal


BASE = Path('/var/lib/bmes-argus-observation')
REPORT_ROOT = Path('/home/bmesecurity/argus-normal-observation')
CONTROL = BASE / 'control'
DEFAULT_CONFIG = {'mode': 'disabled', 'policy_status': 'PROPOSED', 'approval': False,
    'system': 'argus-ser5', 'plan_id': None, 'issued_at': None, 'expires_at': None,
    'normal_policy': None, 'source_sha256': None, 'machine_sha256': None,
    'recorder_config_sha256': None, 'recording_volume_path': None, 'receiver_source_sha256': None,
    'state_root': str(BASE / 'startup-state'), 'disable_file': str(CONTROL / 'OBSERVATION_DISABLED'),
    'unit_name': None, 'maximum_reports': 5, 'roster_window_seconds': 10,
    'pause_seconds': 185, 'clock_bound_seconds': 2, 'cleanup_reserve_seconds': 30}
UNIT_FIELDS = ('Id', 'LoadState', 'ActiveState', 'Type', 'User', 'ControlGroup', 'InvocationID',
    'CPUAccounting', 'MemoryAccounting', 'CPUQuotaPerSecUSec', 'MemoryMax', 'RuntimeMaxUSec', 'TimeoutStopUSec', 'PrivateTmp',
    'NoNewPrivileges', 'ProtectSystem', 'ProtectHome', 'KillMode', 'Nice', 'ReadWritePaths',
    'RuntimeDirectory', 'RuntimeDirectoryMode', 'CPUUsageNSec', 'MemoryPeak', 'MemoryCurrent',
    'TasksCurrent', 'IOReadBytes', 'IOWriteBytes')


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def seconds(value):
    require(isinstance(value, str) and value and value != 'infinity', 'unit_time_unbounded')
    tokens = re.findall(r'(\d+(?:\.\d+)?)(us|ms|s|min|h)', value)
    require(tokens and ''.join(n + unit for n, unit in tokens) == value.replace(' ', ''), 'unit_time_unknown')
    return sum(float(n) * {'us': .000001, 'ms': .001, 's': 1, 'min': 60, 'h': 3600}[unit] for n, unit in tokens)


def checked_config(config):
    require(isinstance(config, dict) and set(config) == set(DEFAULT_CONFIG), 'startup_config_schema')
    require(config['mode'] == 'observe' and config['policy_status'] == 'APPROVED' and config['approval'] is True
            and config['system'] == 'argus-ser5' and core._uuid(config['plan_id']), 'startup_scope_inactive')
    plan = uuid.UUID(config['plan_id']).hex
    p = config['normal_policy']; capture._policy(p)
    require(p['observation_deployment_id'] == config['plan_id']
            and p.get('observation_issued_at') == config['issued_at']
            and p.get('observation_expires_at') == config['expires_at'], 'startup_normal_window_binding')
    require(core._number(config['issued_at']) and core._number(config['expires_at'])
            and 0 < config['issued_at'] < config['expires_at'] <= config['issued_at'] + 1800,
            'startup_finite_window_required')
    require(config['state_root'] == str(BASE / 'startup-state')
            and config['disable_file'] == str(CONTROL / 'OBSERVATION_DISABLED')
            and config['unit_name'] == 'bmes-argus-startup-' + plan[:12], 'startup_paths_or_unit_unscoped')
    require((config['maximum_reports'], config['roster_window_seconds'], config['pause_seconds'],
             config['clock_bound_seconds'], config['cleanup_reserve_seconds']) == (5, 10, 185, 2, 30),
            'startup_policy_unreviewed')
    require(all(core._hash(config[k]) for k in ('machine_sha256', 'recorder_config_sha256', 'receiver_source_sha256')),
            'startup_bindings_missing')
    volume = config['recording_volume_path']
    require(isinstance(volume, str) and Path(volume).is_absolute() and '..' not in Path(volume).parts,
            'startup_volume_unscoped')
    commit = p.get('candidate_commit')
    require(isinstance(commit, str) and re.fullmatch('[0-9a-f]{40}', commit), 'startup_candidate_missing')
    expected_sources = set(recording.SOURCE_MODULES) | set(recording.OPTIONAL_SHARED_MODULES)
    require(isinstance(config['source_sha256'], dict) and set(config['source_sha256']) == expected_sources
            and p['collector_sha256'] == core.digest(config['source_sha256']), 'startup_release_binding')
    return Path('/opt/bmes-argus-observation/candidates') / commit, Path('/run/bmes-argus-baseline-' + plan)


def check_unit(config, properties, membership, *, strict=True):
    _, run_root = checked_config(config)
    name = config['unit_name'] + '.service'
    group = '/system.slice/' + name
    require(properties.get('Id') == name and properties.get('LoadState') == 'loaded'
            and properties.get('User') == 'root' and properties.get('ControlGroup') == group
            and membership == '0::' + group
            and re.fullmatch('[0-9a-f]{32}', properties.get('InvocationID', '')), 'startup_unit_identity_unverified')
    expected = {'ActiveState': 'active', 'Type': 'exec', 'CPUAccounting': 'yes', 'MemoryAccounting': 'yes', 'CPUQuotaPerSecUSec': '400ms',
        'MemoryMax': '536870912', 'PrivateTmp': 'yes', 'NoNewPrivileges': 'yes', 'ProtectSystem': 'strict',
        'ProtectHome': 'read-only', 'KillMode': 'control-group', 'Nice': '10',
        'RuntimeDirectory': run_root.name, 'RuntimeDirectoryMode': '0700'}
    caps = all(properties.get(k) == v for k, v in expected.items())
    caps = caps and set(properties.get('ReadWritePaths', '').split()) == {
        config['state_root'], str(CONTROL), str(run_root)}
    try:
        caps = caps and 90 <= seconds(properties.get('RuntimeMaxUSec')) <= min(1800, config['expires_at'] - config['issued_at'])
        caps = caps and 0 < seconds(properties.get('TimeoutStopUSec')) <= 2
    except ValueError:
        caps = False
    require(caps or not strict, 'startup_unit_caps_unverified')
    return caps


def protected_directory(path, mode=None):
    path = Path(path)
    require(not any(p.is_symlink() for p in (path, *path.parents)), 'startup_directory_symlink')
    for directory in (path, *path.parents):
        st = directory.lstat()
        require(stat.S_ISDIR(st.st_mode) and st.st_uid == 0 and not st.st_mode & 0o022,
                'startup_directory_unprotected')
    require(mode is None or stat.S_IMODE(path.lstat().st_mode) == mode, 'startup_directory_mode')


def write_new(path, value):
    raw = transport.canonical(value) + b'\n'
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    fd = os.open(Path(path).parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


class Local:
    def host(self):
        account = pwd.getpwnam('bmesecurity')
        require(os.geteuid() == 0 and socket.gethostname() == 'bmesecurity-SER'
                and (account.pw_uid, account.pw_gid, account.pw_dir) == (1000, 1000, '/home/bmesecurity'),
                'startup_actual_account_required')

    def unit(self, name):
        argv = ['/usr/bin/systemctl', 'show', name + '.service']
        for field in UNIT_FIELDS:
            argv.extend(['-p', field])
        result = subprocess.run(argv, capture_output=True, text=True, timeout=3,
                                env={'PATH': '/usr/bin:/bin', 'LANG': 'C', 'LC_ALL': 'C'})
        require(result.returncode == 0 and len(result.stdout) <= 16384, 'startup_unit_read_failed')
        return dict(line.split('=', 1) for line in result.stdout.splitlines() if '=' in line)

    def membership(self):
        return presence.bounded_read('/proc/self/cgroup', 4096).decode().strip()

    def directories(self, config, run_root):
        protected_directory(BASE)
        protected_directory(CONTROL, 0o755)
        protected_directory(Path(config['state_root']), 0o700)
        protected_directory(run_root, 0o700)

    def sources(self, config, root):
        require(Path(__file__).resolve() == root / 'recovery/argus_startup_runtime.py', 'startup_runtime_location_drift')
        for directory in (root, *root.parents):
            protected_directory(directory)
        recording.verify_sources(config['source_sha256'])
        for name in config['source_sha256']:
            path = root / 'recovery' / (name + '.py')
            protected_directory(path.parent)
            st = path.lstat()
            require(stat.S_ISREG(st.st_mode) and not path.is_symlink() and st.st_uid == 0
                    and st.st_nlink == 1 and not st.st_mode & 0o022, 'startup_source_unprotected')

    def marker(self, path):
        return Path(path).exists() or Path(path).is_symlink()

    def empty(self, root):
        return not any(root.iterdir())

    def write(self, path, value):
        write_new(path, value)

    def read_owned(self, path):
        st = path.lstat()
        require(stat.S_ISREG(st.st_mode) and not path.is_symlink() and st.st_uid == 0
                and stat.S_IMODE(st.st_mode) == 0o600 and st.st_nlink == 1, 'startup_receipt_unprotected')
        return json.loads(presence.bounded_read(path, 16384))

    def metadata(self, config):
        reader = presence.ActualReader({'machine_sha256': config['machine_sha256'], 'maximum_seconds': 75})
        instance = reader.instance()
        objects = presence.configuration(json.loads(presence.bounded_read(presence.ROOT / 'Media/XML/objects.json', 8388608)))
        config_path = presence.ROOT / 'Media/XML/config.json'
        config_sha = hashlib.sha256(presence.bounded_read(config_path, 8388608)).hexdigest()
        volume = recording.recording.disk(config['recording_volume_path'])
        final_instance = reader.instance()
        require(final_instance == instance and
            presence.configuration(json.loads(presence.bounded_read(presence.ROOT / 'Media/XML/objects.json', 8388608)))['sha256'] == objects['sha256']
            and hashlib.sha256(presence.bounded_read(config_path, 8388608)).hexdigest() == config_sha,
            'startup_metadata_read_drift')
        return {'boot_id': instance['boot_id'], 'boot_started_at': instance['boot_started_at'],
            'recorder_instance_sha256': core.digest(instance), 'inventory_sha256': objects['sha256'],
            'recorder_config_sha256': config_sha,
            'host_sha256': core.digest({'system': 'argus-ser5', 'host': socket.gethostname(), 'runtime_uid': 1000}),
            'storage_sha256': core.digest({config['recording_volume_path']: volume['identity']}),
            'storage': {'mount_verified': True, 'free_percent': volume['free_percent'],
                        'available_bytes': volume['available_bytes'], 'total_bytes': volume['total_bytes']}}

    def run(self, argv, raw, timeout, output_limit):
        return transport.bounded_report_run(argv, input=raw, timeout=timeout, output_limit=output_limit)


class Runtime:
    def __init__(self, config, *, local=None, clock=time.time):
        self.config, self.clock = config, clock
        self.active = (isinstance(config, dict) and config.get('mode') == 'observe'
                       and config.get('policy_status') == 'APPROVED' and config.get('approval') is True)
        self.local = local if local is not None else Local()
        if self.active:
            self.root, self.run_root = checked_config(config)

    def guard(self, reserve=0, *, cleanup=False):
        self.local.host()
        properties = self.local.unit(self.config['unit_name'])
        caps = check_unit(self.config, properties, self.local.membership(), strict=not cleanup)
        self.local.directories(self.config, self.run_root)
        if not cleanup:
            self.local.sources(self.config, self.root)
            require(self.config['issued_at'] <= self.clock() < self.config['expires_at'] - reserve, 'startup_lease_expired')
            require(not any(self.local.marker(path) for path in (self.config['disable_file'], REPORT_ROOT / 'OBSERVATION_DISABLED',
                        self.run_root / 'OBSERVATION_DISABLED')), 'startup_disabled')
        return properties, caps

    def metadata(self):
        if not self.active:
            return {'disabled': True}
        self.guard(self.config['cleanup_reserve_seconds'])
        value = self.local.metadata(self.config)
        p = self.config['normal_policy']
        require(all(value[k] == p[k] for k in ('inventory_sha256', 'host_sha256', 'storage_sha256'))
                and value['recorder_config_sha256'] == self.config['recorder_config_sha256'], 'startup_metadata_binding_drift')
        return value

    def ownership(self, properties):
        return {'schema_version': 1, 'plan_id': self.config['plan_id'], 'unit_name': self.config['unit_name'],
                'invocation_id': properties['InvocationID'], 'issued_at': self.config['issued_at'],
                'expires_at': self.config['expires_at']}

    def owned(self, properties):
        require(self.local.read_owned(self.run_root / 'ownership.json') == self.ownership(properties), 'startup_ownership_drift')

    def arm(self):
        if not self.active:
            return {'disabled': True}
        properties, _ = self.guard(self.config['cleanup_reserve_seconds'])
        require(self.local.empty(self.run_root), 'startup_runtime_already_used')
        self.local.write(self.run_root / 'ownership.json', self.ownership(properties))
        return {'armed': True, 'run_root': str(self.run_root)}

    def collect(self, kind, sequence, receiver_state):
        if not self.active:
            return {'disabled': True, 'report_ready': False}
        require(kind in {'boot_roster', 'recording'} and type(sequence) is int and sequence > 0, 'startup_worker_scope')
        properties, _ = self.guard(90 + self.config['cleanup_reserve_seconds']); self.owned(properties)
        expected = self.metadata()
        request = {'config': self.config, 'kind': kind, 'sequence': sequence,
                   'receiver_state': receiver_state, 'expected_metadata': expected}
        raw = transport.canonical(request); require(len(raw) <= 131072, 'startup_worker_input_limit')
        argv = ['/usr/bin/env', '--chdir=' + str(self.root), '/usr/bin/python3', '-E', '-s', '-B', '-m',
                'recovery.argus_startup_runtime', '--worker']
        result = self.local.run(argv, raw, 90, 262144)
        require(result.returncode == 0 and len(result.stdout) <= 262144, 'startup_worker_failed_or_unknown')
        value = json.loads(result.stdout)
        require(isinstance(value, dict) and value.get('report_ready') is True
                and value.get('recorder_instance_sha256') == expected['recorder_instance_sha256'], 'startup_worker_result_unverified')
        transport.structural_evidence(value['evidence'], kind)
        require(value['evidence']['sequence'] == sequence and value['evidence']['boot_id'] == expected['boot_id']
                and all(value['evidence'][key] == self.config['normal_policy'][key] for key in capture.BINDINGS), 'startup_worker_binding_drift')
        final = self.metadata()
        require(all(final[k] == expected[k] for k in expected if k != 'storage'), 'startup_changed_during_worker')
        self.guard(self.config['cleanup_reserve_seconds'])
        return value

    def exchange(self, request):
        if not self.active:
            return {'disabled': True}
        # The separately reviewed transport recognizes bounded preflight and
        # close lifecycle requests; it never accepts arbitrary command text.
        transport.checked_payload(request)
        close_only = request.get('contract') == normal.CLOSE_CONTRACT
        if close_only:
            require(request['observation_deployment_id'] == self.config['plan_id'], 'startup_close_scope')
            properties, _ = self.guard(cleanup=True)
            self.local.sources(self.config, self.root)
            self.owned(properties)
        else:
            self.guard(22)
        argv = ['/usr/sbin/runuser', '-u', 'bmesecurity', '--', '/usr/bin/env', '--chdir=' + str(self.root),
                '/usr/bin/python3', '-E', '-s', '-B', '-m', 'recovery.argus_normal_transport', 'send', '--policy',
                str(REPORT_ROOT / 'transport-send.json')]
        result = self.local.run(argv, transport.canonical(request), 22, 4096)
        require(result.returncode == 0 and len(result.stdout) <= 4096, 'startup_delivery_unknown')
        return json.loads(result.stdout)

    def finish(self):
        if not self.active:
            return {'disabled': True, 'not_started': True}
        properties, caps = self.guard(cleanup=True)
        # Cleanup is allowed after expiry/cancellation; it never clears markers.
        outcomes = {}
        for name, path in (('run', self.run_root / 'OBSERVATION_DISABLED'),
                           ('control', Path(self.config['disable_file']))):
            try:
                if not self.local.marker(path):
                    self.local.write(path, {'disabled_at': self.clock(), 'plan_id': self.config['plan_id']})
                self.local.read_owned(path)
                outcomes[name] = True
            except (OSError, ValueError, TypeError):
                outcomes[name] = False
        # Capture again after marker writes while the caller's unit is loaded.
        captured = self.local.unit(self.config['unit_name'])
        require(captured.get('InvocationID') == properties['InvocationID'], 'startup_accounting_invocation_changed')
        check_unit(self.config, captured, self.local.membership(), strict=False)
        properties = captured
        values = {}
        for key in ('CPUUsageNSec', 'MemoryPeak', 'MemoryCurrent', 'TasksCurrent', 'IOReadBytes', 'IOWriteBytes'):
            try:
                number = int(properties[key]); values[key] = number if 0 <= number < 2**64 - 1 else None
            except (ValueError, TypeError, KeyError):
                values[key] = None
        complete = values['CPUUsageNSec'] is not None and values['MemoryPeak'] is not None and values['MemoryPeak'] > 0
        return {'disabled': all(outcomes.values()), 'disable_markers': outcomes,
                'unit': self.config['unit_name'], 'captured_at': self.clock(),
                'resources': values, 'accounting_complete': complete,
                'required_accounting_fields': ['CPUUsageNSec', 'MemoryPeak'], 'caps_verified': caps,
                'loaded_during_capture': properties['LoadState'] == 'loaded'}


def worker(request):
    require(isinstance(request, dict) and set(request) == {'config', 'kind', 'sequence', 'receiver_state', 'expected_metadata'},
            'startup_worker_request_schema')
    runtime = Runtime(request['config'])
    if not runtime.active:
        return {'disabled': True, 'report_ready': False}
    require(request['kind'] in {'boot_roster', 'recording'} and type(request['sequence']) is int
            and request['sequence'] > 0, 'startup_worker_scope')
    properties, _ = runtime.guard(90 + runtime.config['cleanup_reserve_seconds']); runtime.owned(properties)
    before = runtime.metadata()
    require(all(before[k] == request['expected_metadata'][k] for k in before if k != 'storage'), 'startup_worker_preflight_drift')
    c, p = runtime.config, runtime.config['normal_policy']
    if request['kind'] == 'recording':
        cp = {**recording.DEFAULT_POLICY, 'mode': 'observe', 'policy_status': 'APPROVED', 'approval': True,
            'evaluator_policy': p, 'source_sha256': c['source_sha256'], 'machine_sha256': c['machine_sha256'],
            'recorder_config_sha256': c['recorder_config_sha256'], 'recorder_instance_sha256': before['recorder_instance_sha256'],
            'issued_at': c['issued_at'], 'expires_at': c['expires_at'] - c['cleanup_reserve_seconds'],
            'disable_file': str(runtime.run_root / 'OBSERVATION_DISABLED')}
        return recording.collect_baseline(cp, request['receiver_state'], request['sequence'])
    require(request['kind'] == 'boot_roster' and type(request['sequence']) is int and request['sequence'] > 0,
            'startup_worker_scope')
    now = time.time()
    pp = {**presence.DEFAULT_POLICY, 'mode': 'observe', 'policy_status': 'APPROVED', 'approval': True,
        'issued_at': now, 'expires_at': min(now + 90, c['expires_at'] - c['cleanup_reserve_seconds']),
        'window_seconds': c['roster_window_seconds'], 'machine_sha256': c['machine_sha256'],
        'configuration_sha256': p['inventory_sha256'], 'helper_sha256': c['source_sha256']['boot_source_witness']}
    measured = presence.collect_presence(pp)
    after = runtime.metadata()
    require(all(after[k] == before[k] for k in before if k != 'storage'), 'startup_changed_during_roster')
    evidence = {key: p[key] for key in capture.BINDINGS}
    for key in ('boot_id', 'boot_started_at', 'recorder_instance_sha256', 'measurement_started_at',
                'observed_at', 'configured_views', 'witnesses'):
        evidence[key] = measured[key]
    evidence.update(schema_version=1, contract=capture.CONTRACT, configuration_unchanged=True,
                    boot_identity_verified=True, sequence=request['sequence'], storage=after['storage'])
    transport.structural_evidence(evidence, 'boot_roster')
    return {'report_ready': True, 'evidence': evidence, 'recorder_instance_sha256': before['recorder_instance_sha256'],
            'view_audit': measured['unknowns']}


def main():
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('--worker', action='store_true')
    args = parser.parse_args()
    if not args.worker:
        parser.error('worker entrypoint only; no unit or hook is launched')
    try:
        raw = transport.read_active_input(sys.stdin, timeout=5)
        require(len(raw) <= 131072, 'startup_worker_input_limit')
        request = json.loads(raw, object_pairs_hook=transport._pairs,
                             parse_constant=lambda _: (_ for _ in ()).throw(ValueError('nonfinite_json')))
        result = worker(request)
        output = transport.canonical(result); require(len(output) <= 262144, 'startup_worker_output_limit')
        print(output.decode(), flush=True)
        return 0 if result.get('report_ready') else 1
    except BaseException:
        print('{"report_ready":false,"outcome":"worker_failed_or_unknown"}', flush=True)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
