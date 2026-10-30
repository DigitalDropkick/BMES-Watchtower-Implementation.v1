"""One explicit passive Argus rehearsal, in sealed memory, without installation.

Run only after any finite recording trial closes. No report admission, startup
hook, model, repair, credential, notification or remote disk write is performed.
"""
import argparse
import ast
import base64
import hashlib
import json
import math
import os
from pathlib import Path
import stat
import subprocess
import time
import uuid


SOURCE_HASHES = {
    'boot_inventory': 'cc95b10cd69ceeaf08e2c53020ca10471f470d7aed4c4333bdadfa852816f69c',
    'boot_source_witness': 'bd4654917764147d87be1901a9efde808001c3b2cfc66828aef705dae81f8d25',
}
SSH_ARGV = ['/usr/bin/ssh', '-T', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes',
    '-o', 'ConnectTimeout=5', '-o', 'ServerAliveInterval=5', '-o', 'ServerAliveCountMax=1',
    '-o', 'HostName=100.69.40.117', '-o', 'User=bmesecurity', 'argus',
    'sudo', '-n', '/usr/bin/timeout', '--kill-after=2s', '90s', '/usr/bin/python3', '-B', '-']

BOOTSTRAP = '''import base64,fcntl,hashlib,json,os,sys,types
pkg=types.ModuleType('recovery');pkg.__path__=[];sys.modules['recovery']=pkg
memory_sources=[]
for name,want in SOURCE_HASHES.items():
 raw=base64.b64decode(SOURCES[name],validate=True)
 if hashlib.sha256(raw).hexdigest()!=want: raise ValueError('reviewed_source_mismatch')
 fd=os.memfd_create('bmes-passive-'+name,os.MFD_CLOEXEC|os.MFD_ALLOW_SEALING)
 if os.write(fd,raw)!=len(raw): raise ValueError('memory_source_incomplete')
 fcntl.fcntl(fd,fcntl.F_ADD_SEALS,fcntl.F_SEAL_WRITE|fcntl.F_SEAL_SHRINK|fcntl.F_SEAL_GROW|fcntl.F_SEAL_SEAL)
 memory_sources.append(fd)
 module=types.ModuleType('recovery.'+name);module.__package__='recovery';module.__file__='/proc/self/fd/'+str(fd)
 sys.modules[module.__name__]=module
 exec(compile(raw,module.__file__,'exec'),module.__dict__)
'''

