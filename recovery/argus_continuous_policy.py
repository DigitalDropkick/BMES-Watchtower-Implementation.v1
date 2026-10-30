"""One-use Argus 7190 recording-policy change; never a repair executor.

Prepare and review a root-private plan first. Apply/rollback require that exact
plan's SHA256. Each mutating HTTP request is durably UNKNOWN before transmission.
No request is retried, including a timeout or an uncertain persistence outcome.
No credentials, camera addresses, raw configuration or footage are exported.
"""
import argparse
import copy
import fcntl
import hashlib
import json
import os
from pathlib import Path
import pwd
import re
import signal
import socket
import stat
import subprocess
import time
import urllib.request
import uuid


VIEWS = (11, 12, 13, 14, 15, 16)
UNIT = 'AgentDVR.service'
AGENT = Path('/opt/AgentDVR/Agent')
OBJECTS = Path('/opt/AgentDVR/Media/XML/objects.json')
CONFIG = Path('/opt/AgentDVR/Media/XML/config.json')
MACHINE_SHA256 = 'd3133250ed98803ab86cbf969b919816513540699a2932e204f2d418e9143bd6'
AGENT_SHA256 = '408209c1287cbb555ac9bd662e9198306ca4f7fe8197b3b896e5b7fe3b0749b5'
# Agent is a .NET single-file bundle. The inspected handler implementation is
# embedded here; pin it directly as well as hashing the entire executable.
CORELOGIC_OFFSET = 30956608
CORELOGIC_LENGTH = 20495360
CORELOGIC_SHA256 = '0b87785114841b082506649ceae3c2a71e7cfb74368525e37ea60f5975efc5c1'
CONTRACT = 'argus-7190-six-view-continuous-v1'
MAX_SECONDS = 60
PERSIST_SECONDS = 10


class Refused(Exception):
    """Only fixed codes and safe numeric IDs may cross the CLI boundary."""


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise Refused('http_redirect_rejected')


def require(ok, code):
    if not ok:
        raise Refused(code)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def digest(value):
    return sha(json.dumps(value, sort_keys=True, separators=(',', ':'),
                          allow_nan=False).encode())


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      allow_nan=False).encode() + b'\n'


