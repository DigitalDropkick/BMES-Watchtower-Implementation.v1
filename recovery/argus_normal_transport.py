"""Prepared Argus-only fixed SSH/HMAC reporting, disabled before all I/O.

No collection loop, boot capture, credential provisioning, retries or actions.
The caller supplies the separately verified normal wrapper and durable sequence.
"""
import argparse
import hashlib
import hmac
import json
import os
from pathlib import Path
import pwd
import re
import selectors
import signal
import time
from types import SimpleNamespace
import socket
import stat
import subprocess
import sys
import urllib.request

from .isolated_observation import canonical, decode, _pairs, _schema
from .staged import argus_normal_guard as normal

ROOTS = {'send': Path('/home/bmesecurity/argus-normal-observation'),
         'relay': Path('/opt/ddk-watchtower/argus-normal-observation')}
ACCOUNTS = {'send': (1000, 'bmesecurity'), 'relay': (999, 'ddk-watchtower')}
COMMAND = 'bmes-argus-recording-report-v1'
MAX_ENVELOPE = 131072
DEFAULT_POLICY = {'mode': 'disabled', 'policy_status': 'PROPOSED', 'approval': False,
                  'expected_hostname': None, 'role': None}


def active(policy, role):
    if (not isinstance(policy, dict) or policy.get('mode') != 'observe'
            or policy.get('policy_status') != 'APPROVED' or policy.get('approval') is not True):
        return False
    if role not in ROOTS or policy.get('role') != role:
        raise ValueError('transport_role_mismatch')
    marker = ROOTS[role] / 'OBSERVATION_DISABLED'
    control = (Path('/var/lib/bmes-argus-observation/control/OBSERVATION_DISABLED')
               if role == 'send' else ROOTS[role] / 'control/OBSERVATION_DISABLED')
    return not marker.exists() and not marker.is_symlink() and not control.exists() and not control.is_symlink()


def runtime(policy, role):
    if ((os.geteuid(), pwd.getpwuid(os.geteuid()).pw_name) != ACCOUNTS[role]
            or not isinstance(policy.get('expected_hostname'), str)
            or socket.gethostname() != policy['expected_hostname']):
        raise ValueError('transport_runtime_mismatch')



def structural_evidence(evidence, kind):
    """Data-export schema only: no invented authentication or health verdict.

    Every exported string is an explicit enum, timestamp, UUID or opaque hash.
    Unknown/negative measurements remain permissible; URLs/credentials/extra
    nested fields are rejected BEFORE reading a key or launching SSH.
    """
    core, capture = normal.core, normal.capture
    require = lambda condition: None if condition else (_ for _ in ()).throw(ValueError('unsupported_nested_evidence'))
    require(isinstance(evidence, dict))
    for key in ('collector_sha256','host_sha256','storage_sha256','inventory_sha256'):
        require(core._hash(evidence.get(key)))
    require(evidence.get('system') == normal.SYSTEM and evidence.get('operational_state') == 'DEPLOYED'
            and core._uuid(evidence.get('observation_deployment_id')) and core._uuid(evidence.get('boot_id'))
            and core._state_timestamp(evidence.get('operational_state_changed_at'))
            and type(evidence.get('sequence')) is int and evidence['sequence'] > 0)
    for key in ('observed_at','measurement_started_at','boot_started_at'):
        require(core._number(evidence.get(key)))
    storage = evidence.get('storage')
    require(isinstance(storage, dict) and set(storage) == {'mount_verified','free_percent','available_bytes','total_bytes'}
            and type(storage['mount_verified']) is bool)
    for key in ('free_percent','available_bytes','total_bytes'):
        require(storage[key] is None or core._number(storage[key]))
    if kind == 'recording':
        _schema(evidence)
        require(type(evidence['schema_version']) is int and evidence['schema_version'] == 1
                and evidence['evidence_kind'] == 'real-recording-measurement'
                and all(type(evidence[key]) is bool for key in ('boot_identity_verified','device_mapping_verified','inventory_complete')))
        for device in evidence['devices']:
            require(core._hash(device['device_id']))
            for view in device['views']:
                require(core._hash(view['view_id']) and view['recording_policy'] in {'continuous','other','unknown'})
                for key, allowed in [('warning_counts',core.WARNING_CATEGORIES),
                                     ('diagnostic_categories',{'sei_truncated','repeated_diagnostic_lines'})]:
                    values=view.get(key,{})
                    require(isinstance(values,dict) and set(values) <= allowed
                            and all(type(n) is int and 0 <= n <= 1000000 for n in values.values()))
        return
    require(set(evidence) == capture.REPORT_FIELDS and type(evidence['schema_version']) is int and evidence['schema_version'] == 1
            and evidence['contract'] == capture.CONTRACT and core._hash(evidence['recorder_instance_sha256'])
            and type(evidence['configuration_unchanged']) is bool and type(evidence['boot_identity_verified']) is bool)
    configured, witnesses = evidence['configured_views'], evidence['witnesses']
    require(isinstance(configured,list) and len(configured) <= 64 and isinstance(witnesses,list) and len(witnesses) <= 64)
    for view in configured:
        require(isinstance(view,dict) and set(view) == capture.VIEW_FIELDS
                and type(view['slot']) is int and 1 <= view['slot'] <= 256 and type(view['enabled']) is bool
                and core._hash(view['view_id']) and view['recording_policy'] in {'continuous','other','unknown'})
        for key in ('device_id','source_address_id','stream_id'):
            require(view[key] is None or core._hash(view[key]))
    for witness in witnesses:
        require(isinstance(witness,dict) and set(witness) == capture.WITNESS_FIELDS
                and type(witness['slot']) is int and 1 <= witness['slot'] <= 256
                and witness['socket_byte_scope'] == 'physical_source_address')
        for key in ('device_id','view_id','source_address_id','stream_id','recorder_instance_sha256'):
            require(core._hash(witness[key]))
        for key in ('socket_owner_verified','on_link_identity_verified','connected_at_start','connected_at_end',
                    'connecting_at_start','connecting_at_end'):
            require(type(witness[key]) is bool)
        for key in ('received_bytes_start','received_bytes_end'):
            require(type(witness[key]) is int and 0 <= witness[key] <= 2**64-1)
        require(core._number(witness['started_at']) and core._number(witness['observed_at']))


