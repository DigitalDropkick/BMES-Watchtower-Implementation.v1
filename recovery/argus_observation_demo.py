"""Synthetic, finite fresh -> stale -> fresh demonstration; never accesses a host."""
import argparse
import hashlib
import json
from pathlib import Path
import time
import uuid

from .boot_inventory import DEFAULT_POLICY
from .isolated_observation import ObservationStore, canonical, sign, render_html


def opaque(value):
    return hashlib.sha256(value.encode()).hexdigest()


def run(directory, now=None):
    directory = Path(directory).absolute()
    directory.mkdir(mode=0o700, parents=False, exist_ok=False)
    now = time.time() if now is None else now
    boot = now - 1000
    boot_id = str(uuid.uuid4())
    key = b'synthetic-demo-only-never-a-production-credential'
    policy = {**DEFAULT_POLICY, 'mode': 'observe', 'policy_status': 'APPROVED', 'approval': True,
              'observation_deployment_id': str(uuid.uuid4()), 'operational_state_changed_at': '2026-09-22T19:54:17.271969+00:00',
              'disable_file': str(directory / 'OBSERVATION_DISABLED'),
              'authentication_key_sha256': hashlib.sha256(key).hexdigest(),
              'observation_issued_at': boot, 'observation_expires_at': boot + 1800,
              'provenance': 'synthetic_demo'}
    policy.update({k: opaque('synthetic-' + k) for k in ('collector_sha256', 'host_sha256', 'storage_sha256', 'inventory_sha256')})
    policy['view_slots'] = {opaque('synthetic-view-' + str(i)): i + 11 for i in range(4)}
    store = ObservationStore(directory / 'argus-observation.sqlite3', policy, key, create=True)
    def send(end, sequence, *, missing=False):
        report = {k: policy[k] for k in ('system', 'collector_sha256', 'host_sha256', 'storage_sha256',
                   'inventory_sha256', 'observation_deployment_id', 'operational_state', 'operational_state_changed_at')}
        report.update(schema_version=1, evidence_kind='real-recording-measurement', boot_identity_verified=True,
                      device_mapping_verified=True, inventory_complete=True, boot_id=boot_id, boot_started_at=boot,
                      measurement_started_at=boot + end - 35, observed_at=boot + end, sequence=sequence,
                      storage={'mount_verified': True, 'free_percent': 75, 'available_bytes': 750000, 'total_bytes': 1000000},
                      devices=[{'device_id': opaque('synthetic-device-' + str(i)), 'views': [
                          {'view_id': opaque('synthetic-view-' + str(i)), 'identity_observed': True,
                           'recording_policy': 'continuous', 'growth_measured': True, 'growth_bytes': 1500000,
                           'recording_now': True,
                           'decode_verified': True, 'decoded_frames': 50, 'media_observed_at': boot + end - 10,
                           'warning_counts': {'timestamp': 0}}]} for i in range(3 if missing else 4)])
        raw = canonical(report)
        return store.ingest(raw, sign(raw, key), now=boot + end + .125)
    first = send(40, 1)
    fresh = send(345, 2)
    stale = store.status(now=boot + 526)
    missing = send(600, 3, missing=True)
    resumed = send(900, 4)
    (directory / 'OBSERVATION_DISABLED').touch(mode=0o600)
    view = store.status(now=now)
    outcomes = {'label': 'SYNTHETIC INPUTS AND SIMULATED EVALUATION TIMES; no host/recording/provider proof',
                'first_boot_capture': first, 'fresh': fresh, 'stale': stale, 'missing': missing, 'resumed': resumed,
                'assertions': {'fresh': fresh['status'] == 'qualified_sampled', 'stale': stale['status'] == 'unknown',
                               'missing': missing['status'] == 'unknown', 'resumed': resumed['status'] == 'qualified_sampled'}}
    if not all(outcomes['assertions'].values()):
        raise AssertionError('synthetic_transition_failed')
    (directory / 'policy.json').write_bytes(canonical(policy)); (directory / 'policy.json').chmod(0o600)
    (directory / 'transitions.json').write_bytes(canonical(outcomes)); (directory / 'transitions.json').chmod(0o600)
    (directory / 'index.html').write_text(render_html(view))
    return {'directory': str(directory), 'assertions': outcomes['assertions'],
            'disabled': True, 'processes_started': 0, 'production_access': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory', required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.directory), sort_keys=True))


if __name__ == '__main__':
    main()
