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
import selectors
import signal
import time
from types import SimpleNamespace
import socket
import stat
import subprocess
import sys
import urllib.request

from .isolated_observation import canonical, decode, _pairs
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
    return not marker.exists() and not marker.is_symlink()


def runtime(policy, role):
    if ((os.geteuid(), pwd.getpwuid(os.geteuid()).pw_name) != ACCOUNTS[role]
            or not isinstance(policy.get('expected_hostname'), str)
            or socket.gethostname() != policy['expected_hostname']):
        raise ValueError('transport_runtime_mismatch')


def checked_payload(payload):
    if (not isinstance(payload, dict) or set(payload) != normal.WRAPPER_FIELDS
            or payload['system_id'] != normal.SYSTEM or payload['contract'] != normal.CONTRACT
            or payload['kind'] not in {'recording', 'boot_roster'}):
        raise ValueError('unsupported_argus_report')
    raw = canonical(payload)
    if len(raw) > 65536:
        raise ValueError('oversize_argus_report')
    return raw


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



def bounded_report_run(argv, *, input, timeout, capture_output=True, check=False):
    """One child, bounded nonblocking request/stdout, discarded stderr, deadline.

    Unlike capture_output's post-hoc size check, excess output terminates this
    exact process group immediately. The sender always supplies the fixed argv.
    """
    if not isinstance(input, bytes) or len(input) > MAX_ENVELOPE or not 0 < timeout <= 10:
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
                    elif len(output) + len(chunk) > 4096:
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
        if (receipt.get('accepted') is not True or receipt.get('http_status') != 202
                or receipt.get('report_sha256') != hashlib.sha256(raw).hexdigest()
                or not normal.core._number(receipt.get('received_at_unix'))
                or normal.stamp(receipt['received_at_unix']) != receipt.get('received_at')):
            return {'accepted': False, 'outcome': 'delivery_unconfirmed'}
        return {key: receipt[key] for key in ('accepted', 'http_status', 'report_sha256', 'received_at', 'received_at_unix')}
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
        if (response.status != 202 or result.get('ok') is not True
                or result.get('report_sha256') != hashlib.sha256(raw).hexdigest()
                or not normal.core._number(result.get('received_at_unix'))
                or normal.stamp(result['received_at_unix']) != result.get('received_at')):
            return {'accepted': False, 'outcome': 'receiver_rejected'}
        return {'accepted': True, 'http_status': 202, 'report_sha256': result['report_sha256'],
                'received_at': result['received_at'], 'received_at_unix': result['received_at_unix']}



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