def checked_payload(payload):
    if isinstance(payload, dict) and payload.get('contract') == normal.CLOSE_CONTRACT:
        if (set(payload) != normal.CLOSE_FIELDS or payload['system_id'] != normal.SYSTEM
                or not normal.core._uuid(payload['request_id'])
                or not normal.core._uuid(payload['observation_deployment_id'])):
            raise ValueError('unsupported_close_request')
        return canonical(payload)
    if isinstance(payload, dict) and payload.get('contract') == normal.PREFLIGHT_CONTRACT:
        if (set(payload) != normal.PREFLIGHT_FIELDS or payload['system_id'] != normal.SYSTEM
                or not normal.core._uuid(payload['request_id'])):
            raise ValueError('unsupported_preflight_request')
        return canonical(payload)
    if (not isinstance(payload, dict) or set(payload) != normal.WRAPPER_FIELDS
            or payload['system_id'] != normal.SYSTEM or payload['contract'] != normal.CONTRACT
            or payload['kind'] not in {'recording', 'boot_roster'}):
        raise ValueError('unsupported_argus_report')
    if not normal.core._hash(payload['recorder_instance_sha256']):
        raise ValueError('unsupported_argus_report')
    structural_evidence(payload['evidence'], payload['kind'])
    if payload['observed_at'] != normal.stamp(payload['evidence']['observed_at']):
        raise ValueError('unsupported_argus_timestamp')
    raw = canonical(payload)
    if len(raw) > 65536:
        raise ValueError('oversize_argus_report')
    return raw



def check_state_ack(value):
    fields = {'schema_version','state_sha256','policy_sha256','boot_id','boot_started_at','first_checkin_at',
              'qualification_due_at','last_sequence','last_observed_at','last_received_at',
              'boot_inventory_sha256','baseline_sha256','roster_boot_id'}
    core = normal.core
    if (not isinstance(value,dict) or set(value) != fields or type(value['schema_version']) is not int
            or value['schema_version'] != 1 or not core._uuid(value['boot_id'])
            or not core._hash(value['state_sha256']) or not core._hash(value['policy_sha256'])
            or type(value['last_sequence']) is not int or value['last_sequence'] < 1
            or any(not core._number(value[k]) for k in ('boot_started_at','first_checkin_at','qualification_due_at',
                                                        'last_observed_at','last_received_at'))
            or value['qualification_due_at'] != value['first_checkin_at'] + 300
            or any(value[k] is not None and not core._hash(value[k]) for k in ('boot_inventory_sha256','baseline_sha256'))
            or value['roster_boot_id'] is not None and not core._uuid(value['roster_boot_id'])):
        raise ValueError('invalid_receiver_state_ack')
    return value