REMOTE_MAIN = '''import math,resource,signal,time
from recovery import boot_source_witness as witness
started=time.monotonic();issued=time.time()
resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
resource.setrlimit(resource.RLIMIT_CPU,(20,20))
os.nice(10)
signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError()))
signal.alarm(88)
try:
 policy={**witness.DEFAULT_POLICY,'mode':'observe','policy_status':'APPROVED','approval':True,
   'issued_at':issued,'expires_at':issued+90,'window_seconds':10,
   'machine_sha256':hashlib.sha256(witness.bounded_read('/etc/machine-id',128)).hexdigest(),
   'helper_sha256':SOURCE_HASHES['boot_source_witness']}
 reader=witness.ActualReader(policy)
 reader.end=min(reader.end,started+75)
 preflight=reader.snapshot()
 policy['configuration_sha256']=preflight['configuration']['sha256']
 class BoundReader:
  def snapshot(self):
   value=reader.snapshot()
   witness.require(value['instance']==preflight['instance'],'preflight_recorder_identity_drift')
   return value
 result=witness.collect_presence(policy,reader=BoundReader())
 usage=resource.getrusage(resource.RUSAGE_SELF);children=resource.getrusage(resource.RUSAGE_CHILDREN)
 public={'schema_version':1,'scope':'one_passive_source_rehearsal','outcome':'OBSERVED',
   'source_sha256':SOURCE_HASHES,'issued_at':issued,'expires_at':issued+90,
   'machine_sha256':policy['machine_sha256'],'preflight_configuration_sha256':policy['configuration_sha256'],
   'preflight_instance_sha256':witness.digest(preflight['instance']),'result':result,
   'resources':{'elapsed_seconds':time.monotonic()-started,'cpu_user_seconds':usage.ru_utime+children.ru_utime,
     'cpu_system_seconds':usage.ru_stime+children.ru_stime,'self_peak_rss_kib':usage.ru_maxrss,
     'child_peak_rss_kib':children.ru_maxrss,'address_space_limit_bytes':268435456,'cpu_limit_seconds':20},
   'installed':False,'recording_proof':False,'boot_qualification':False,'report_sent':False}
except BaseException as error:
 public={'schema_version':1,'scope':'one_passive_source_rehearsal','outcome':'UNKNOWN',
   'source_sha256':SOURCE_HASHES,'error_class':type(error).__name__,
   'error_reason':str(error) if str(error) in SAFE_FAILURE_REASONS else None,
   'installed':False,'recording_proof':False,'boot_qualification':False,'report_sent':False}
print(json.dumps(public,sort_keys=True,allow_nan=False),flush=True)
'''


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def source_bytes(root=None):
    root = Path(root) if root else Path(__file__).parents[1]
    result = {}
    for name, expected in SOURCE_HASHES.items():
        path = root / (name + '.py')
        require(path.is_file() and not path.is_symlink(), 'reviewed_source_missing')
        raw = path.read_bytes()
        require(len(raw) <= 131072 and hashlib.sha256(raw).hexdigest() == expected, 'reviewed_source_mismatch')
        result[name] = raw
    return result


def memory_program(sources):
    require(set(sources) == set(SOURCE_HASHES) and all(hashlib.sha256(raw).hexdigest() == SOURCE_HASHES[name]
            for name, raw in sources.items()), 'reviewed_source_mismatch')
    return ('SOURCE_HASHES=' + repr(SOURCE_HASHES) + '\nSAFE_FAILURE_REASONS=' + repr(sorted(safe_failure_reasons(sources))) + '\nSOURCES='
            + repr({name: base64.b64encode(raw).decode() for name, raw in sources.items()}) + '\n' + BOOTSTRAP)


def safe_failure_reasons(sources):
    """Only literal errors from the exact reviewed source can enter an export."""
    reasons = {'preflight_recorder_identity_drift'}
    for raw in sources.values():
        for node in ast.walk(ast.parse(raw)):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                and node.func.id in {'require', '_require', 'ValueError'} and node.args
                and isinstance(node.args[-1], ast.Constant) and isinstance(node.args[-1].value, str)):
                reasons.add(node.args[-1].value)
    return reasons


