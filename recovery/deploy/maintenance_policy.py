"""Pure preparation of a NEW owner-maintenance normal-intake policy.

No files, credentials, leases or services are changed here. The operator must check
installed hashes and the actual SETUP authority separately before applying it.
Never merge a closed observation window into the new maintenance lifecycle.
"""
import copy
import re
import uuid


def prepare_normal_policy(installed, proposed, commit):
    if not isinstance(commit, str) or not re.fullmatch('[0-9a-f]{40}', commit):
        raise ValueError('exact installed candidate required')
    root = '/opt/ddk-watchtower/repair-candidates/' + commit
    current = installed.get('normal_recording', {})
    if current.get('mode') != 'disabled' or current.get('runtime_source') != root:
        raise ValueError('installed mode or runtime source differs from reviewed candidate')
    required = dict(mode='observe', policy_status='APPROVED', system_id='sentry-ser5',
                    measurement_version=3, owner_maintenance=True, candidate_commit=commit,
                    maintenance_window=root + '/maintenance/MAINTENANCE.json',
                    disable_file=root + '/maintenance/OBSERVATION_DISABLED',
                    report_fresh_seconds=180, media_age_seconds=1200)
    if any(type(proposed.get(k)) is not type(v) or proposed[k] != v for k, v in required.items()):
        raise ValueError('approved maintenance scope or limits differ')
    if (proposed.get('camera_ids') != [1, 2, 3, 4]
            or any(type(i) is not int for i in proposed['camera_ids'])
            or any(k in proposed for k in ('observation_window', 'owner_only_window',
                                          'report_secret_file', 'disks', 'runtime_source_commit'))):
        raise ValueError('unexpected lifecycle, delivery, private mapping or source field')
    for name in ('deployment_id', 'cycle_id'):
        value = proposed.get(name)
        if not isinstance(value, str) or str(uuid.UUID(value)) != value:
            raise ValueError('canonical new pilot and actual cycle required')
    if proposed['deployment_id'] == current.get('deployment_id'):
        raise ValueError('previous observation or pilot cannot be reused')
    for name in ('disk_identity_digest', 'owner_authorization_sha256'):
        if not isinstance(proposed.get(name), str) or not re.fullmatch('[0-9a-f]{64}', proposed[name]):
            raise ValueError('measurement and authorization binding required')
    if not isinstance(proposed.get('inventory_version'), str) or not proposed['inventory_version']:
        raise ValueError('refreshed inventory required')
    if proposed.get('runtime_source', root) != root:
        raise ValueError('proposed source differs from reviewed candidate')
    result = copy.deepcopy(installed)
    # Replace only this entire explicitly supplied block. Retain other systems,
    # approvals and application policy; retire the old local lifecycle reference.
    result['normal_recording'] = {**copy.deepcopy(proposed), 'runtime_source': root}
    return result