def checked_receipt(payload, result, status):
    """Permit only compact nonsecret correlation/state metadata in replies."""
    if (not isinstance(result, dict) or not normal.core._number(result.get('received_at_unix'))
            or normal.stamp(result['received_at_unix']) != result.get('received_at')):
        raise ValueError('invalid_receiver_time')
    if payload['contract'] == normal.CLOSE_CONTRACT:
        if (status != 200 or result.get('ok') is not True or result.get('closed') is not True
                or result.get('contract') != normal.CLOSE_CONTRACT or result.get('request_id') != payload['request_id']
                or result.get('observation_deployment_id') != payload['observation_deployment_id']
                or result.get('request_sha256') != hashlib.sha256(canonical(payload)).hexdigest()
                or not normal.core._number(result.get('closed_epoch'))
                or not 0 < result['closed_epoch'] <= result['received_at_unix']
                or normal.stamp(result['closed_epoch']) != result.get('closed_at')):
            raise ValueError('invalid_close_receipt')
        return {**{k: result[k] for k in ('ok','closed','contract','request_id','request_sha256',
                                         'observation_deployment_id','closed_at','closed_epoch','received_at','received_at_unix')},
                'http_status': 200}
    if payload['contract'] == normal.PREFLIGHT_CONTRACT:
        if (status != 200 or result.get('ok') is not True or result.get('contract') != normal.PREFLIGHT_CONTRACT
                or result.get('request_id') != payload['request_id']
                or result.get('request_sha256') != hashlib.sha256(canonical(payload)).hexdigest()
                or type(result.get('ready')) is not bool
                or result.get('reason') not in {'actual_normal_receiver_ready','normal_observation_disabled','actual_receiver_preflight_failed'}):
            raise ValueError('invalid_preflight_receipt')
        answer = {k: result[k] for k in ('ok','contract','request_id','request_sha256','ready','reason','received_at','received_at_unix')}
        if result['ready']:
            binding = result.get('bindings')
            if (not isinstance(binding,dict) or set(binding) != set(normal.capture.BINDINGS)
                    or binding['system'] != normal.SYSTEM or binding['operational_state'] != 'DEPLOYED'
                    or not normal.core._uuid(binding['observation_deployment_id'])
                    or not normal.core._state_timestamp(binding['operational_state_changed_at'])
                    or any(not normal.core._hash(binding[k]) for k in ('host_sha256','collector_sha256','storage_sha256','inventory_sha256'))
                    or not normal.core._hash(result.get('policy_sha256'))
                    or not normal.core._hash(result.get('receiver_source_sha256'))):
                raise ValueError('invalid_preflight_binding')
            ack = result.get('state_ack')
            if ack is not None: check_state_ack(ack)
            evaluated = result.get('evaluation')
            if (not isinstance(evaluated,dict) or set(evaluated) != {'evaluated_at','field_state','status','reason','baseline_established','view_states'}
                    or not normal.core._number(evaluated['evaluated_at'])
                    or evaluated['evaluated_at'] != result['received_at_unix']
                    or evaluated['field_state'] not in {'unknown','no_report','report_stale','field_degraded','healthy','expected_inactive'}
                    or evaluated['status'] not in {'unknown','qualified_sampled'}
                    or type(evaluated['baseline_established']) is not bool
                    or not isinstance(evaluated['reason'],str) or not re.fullmatch('[a-z_]{1,80}',evaluated['reason'])
                    or not isinstance(evaluated['view_states'],dict) or len(evaluated['view_states']) > 6
                    or any(not normal.core._hash(k) or v not in {'unknown','sampled_recording'} for k,v in evaluated['view_states'].items())):
                raise ValueError('invalid_preflight_evaluation')
            answer.update(bindings=binding,policy_sha256=result['policy_sha256'],
                          receiver_source_sha256=result['receiver_source_sha256'],state_ack=ack,evaluation=evaluated)
        return {**answer, 'http_status': 200}
    if (status != 202 or not (result.get('ok') is True or result.get('accepted') is True)
            or result.get('report_sha256') != hashlib.sha256(canonical(payload)).hexdigest()
            or result['received_at_unix'] < payload['evidence']['observed_at']):
        raise ValueError('uncorrelated_report_receipt')
    ack = check_state_ack(result.get('state_ack'))
    if (ack['boot_id'] != payload['evidence']['boot_id']
            or ack['last_sequence'] != payload['evidence']['sequence']
            or ack['last_observed_at'] != payload['evidence']['observed_at']
            or ack['last_received_at'] != result['received_at_unix']):
        raise ValueError('uncorrelated_state_ack')
    return {'accepted': True, 'http_status': 202, 'report_sha256': result['report_sha256'],
            'received_at': result['received_at'], 'received_at_unix': result['received_at_unix'], 'state_ack': ack}