def write_new(path, value):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        stream.write(canonical(value) + b'\n'); stream.flush(); os.fsync(stream.fileno())
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def validate_result(value):
    """Return only the reviewed remote contract; never publish arbitrary output."""
    require(isinstance(value, dict) and value.get('schema_version') == 1
            and value.get('scope') == 'one_passive_source_rehearsal'
            and value.get('source_sha256') == SOURCE_HASHES
            and value.get('outcome') in {'OBSERVED', 'UNKNOWN'}, 'unexpected_rehearsal_result')
    require(all(value.get(k) is False for k in ('installed', 'recording_proof', 'boot_qualification', 'report_sent')),
            'unscoped_rehearsal_claim')
    common = {'schema_version', 'scope', 'outcome', 'source_sha256', 'installed', 'recording_proof',
              'boot_qualification', 'report_sent'}
    if value['outcome'] == 'UNKNOWN':
        require(set(value) == common | {'error_class', 'error_reason'} and value['error_class'] in {
            'ValueError', 'TypeError', 'KeyError', 'TimeoutError', 'PermissionError', 'FileNotFoundError',
            'ProcessLookupError', 'MemoryError', 'OSError', 'JSONDecodeError', 'HTTPError', 'URLError', 'TimeoutExpired',
            'AttributeError', 'IndexError', 'StopIteration', 'RuntimeError', 'UnicodeDecodeError', 'ImportError',
            'ModuleNotFoundError', 'RecursionError', 'OverflowError'}
            and (value['error_reason'] is None or value['error_reason'] in safe_failure_reasons(source_bytes())),
                'unexpected_rehearsal_failure')
    else:
        require(set(value) == common | {'issued_at', 'expires_at', 'machine_sha256',
            'preflight_configuration_sha256', 'preflight_instance_sha256', 'result', 'resources'},
                'unexpected_rehearsal_fields')
        # No arbitrary string/error body is exported, even after authenticated SSH.
        import re
        for key in ('machine_sha256', 'preflight_configuration_sha256', 'preflight_instance_sha256'):
            require(isinstance(value[key], str) and re.fullmatch('[0-9a-f]{64}', value[key]), 'invalid_rehearsal_binding')
        result = value['result']
        require(isinstance(result, dict) and set(result) == {
            'configuration_sha256', 'boot_id', 'boot_started_at', 'recorder_started_at', 'recorder_instance_sha256',
            'measurement_started_at', 'observed_at', 'configured_views', 'witnesses', 'unknowns', 'claim', 'elapsed_seconds'},
                'invalid_presence_result')
        require(result['configuration_sha256'] == value['preflight_configuration_sha256']
                and result['recorder_instance_sha256'] == value['preflight_instance_sha256'], 'rehearsal_binding_drift')
        require(result['claim'] == 'Source-device byte growth plus per-view connected flags only. Not independent per-stream bytes, recording, boot qualification, physical scene or cryptographic camera identity proof.', 'unexpected_presence_claim')
        numeric = lambda n: type(n) in (int, float) and math.isfinite(n) and n >= 0
        require(all(numeric(value[k]) for k in ('issued_at', 'expires_at'))
                and value['expires_at'] - value['issued_at'] == 90
                and all(numeric(result[k]) for k in ('boot_started_at', 'recorder_started_at',
                    'measurement_started_at', 'observed_at', 'elapsed_seconds'))
                and str(uuid.UUID(result['boot_id'])) == result['boot_id'], 'invalid_rehearsal_time')
        require(isinstance(value['resources'], dict) and set(value['resources']) == {
            'elapsed_seconds', 'cpu_user_seconds', 'cpu_system_seconds', 'self_peak_rss_kib',
            'child_peak_rss_kib', 'address_space_limit_bytes', 'cpu_limit_seconds'}
            and all(numeric(n) for n in value['resources'].values()), 'invalid_resource_result')
        from ..boot_inventory_capture import VIEW_FIELDS, WITNESS_FIELDS
        require(isinstance(result['configured_views'], list) and len(result['configured_views']) <= 64
                and all(isinstance(row, dict) and set(row) == VIEW_FIELDS for row in result['configured_views'])
                and isinstance(result['witnesses'], list) and len(result['witnesses']) <= 64
                and all(isinstance(row, dict) and set(row) == WITNESS_FIELDS for row in result['witnesses']),
                'unexpected_presence_fields')
        for row in result['configured_views'] + result['witnesses']:
            require(type(row['slot']) is int and 1 <= row['slot'] <= 256, 'invalid_presence_slot')
            for key in ('device_id', 'view_id', 'source_address_id', 'stream_id', 'recorder_instance_sha256'):
                if key in row:
                    require(row[key] is None or isinstance(row[key], str) and re.fullmatch('[0-9a-f]{64}', row[key]),
                            'unredacted_identity')
        for row in result['configured_views']:
            require(type(row['enabled']) is bool and row['recording_policy'] in {'continuous', 'other', 'unknown'},
                    'invalid_configured_view_result')
        for row in result['witnesses']:
            require(all(type(row[k]) is bool for k in ('socket_owner_verified', 'on_link_identity_verified',
                'connected_at_start', 'connected_at_end', 'connecting_at_start', 'connecting_at_end'))
                and all(type(row[k]) is int and 0 <= row[k] <= 2**64 - 1
                        for k in ('received_bytes_start', 'received_bytes_end'))
                and all(numeric(row[k]) for k in ('started_at', 'observed_at'))
                and row['socket_byte_scope'] == 'physical_source_address', 'invalid_witness_result')
        require(isinstance(result['unknowns'], list) and all(isinstance(row, dict)
            and set(row) == {'slot', 'reason'} and type(row['slot']) is int and 1 <= row['slot'] <= 256 and row['reason'] in {
                'source_address_unresolved', 'on_link_route_unverified', 'device_identity_unverified_or_changed',
                'source_counter_reset', 'runtime_presence_flags_unavailable', 'no_stable_owned_socket_byte_growth',
                'runtime_view_not_connected_at_both_bounds'} for row in result['unknowns']), 'unexpected_presence_reason')
    return value