def decode(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            require(key not in out, 'duplicate_json_key')
            out[key] = value
        return out
    try:
        return json.loads(raw.decode('utf-8-sig'), object_pairs_hook=pairs,
                          parse_constant=lambda _: (_ for _ in ()).throw(Refused('invalid_number')))
    except Refused:
        raise
    except Exception:
        raise Refused('invalid_json') from None


def bounded_file(path, limit=8 * 1024 * 1024):
    require(not path.is_symlink() and path.is_file(), 'unsafe_source_file')
    with path.open('rb') as stream:
        data = stream.read(limit + 1)
    require(len(data) <= limit, 'source_too_large')
    return data


def read_boot_id():
    # Linux's procfs sysctl reader can reject the generic8MiB file read with
    # ENOMEM. A canonical UUID plus newline is37bytes; bound this source to64.
    raw = bounded_file(Path('/proc/sys/kernel/random/boot_id'), 64)
    try:
        value = raw.decode('ascii').strip()
        require(str(uuid.UUID(value)) == value, 'invalid_boot_identity')
        return value
    except Refused:
        raise
    except Exception:
        raise Refused('invalid_boot_identity') from None


def camera_map(objects):
    require(type(objects.get('Version')) is int and objects['Version'] == 7190,
            'wrong_recorder_build')
    cameras = objects.get('cameras')
    require(isinstance(cameras, list), 'invalid_camera_inventory')
    result = {}
    for camera in cameras:
        ident = camera.get('id') if isinstance(camera, dict) else None
        require(type(ident) is int and ident not in result, 'ambiguous_camera_inventory')
        result[ident] = camera
    require(set(VIEWS) <= set(result), 'missing_baseline_view')
    return result


def modes(objects):
    cameras = camera_map(objects)
    return {str(i): cameras[i].get('detector', {}).get('recordmode') for i in VIEWS}


def static_digest(objects):
    normalized = copy.deepcopy(objects)
    for camera in camera_map(normalized).values():
        if camera['id'] in VIEWS:
            camera['detector']['recordmode'] = 0
    return digest(normalized)


def counter_changes(before, after):
    """Describe only a known numeric counter; never exempt it from comparison."""
    differences = []
    for collection in ('cameras', 'microphones'):
        left = {item.get('id'): item for item in before.get(collection, []) if isinstance(item, dict)}
        right = {item.get('id'): item for item in after.get(collection, []) if isinstance(item, dict)}
        for ident in left.keys() & right.keys():
            old = left[ident].get('settings', {}).get('usedbytes')
            new = right[ident].get('settings', {}).get('usedbytes')
            if type(ident) is int and type(old) is int and type(new) is int and min(old, new) >= 0 and old != new:
                differences.append({'object_type': collection, 'object_id': ident,
                                    'field': 'settings.usedbytes', 'before': old, 'after': new})
    return differences


def mode_changes(before, after):
    left, right = modes(before), modes(after)
    return [{'view_id': ident, 'field': 'detector.recordmode',
             'before': left[str(ident)], 'after': right[str(ident)]}
            for ident in VIEWS if left[str(ident)] != right[str(ident)]]


def status_map(reply):
    require(isinstance(reply, dict) and isinstance(reply.get('objectList'), list),
            'invalid_status_reply')
    result = {}
    for item in reply['objectList']:
        if item.get('typeID') != 2 or item.get('id') not in VIEWS:
            continue
        ident = str(item['id'])
        require(ident not in result and isinstance(item.get('data'), dict),
                'ambiguous_runtime_view')
        data = item['data']
        result[ident] = {key: data.get(key) for key in
                         ('online', 'connected', 'connecting', 'recording', 'recordMode')}
    require(set(result) == {str(i) for i in VIEWS}, 'missing_runtime_view')
    return result


def healthy(status):
    for value in status.values():
        require(all(value.get(key) is True for key in ('online', 'connected', 'recording'))
                and value.get('connecting') is False, 'runtime_view_not_healthy')


def validate_snapshot(snapshot, plan=None, expected_live=None, disk_allowed=None):
    binding = snapshot['binding']
    require(binding.get('hostname') == 'bmesecurity-SER'
            and binding.get('machine_sha256') == MACHINE_SHA256
            and binding.get('agent_sha256') == AGENT_SHA256
            and binding.get('corelogic_sha256') == CORELOGIC_SHA256
            and binding.get('unit') == UNIT and binding.get('recorder_uid') == 0
            and type(binding.get('pid')) is int and binding['pid'] > 1,
            'wrong_host_or_recorder')
    require(type(snapshot['config'].get('Version')) is int
            and snapshot['config']['Version'] == 7190, 'wrong_recorder_build')
    cameras = camera_map(snapshot['objects'])
    for ident in VIEWS:
        camera = cameras[ident]
        require(camera.get('settings', {}).get('active') is True
                and camera.get('detector', {}).get('enabled') is True
                and camera.get('recorder', {}).get('recording') is True,
                'saved_view_precondition_failed')
    healthy(snapshot['status'])
    if plan:
        require(binding == plan['binding'], 'host_boot_pid_or_source_drift')
        require(snapshot['config_sha256'] == plan['config_sha256'], 'recorder_config_drift')
        require(static_digest(snapshot['objects']) == plan['static_objects_sha256'],
                'static_objects_drift_including_counters')
    for ident in VIEWS:
        key = str(ident)
        runtime_mode = snapshot['status'][key]['recordMode']
        disk_mode = cameras[ident]['detector']['recordmode']
        require(type(runtime_mode) is int and type(disk_mode) is int,
                'invalid_mode_type')
        if expected_live is not None:
            require(runtime_mode == expected_live[key], 'unexpected_live_mode')
        if disk_allowed is not None:
            require(disk_mode in disk_allowed[key], 'unexpected_persisted_mode')


def make_plan(snapshot, authorization_sha256, now):
    validate_snapshot(snapshot, expected_live={str(i): 0 for i in VIEWS},
                      disk_allowed={str(i): {0} for i in VIEWS})
    require(re.fullmatch(r'[0-9a-f]{64}', authorization_sha256) is not None,
            'missing_authorization_record_hash')
    return {'contract': CONTRACT, 'system': 'argus-ser5', 'view_ids': list(VIEWS),
            'plan_id': str(uuid.uuid4()), 'created_at_epoch': now,
            'expires_at_epoch': now + 600, 'authorization_sha256': authorization_sha256,
            'binding': snapshot['binding'], 'config_sha256': snapshot['config_sha256'],
            'objects_raw_sha256': snapshot['objects_raw_sha256'],
            'static_objects_sha256': static_digest(snapshot['objects']),
            'original_modes': {str(i): 0 for i in VIEWS},
            'original_detector_enabled': {str(i): True for i in VIEWS},
            'maximum_seconds': MAX_SECONDS, 'persistence_seconds': PERSIST_SECONDS,
            'recording_proof': 'Not provided by this setting transaction; collect independent evidence afterward.'}


def validate_plan(plan, now, *, rollback=False):
    require(plan.get('contract') == CONTRACT and plan.get('system') == 'argus-ser5'
            and plan.get('view_ids') == list(VIEWS)
            and plan.get('original_modes') == {str(i): 0 for i in VIEWS}
            and plan.get('original_detector_enabled') == {str(i): True for i in VIEWS}
            and plan.get('maximum_seconds') == MAX_SECONDS
            and plan.get('persistence_seconds') == PERSIST_SECONDS,
            'unsupported_plan_scope')
    require(type(plan.get('created_at_epoch')) in (int, float)
            and type(plan.get('expires_at_epoch')) in (int, float)
            and plan['expires_at_epoch'] - plan['created_at_epoch'] == 600
            and now >= plan['created_at_epoch'], 'invalid_plan_time')
    if not rollback:
        require(now < plan['expires_at_epoch'], 'plan_expired')
    require(re.fullmatch(r'[0-9a-f]{64}', plan.get('authorization_sha256', '')) is not None,
            'missing_authorization_record_hash')


class Journal:
    """Root-private append-only JSON events and exclusive per-phase claims."""
    def __init__(self, directory, *, create=False):
        self.directory = Path(directory)
        require(self.directory.is_absolute(), 'audit_path_not_absolute')
        for parent in self.directory.parents:
            require(not parent.is_symlink() and parent.stat().st_uid == 0
                    and not parent.stat().st_mode & 0o022, 'audit_parent_not_root_private')
        if create:
            self.directory.mkdir(mode=0o700, parents=False, exist_ok=False)
        for path in (self.directory, *self.directory.parents):
            require(not path.is_symlink(), 'audit_symlink')
            st = path.stat()
            require(st.st_uid == 0 and not st.st_mode & 0o022, 'audit_parent_not_root_private')
        require(stat.S_IMODE(self.directory.stat().st_mode) == 0o700,
                'audit_directory_not_private')

    def write_once(self, name, value):
        fd = os.open(self.directory/name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, 'wb') as stream:
            stream.write(canonical(value)); stream.flush(); os.fsync(stream.fileno())
        self.sync_dir()

    def sync_dir(self):
        fd = os.open(self.directory, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    def read(self, name):
        path = self.directory/name
        st = path.lstat()
        require(stat.S_ISREG(st.st_mode) and st.st_uid == 0
                and stat.S_IMODE(st.st_mode) == 0o600, 'unsafe_audit_file')
        return decode(bounded_file(path))

    def claim(self, phase, plan_hash):
        try:
            self.write_once(phase+'.claim.json', {'phase': phase, 'plan_sha256': plan_hash})
        except FileExistsError:
            raise Refused('phase_already_consumed') from None

    def events(self):
        path = self.directory/'events.jsonl'
        if not path.exists():
            return []
        st = path.lstat()
        require(stat.S_ISREG(st.st_mode) and st.st_uid == 0
                and stat.S_IMODE(st.st_mode) == 0o600, 'unsafe_audit_file')
        return [decode(line) for line in bounded_file(path).splitlines()]

    def append(self, value):
        path = self.directory/'events.jsonl'
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, 'wb') as stream:
            st = os.fstat(stream.fileno())
            require(st.st_uid == 0 and stat.S_IMODE(st.st_mode) == 0o600, 'unsafe_audit_file')
            stream.write(canonical(value)); stream.flush(); os.fsync(stream.fileno())
        self.sync_dir()


class ActualHost:
    def __init__(self):
        require(os.geteuid() == 0 and pwd.getpwnam('bmesecurity').pw_uid == 1000,
                'actual_root_account_required')
        self.deadline = time.monotonic() + MAX_SECONDS
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())

    def now(self):
        return time.time()

    def monotonic(self):
        return time.monotonic()

    def pause(self, seconds):
        require(self.monotonic() + seconds < self.deadline, 'transaction_deadline_expired')
        time.sleep(seconds)

    def remaining(self):
        left = self.deadline - self.monotonic()
        require(left > 0, 'transaction_deadline_expired')
        return min(2, left)

    def http(self, path):
        try:
            with self.opener.open('http://127.0.0.1:8090'+path, timeout=self.remaining()) as response:
                require(response.status == 200 and response.geturl() == 'http://127.0.0.1:8090'+path,
                        'unexpected_http_reply')
                raw = response.read(8 * 1024 * 1024 + 1)
            require(len(raw) <= 8 * 1024 * 1024, 'http_reply_too_large')
            return decode(raw)
        except Refused:
            raise
        except Exception:
            raise Refused('http_result_unknown') from None

    def guarded_configuration(self, verify_identity=None):
        """Reject a save/edit overlapping the status read, without retry."""
        raw_objects = bounded_file(OBJECTS)
        raw_config = bounded_file(CONFIG)
        status = status_map(self.http('/command/getObjects'))
        if verify_identity is not None:
            verify_identity()
        require(sha(bounded_file(OBJECTS)) == sha(raw_objects),
                'objects_changed_during_snapshot')
        require(sha(bounded_file(CONFIG)) == sha(raw_config),
                'config_changed_during_snapshot')
        return raw_objects, raw_config, status

    def snapshot(self):
        self.remaining()
        try:
            # Hash the large embedded assembly before opening the much shorter
            # settings/status coherence window. Metadata fences an executable
            # change while the guarded snapshot is being taken.
            before_binary = AGENT.stat()
            executable = bounded_file(AGENT, 100 * 1024 * 1024)
            require(len(executable) >= CORELOGIC_OFFSET + CORELOGIC_LENGTH,
                    'embedded_recorder_source_missing')
            binary_fields = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
            pid = int(subprocess.check_output(['/usr/bin/systemctl', 'show', UNIT,
                      '-p', 'MainPID', '--value'], timeout=self.remaining(), text=True).strip())
            proc = Path('/proc')/str(pid)
            require((proc/'exe').resolve() == AGENT, 'unexpected_recorder_executable')
            require(proc.stat().st_uid == 0, 'unexpected_recorder_owner')
            # /proc/stat's comm can contain spaces; split only after its final ')'.
            start_ticks = (proc/'stat').read_text().rsplit(')', 1)[1].split()[19]
            binding = {'hostname': socket.gethostname(), 'unit': UNIT, 'pid': pid,
                       'start_ticks': start_ticks, 'recorder_uid': proc.stat().st_uid,
                       'boot_id': read_boot_id(),
                       'machine_sha256': sha(bounded_file(Path('/etc/machine-id'), 128)),
                       'agent_sha256': sha(executable),
                       'corelogic_sha256': sha(executable[CORELOGIC_OFFSET:CORELOGIC_OFFSET+CORELOGIC_LENGTH]),
                       'helper_sha256': sha(bounded_file(Path(__file__).resolve()))}
            # Reject PID/boot changes even within this individual snapshot.
            def verify_identity():
                final_pid = int(subprocess.check_output(['/usr/bin/systemctl', 'show', UNIT,
                                '-p', 'MainPID', '--value'], timeout=self.remaining(), text=True).strip())
                after_binary = AGENT.stat()
                require(proc.exists() and (proc/'stat').read_text().rsplit(')', 1)[1].split()[19] == start_ticks
                        and final_pid == pid
                        and read_boot_id() == binding['boot_id']
                        and all(getattr(before_binary, field) == getattr(after_binary, field)
                                for field in binary_fields),
                        'snapshot_identity_drift')
            raw_objects, raw_config, status = self.guarded_configuration(verify_identity)
            return {'binding': binding, 'objects': decode(raw_objects), 'config': decode(raw_config),
                    'objects_raw_sha256': sha(raw_objects), 'config_sha256': sha(raw_config),
                    'status': status}
        except Refused:
            raise
        except Exception:
            raise Refused('snapshot_unavailable') from None

    def request(self, command, view):
        require(command in ('recordConstant', 'recordOnDetectOn', 'switchOn') and type(view) is int and view in VIEWS
                and (command != 'switchOn' or view == 11), 'unsupported_request')
        return self.http(f'/command/{command}?ot=2&oid={view}')