def key_bytes():
    path = ROOTS['send'] / 'report-hmac.key'
    info = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or path.is_symlink() or info.st_nlink != 1
            or info.st_uid not in {0, os.geteuid()} or info.st_mode & 0o077):
        raise ValueError('unprotected_reporting_key')
    value = path.read_text().strip().encode()
    if len(value) < 32 or len(value) > 4096:
        raise ValueError('invalid_reporting_key')
    return value



def bounded_report_run(argv, *, input, timeout, capture_output=True, check=False, output_limit=4096):
    """One child, bounded nonblocking request/stdout, discarded stderr, deadline.

    Unlike capture_output's post-hoc size check, excess output terminates this
    exact process group immediately. The sender always supplies the fixed argv.
    """
    if (not isinstance(input, bytes) or len(input) > MAX_ENVELOPE or not 0 < timeout <= 90
            or type(output_limit) is not int or not 1 <= output_limit <= 262144):
        raise ValueError('report_transport_bound_invalid')
    process = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                               stderr=subprocess.DEVNULL, start_new_session=True)
    deadline = time.monotonic() + timeout
    selector = selectors.DefaultSelector()
    output, written = bytearray(), 0
    try:
        os.set_blocking(process.stdin.fileno(), False)
        selector.register(process.stdin, selectors.EVENT_WRITE)
        selector.register(process.stdout, selectors.EVENT_READ)
        while selector.get_map():
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise subprocess.TimeoutExpired('report_transport', timeout)
            for key, _ in selector.select(min(remaining, .2)):
                if key.fileobj is process.stdin:
                    written += os.write(process.stdin.fileno(), input[written:])
                    if written == len(input):
                        selector.unregister(process.stdin); process.stdin.close()
                else:
                    chunk = os.read(process.stdout.fileno(), 4096)
                    if not chunk:
                        selector.unregister(process.stdout)
                    elif len(output) + len(chunk) > output_limit:
                        raise ValueError('report_transport_output_limit')
                    else:
                        output.extend(chunk)
        code = process.wait(timeout=max(.01, deadline - time.monotonic()))
        return SimpleNamespace(returncode=code, stdout=bytes(output))
    finally:
        selector.close()
        # A leader may have exited while a descendant still owns the pipe.
        # Terminate only this newly created group even in that case.
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        try:
            process.wait(timeout=.5)
        except subprocess.TimeoutExpired:
            pass
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        process.wait(timeout=1)
        process.stdout.close()
        if not process.stdin.closed:
            process.stdin.close()


def send(payload, policy, *, runner=bounded_report_run):
    if not active(policy, 'send'):
        return {'disabled': True}
    runtime(policy, 'send')
    raw = checked_payload(payload)
    known_hosts = ROOTS['send'] / 'ssh/known_hosts'
    info = known_hosts.lstat()
    if (not stat.S_ISREG(info.st_mode) or known_hosts.is_symlink()
            or info.st_uid not in {0, os.geteuid()} or info.st_mode & 0o022):
        raise ValueError('unprotected_pinned_known_hosts')
    signature = hmac.new(key_bytes(), raw, hashlib.sha256).hexdigest()
    envelope = canonical({'payload': payload, 'signature': signature})
    if not active(policy, 'send'):
        return {'disabled': True}
    argv = ['/usr/bin/ssh', '-F', '/dev/null', '-p', '22', '-T',
            '-o', 'UserKnownHostsFile=' + str(known_hosts), '-o', 'GlobalKnownHostsFile=/dev/null',
            '-o', 'ClearAllForwardings=yes', '-o', 'PermitLocalCommand=no',
            '-o', 'ControlMaster=no', '-o', 'ControlPath=none', '-o', 'ProxyCommand=none',
            '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=5', '-o', 'StrictHostKeyChecking=yes',
            '-o', 'IdentitiesOnly=yes', '-o', 'IdentityAgent=none',
            '-i', str(ROOTS['send'] / 'ssh/report_ed25519'), 'astro@100.96.25.43', COMMAND]
    try:
        result = runner(argv, input=envelope, capture_output=True, timeout=10, check=False)
        if result.returncode or len(result.stdout) > 4096:
            return {'accepted': False, 'outcome': 'delivery_unconfirmed'}
        receipt = decode(result.stdout)
        return checked_receipt(payload, receipt, receipt.get('http_status'))
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        return {'accepted': False, 'outcome': 'delivery_unconfirmed'}


