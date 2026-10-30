"""One synthetic, actual-unit rehearsal; no recording/reporting entrypoints."""
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import time
import uuid


def demand(ok, reason):
    if not ok:
        raise ValueError(reason)


class CapturedFailure(ValueError):
    def __init__(self, reason, captured):
        super().__init__(reason)
        self.captured = captured


def expect(reason, fn):
    try:
        fn()
    except ValueError as exc:
        demand(str(exc) == reason, "unexpected_fixture_rejection")
        return {"expected_rejection": reason, "observed": True}
    raise ValueError("expected_rejection_not_observed")


def synthetic_config(rt, candidate, plan, now):
    root = Path('/opt/bmes-argus-observation/candidates') / candidate
    names = (*rt.recording.SOURCE_MODULES, *rt.recording.OPTIONAL_SHARED_MODULES)
    manifest = {name: hashlib.sha256((root / 'recovery' / (name + '.py')).read_bytes()).hexdigest()
                for name in names}
    opaque = lambda name: hashlib.sha256(('SYNTHETIC-FIXTURE:' + name).encode()).hexdigest()
    issued, expires = now - 1, now + 899
    p = {**rt.capture.DEFAULT_POLICY, 'mode':'observe', 'policy_status':'APPROVED', 'approval':True,
         'candidate_commit':candidate, 'collector_sha256':rt.core.digest(manifest),
         'host_sha256':opaque('host'), 'storage_sha256':opaque('storage'),
         'inventory_sha256':opaque('inventory'), 'observation_deployment_id':plan,
         'operational_state_changed_at':'2000-01-01T00:00:00+00:00',
         'observation_issued_at':issued, 'observation_expires_at':expires}
    return {**rt.DEFAULT_CONFIG, 'mode':'observe', 'policy_status':'APPROVED', 'approval':True,
            'plan_id':plan, 'issued_at':issued, 'expires_at':expires, 'normal_policy':p,
            'source_sha256':manifest, 'machine_sha256':opaque('machine'),
            'recorder_config_sha256':opaque('recorder-config'), 'receiver_source_sha256':opaque('receiver'),
            'recording_volume_path':'/synthetic-no-media-read',
            'unit_name':'bmes-argus-startup-' + uuid.UUID(plan).hex[:12]}


def exercise(rt, config, *, local_class=None, clock=time.time):
    """Actual Runtime methods; only cancelled markers are isolated in the success case."""
    local_class = local_class or rt.Local
    root, run_root = rt.checked_config(config)
    production_control = Path(config['disable_file'])
    production_sender = rt.REPORT_ROOT / 'OBSERVATION_DISABLED'
    blocked = rt.Runtime(config, local=local_class(), clock=clock)
    results = {'installed_disabled_guard': expect('startup_disabled', blocked.guard)}

    class FixtureLocal(local_class):
        def translated(self, path):
            path = Path(path)
            if path == production_control:
                return run_root / 'fixture-control-disabled.json'
            if path == production_sender:
                return run_root / 'fixture-sender-disabled.json'
            return path

        def marker(self, path):
            return super().marker(self.translated(path))

        def write(self, path, value):
            return super().write(self.translated(path), value)

        def read_owned(self, path):
            return super().read_owned(self.translated(path))

        def metadata(self, *args):
            raise AssertionError('fixture_forbids_recording_metadata')

        def run(self, *args):
            raise AssertionError('fixture_forbids_worker_and_transport')

    local = FixtureLocal()
    runtime = rt.Runtime(config, local=local, clock=clock)
    props, caps = runtime.guard()
    demand(caps is True, 'actual_caps_not_verified')
    changed = copy.deepcopy(props)
    changed['MemoryMax'] = 'infinity'
    results['synthetic_bad_cap'] = expect('startup_unit_caps_unverified',
        lambda: rt.check_unit(config, changed, local.membership()))
    expired = rt.Runtime(config, local=local, clock=lambda: config['expires_at'])
    results['synthetic_expired_clock'] = expect('startup_lease_expired', expired.guard)
    results['actual_arm'] = runtime.arm()
    demand(results['actual_arm'].get('armed') is True, 'arm_not_verified')
    results['duplicate_arm'] = expect('startup_runtime_already_used', runtime.arm)

    # Bounded synthetic allocation/CPU activity makes meaningful counters visible.
    memory = bytearray(4 * 1024 * 1024)
    for index in range(0, len(memory), 4096):
        memory[index] = 1
    started = time.monotonic()
    checksum = 0
    while time.monotonic() - started < .15:
        checksum = (checksum * 33 + 17) % 1000003
    results['actual_finish'] = runtime.finish()
    finish = results['actual_finish']
    if not all(finish.get(key) is True for key in
               ('disabled', 'accounting_complete', 'caps_verified', 'loaded_during_capture')):
        raise CapturedFailure('actual_accounting_or_disable_incomplete', results)
    results['cases_passed'] = 5
    results['synthetic_input_only'] = True
    results['production_markers_remapped_only_for_synthetic_success'] = True
    results['no_metadata_collect_exchange_calls'] = True
    return results