def run(directory, *, runner=subprocess.run, clock=time.time):
    """A new directory is a durable single-use claim; never retry this identity."""
    program = memory_program(source_bytes()) + REMOTE_MAIN
    directory = Path(directory)
    require(directory.is_absolute() and not directory.exists() and not directory.is_symlink(), 'new_private_directory_required')
    parent = directory.parent
    require(parent.is_dir() and not parent.is_symlink() and parent.stat().st_uid == os.getuid()
            and stat.S_IMODE(parent.stat().st_mode) == 0o700
            and not any(p.is_symlink() for p in directory.parents), 'unprotected_private_parent')
    directory.mkdir(mode=0o700)
    claim = {'schema_version': 1, 'rehearsal_id': str(uuid.uuid4()), 'claimed_at': clock(),
             'scope': 'one_passive_source_rehearsal', 'outcome': 'unknown_before_ssh',
             'source_sha256': SOURCE_HASHES, 'program_sha256': hashlib.sha256(program.encode()).hexdigest()}
    write_new(directory / 'claim.json', claim)
    try:
        completed = runner(SSH_ARGV, input=program, text=True, capture_output=True, timeout=100)
        metadata = {'returncode': completed.returncode, 'received_at': clock(),
            'stdout_bytes': len(completed.stdout.encode()), 'stderr_bytes': len(completed.stderr.encode()),
            'stdout_sha256': hashlib.sha256(completed.stdout.encode()).hexdigest(),
            'stderr_sha256': hashlib.sha256(completed.stderr.encode()).hexdigest()}
        write_new(directory / 'transport.json', metadata)
        require(completed.returncode == 0 and 0 < len(completed.stdout) <= 262144, 'rehearsal_transport_unknown')
        result = validate_result(json.loads(completed.stdout))
    except BaseException as error:
        # Do not retain arbitrary command/stdout/stderr text or guess a rerun.
        result = {'scope': 'one_passive_source_rehearsal', 'outcome': 'UNKNOWN',
                  'failure_class': type(error).__name__, 'retry_performed': False,
                  'remote_process_bound_seconds': 90, 'claim_retained': True}
    write_new(directory / 'result.json', result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute-approved-passive-rehearsal', action='store_true')
    parser.add_argument('--directory', type=Path, required=True, help='New child of an existing private 0700 local directory')
    args = parser.parse_args()
    if not args.execute_approved_passive_rehearsal:
        parser.error('explicit approved passive rehearsal required; nothing ran')
    result = run(args.directory)
    print(json.dumps({'outcome': result['outcome'], 'result_file': str(args.directory / 'result.json'),
                      'installed': False, 'boot_qualification': False, 'report_sent': False}), flush=True)
    return 0 if result['outcome'] == 'OBSERVED' else 1


if __name__ == '__main__':
    raise SystemExit(main())