def relay(envelope, policy, *, opener=None):
    if not active(policy, 'relay'):
        return {'disabled': True}
    runtime(policy, 'relay')
    if not isinstance(envelope, dict) or set(envelope) != {'payload', 'signature'}:
        raise ValueError('invalid_reporting_envelope')
    raw = checked_payload(envelope['payload'])
    signature = envelope['signature']
    if not normal.core._hash(signature):
        raise ValueError('invalid_reporting_signature')
    request = urllib.request.Request('http://127.0.0.1:8792/field/report', data=raw, method='POST',
                                     headers={'Content-Type': 'application/json', 'X-DDK-System': normal.SYSTEM,
                                              'X-DDK-Signature': signature})
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args):
            return None
    if not active(policy, 'relay'):
        return {'disabled': True}
    if opener is None:
        opener = urllib.request.build_opener(NoRedirect, urllib.request.ProxyHandler({}))
    with opener.open(request, timeout=5) as response:
        response_body = response.read(4097)
        if len(response_body) > 4096:
            raise ValueError('oversize_receiver_receipt')
        result = decode(response_body)
        return checked_receipt(envelope['payload'], result, response.status)


def read_active_input(stream, *, timeout=5):
    """Read bounded bytes without requiring a client to ever send EOF."""
    descriptor = stream.fileno()
    if stat.S_ISREG(os.fstat(descriptor).st_mode):
        data = os.read(descriptor, MAX_ENVELOPE + 1)
        if len(data) > MAX_ENVELOPE:
            raise ValueError('oversize_transport_input')
        return data
    selector = selectors.DefaultSelector()
    selector.register(descriptor, selectors.EVENT_READ)
    deadline, data = time.monotonic() + timeout, bytearray()
    try:
        while True:
            left = deadline - time.monotonic()
            if left <= 0 or not selector.select(left):
                raise TimeoutError('report_input_timeout')
            chunk = os.read(descriptor, min(4096, MAX_ENVELOPE + 1 - len(data)))
            if not chunk:
                return bytes(data)
            data.extend(chunk)
            if len(data) > MAX_ENVELOPE:
                raise ValueError('oversize_transport_input')
    finally:
        selector.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('role', choices=('send', 'relay'))
    parser.add_argument('--policy', type=Path, required=True)
    args = parser.parse_args()
    info = args.policy.lstat()
    if (not stat.S_ISREG(info.st_mode) or args.policy.is_symlink()
            or info.st_uid not in {0, os.geteuid()} or info.st_mode & 0o022):
        raise ValueError('unprotected_transport_policy')
    policy = json.loads(args.policy.read_bytes())
    if not active(policy, args.role):
        print('{"disabled":true}')
        return
    runtime(policy, args.role)
    # Independent whole-entrypoint bound includes stalled stdin and output.
    if signal.getitimer(signal.ITIMER_REAL)[0]:
        raise ValueError('transport_deadline_already_armed')
    def expired(*_):
        raise TimeoutError('transport_entrypoint_deadline')
    previous = signal.signal(signal.SIGALRM, expired)
    signal.setitimer(signal.ITIMER_REAL, 20)
    try:
        raw = read_active_input(sys.stdin.buffer)
        value = json.loads(raw, object_pairs_hook=_pairs,
                           parse_constant=lambda _: (_ for _ in ()).throw(ValueError('nonfinite_json')))
        answer = send(value, policy) if args.role == 'send' else relay(value, policy)
        print(json.dumps(answer, sort_keys=True))
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)
    return



if __name__ == '__main__':
    try:
        main()
    except Exception:
        print('{"accepted":false,"outcome":"reporting_unavailable"}')
        raise SystemExit(1)