def execute(host, journal, plan, approved_hash, *, rollback=False):
    """Actual transaction logic; tests supply only the external host/journal."""
    phase = 'rollback' if rollback else 'apply'
    plan_hash = digest(plan)
    require(approved_hash == plan_hash, 'plan_approval_hash_mismatch')
    validate_plan(plan, host.now(), rollback=rollback)
    snapshot = host.snapshot()
    original = {str(i): 0 for i in VIEWS}
    if rollback:
        attempts = {event['view_id'] for event in journal.events()
                    if event.get('phase') == 'apply' and event.get('command') == 'recordConstant'
                    and event.get('outcome') == 'unknown_before_request'}
        require(attempts and attempts <= set(VIEWS), 'no_recorded_policy_attempt')
        expected = {key: value['recordMode'] for key, value in snapshot['status'].items()}
        allowed = {str(i): ({0, 6} if i in attempts else {0}) for i in VIEWS}
        require(all(expected[str(i)] in allowed[str(i)] for i in VIEWS), 'rollback_scope_drift')
        targets = [i for i in VIEWS if expected[str(i)] == 6]
    else:
        expected = original.copy()
        allowed = {str(i): {0} for i in VIEWS}
        targets = list(VIEWS)
    validate_snapshot(snapshot, plan, expected, allowed)
    journal.claim(phase, plan_hash)
    started = host.monotonic()
    authority_seconds = MAX_SECONDS if rollback else min(MAX_SECONDS, plan['expires_at_epoch'] - host.now())
    target_mode, command = (0, 'recordOnDetectOn') if rollback else (6, 'recordConstant')
    changed = []
    if rollback and not targets and modes(snapshot['objects']) == original:
        result = {'phase': phase, 'outcome': 'policy_setting_verified',
                  'changed_view_ids': [], 'plan_sha256': plan_hash,
                  'objects_sha256': snapshot['objects_raw_sha256'],
                  'static_objects_sha256': static_digest(snapshot['objects']),
                  'config_sha256': snapshot['config_sha256'], 'elapsed_seconds': 0,
                  'verified_changed_settings': [], 'all_other_object_fields_unchanged': True,
                  'recorder_config_unchanged': True,
                  'no_mutation_needed': True, 'post_change_growth_or_decode_proven': False}
        journal.write_once(phase+'.result.json', result)
        return result

    def check_deadline():
        if not rollback:
            require(host.now() < plan['expires_at_epoch'], 'plan_expired')
        require(host.monotonic() - started < authority_seconds, 'transaction_deadline_expired')

    def inspect():
        check_deadline()
        current = host.snapshot()
        journal.append({'phase': phase, 'outcome': 'read_only_checkpoint',
                        'at_epoch': host.now(), 'objects_sha256': current['objects_raw_sha256'],
                        'static_objects_sha256': static_digest(current['objects']),
                        'config_sha256': current['config_sha256'],
                        'binding': current['binding'], 'disk_modes': modes(current['objects']),
                        'known_counter_changes': counter_changes(snapshot['objects'], current['objects']),
                        'runtime_status': current['status']})
        validate_snapshot(current, plan, expected, allowed)
        return current

    def send(operation, view):
        check_deadline()
        request_id = str(uuid.uuid4())
        facts = {'phase': phase, 'request_id': request_id, 'command': operation,
                 'view_id': view, 'at_epoch': host.now()}
        journal.append({**facts, 'outcome': 'unknown_before_request'})
        # An exception deliberately leaves that request UNKNOWN in the journal.
        reply = host.request(operation, view)
        if not isinstance(reply, dict) or reply.get('status') != 'ok':
            journal.append({**facts, 'outcome': 'rejected_reply', 'received_at_epoch': host.now()})
            raise Refused('request_not_accepted')
        journal.append({**facts, 'outcome': 'accepted_reply', 'received_at_epoch': host.now()})

    try:
        for view in targets:
            inspect()
            send(command, view)
            expected[str(view)] = target_mode
            allowed[str(view)].add(target_mode)
            changed.append(view)
            inspect()
        # Persist through the recorder's own existing save scheduler. Calling
        # switchOn on already-active11 writes the SAME active=true value. The
        # pinned7190 implementation clears _restart, so connected/notconnecting
        # and runtime recording checks are mandatory immediately before it.
        inspect()
        send('switchOn', 11)
        until = min(started + MAX_SECONDS, host.monotonic() + PERSIST_SECONDS)
        while True:
            current = inspect()
            if modes(current['objects']) == expected:
                result = {'phase': phase, 'outcome': 'policy_setting_verified',
                          'changed_view_ids': changed, 'plan_sha256': plan_hash,
                          'objects_sha256': current['objects_raw_sha256'],
                          'static_objects_sha256': static_digest(current['objects']),
                          'config_sha256': current['config_sha256'],
                          'verified_changed_settings': mode_changes(snapshot['objects'], current['objects']),
                          'all_other_object_fields_unchanged': True, 'recorder_config_unchanged': True,
                          'elapsed_seconds': host.monotonic() - started,
                          'post_change_growth_or_decode_proven': False}
                journal.write_once(phase+'.result.json', result)
                return result
            require(host.monotonic() + 0.5 < until, 'persistence_not_verified')
            host.pause(0.5)
    except Exception as error:
        code = str(error) if isinstance(error, Refused) else 'unexpected_local_failure'
        result = {'phase': phase, 'outcome': 'incomplete_or_unknown', 'reason': code,
                  'changed_view_ids_with_accepted_reply': changed,
                  'plan_sha256': plan_hash, 'elapsed_seconds': host.monotonic() - started,
                  'automatic_retry': False, 'recording_restoration_attempted': False}
        journal.write_once(phase+'.result.json', result)
        return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=['prepare', 'apply', 'rollback'])
    parser.add_argument('--audit-dir', required=True)
    parser.add_argument('--authorization-sha256')
    parser.add_argument('--approve-plan-sha256')
    args = parser.parse_args(argv)
    previous_alarm = signal.getsignal(signal.SIGALRM)
    def expired(_signal, _frame):
        raise Refused('transaction_deadline_expired')
    try:
        signal.signal(signal.SIGALRM, expired)
        signal.setitimer(signal.ITIMER_REAL, MAX_SECONDS)
        host = ActualHost()
        lock = os.open('/run/lock/bmes-argus-continuous-policy.lock',
                       os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        with os.fdopen(lock, 'w') as held:
            require(os.fstat(held.fileno()).st_uid == 0
                    and stat.S_IMODE(os.fstat(held.fileno()).st_mode) == 0o600, 'unsafe_transaction_lock')
            fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
            journal = Journal(args.audit_dir, create=args.operation == 'prepare')
            if args.operation == 'prepare':
                plan = make_plan(host.snapshot(), args.authorization_sha256 or '', host.now())
                journal.write_once('plan.json', plan)
                result = {'outcome': 'prepared_only', 'plan_sha256': digest(plan), 'plan': plan}
            else:
                result = execute(host, journal, journal.read('plan.json'),
                                 args.approve_plan_sha256, rollback=args.operation == 'rollback')
        print(json.dumps(result, sort_keys=True, allow_nan=False))
        return 0 if result['outcome'] in ('prepared_only', 'policy_setting_verified') else 2
    except Exception as error:
        code = str(error) if isinstance(error, Refused) else 'local_preflight_failed'
        print(json.dumps({'outcome': 'refused', 'reason': code}))
        return 2
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous_alarm)


if __name__ == '__main__':
    raise SystemExit(main())