def fingerprint(path):
    st = path.lstat()
    demand(stat.S_ISREG(st.st_mode) and not path.is_symlink(), 'preservation_path_unprotected')
    demand(st.st_size <= 131072, 'preservation_file_unbounded')
    return {'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'inode':st.st_ino,
            'device':st.st_dev, 'mode':stat.S_IMODE(st.st_mode), 'uid':st.st_uid, 'gid':st.st_gid}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate', required=True)
    parser.add_argument('--plan-id', required=True)
    args = parser.parse_args()
    demand(os.geteuid() == 0 and re.fullmatch('[0-9a-f]{40}', args.candidate), 'fixture_root_candidate_required')
    demand(str(uuid.UUID(args.plan_id)) == args.plan_id, 'fixture_identity_invalid')
    root = Path('/opt/bmes-argus-observation/candidates') / args.candidate
    for directory in (root, root/'recovery', *(root.parents)):
        st = directory.lstat()
        demand(not directory.is_symlink() and stat.S_ISDIR(st.st_mode) and st.st_uid == 0
               and not st.st_mode & 0o022, 'fixture_source_root_unprotected')
    sys.path.insert(0, str(root))
    from recovery import argus_startup_runtime as rt
    # Explicitly forbid every entrypoint that could observe media or report.
    def forbidden(*args, **kwargs):
        raise AssertionError('fixture_operational_entrypoint_forbidden')
    rt.Runtime.metadata = rt.Runtime.collect = rt.Runtime.exchange = forbidden
    rt.presence.collect_presence = rt.recording.collect_baseline = forbidden
    rt.transport.send = rt.transport.relay = rt.transport.bounded_report_run = forbidden

    paths = [rt.BASE/'startup-config.json', rt.CONTROL/'OBSERVATION_DISABLED',
             rt.REPORT_ROOT/'OBSERVATION_DISABLED']
    before = {str(path): fingerprint(path) for path in paths}
    installed = json.loads(paths[0].read_bytes())
    demand(installed.get('mode') == 'disabled' and installed.get('approval') is False,
           'installed_config_not_disabled')
    result = {'schema_version':1, 'candidate_commit':args.candidate, 'fixture_id':args.plan_id,
              'started_at':time.time(), 'outcome':'FAIL', 'real_observation':False}
    try:
        config = synthetic_config(rt, args.candidate, args.plan_id, time.time())
        result.update(exercise(rt, config))
        result['outcome'] = 'PASS'
    except Exception as exc:
        # Whitelist failure labels only; no exception value or config is exported.
        if isinstance(exc, CapturedFailure):
            result.update(exc.captured)
        result['failure_type'] = type(exc).__name__
        if isinstance(exc, ValueError) and re.fullmatch('[a-z_]{1,80}', str(exc)):
            result['failure_reason'] = str(exc)
    finally:
        after = {str(path): fingerprint(path) for path in paths}
        result['installed_policy_and_markers_unchanged'] = before == after
        if before != after:
            result['outcome'] = 'FAIL'
        result['finished_at'] = time.time()
        result['elapsed_seconds'] = result['finished_at'] - result['started_at']
        output = rt.BASE/'startup-state'/('fixture-' + args.plan_id + '.json')
        rt.write_new(output, result)
        print(json.dumps(result, sort_keys=True), flush=True)
    return 0 if result['outcome'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
