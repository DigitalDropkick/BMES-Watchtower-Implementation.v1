"""Pure full-plan checks, shared by rehearsal and the mutating writer.

No clock, access, configuration file or production data is changed here.
"""
import math
import uuid
from recovery.core import Policy
from recovery.deploy.maintenance_policy import prepare_normal_policy
from recovery.normal_transport import lifecycle_module


def validate_configs(values, normal, installed, commit):
    prepared = prepare_normal_policy(installed, normal, commit)
    if lifecycle_module(normal).__name__ != 'recovery.maintenance':
        raise ValueError('maintenance lifecycle required')
    p = Policy(values['controller'])
    if p.digest != values['controller_digest']:
        raise ValueError('controller policy correlation changed')
    d = p.data
    root = '/opt/ddk-watchtower/repair-candidates/' + commit
    required = dict(system='sentry-ser5', deployment=normal['deployment_id'],
                    controlled_pilot=True, owner_maintenance=True, controller_root=root,
                    evidence_policy=root+'/maintenance/normal-evidence.json',
                    resolution_seconds=1800, ack_seconds=300, diagnostic_seconds=60,
                    job_seconds=15, max_actions=1, notification_attempts=3,
                    allowed_actions=['start_camera1_recording'],
                    repairable_faults=['manual_recording_stopped'],
                    primary_routes=['existing_watchtower_addam_dm'],
                    escalation_routes=['existing_watchtower_addam_dm'],
                    diagnostic_agent='bmes-diagnostic',
                    diagnostic_session_key='agent:bmes-diagnostic:subagent:bmes-recovery-diagnostics')
    if any(type(d.get(k)) is not type(v) or d[k] != v for k,v in required.items()):
        raise ValueError('fixed controller scope or deadline changed')
    expiry = d['maintenance_expires_at']
    if type(expiry) not in (float,int) or not math.isfinite(expiry) or expiry <= 0:
        raise ValueError('finite absolute expiry required')
    allowance=d['worker_allowance_id']
    if str(uuid.UUID(allowance)) != allowance:raise ValueError('new worker identity required')
    for key,role in [('worker','ddropkick'),('diagnostic','bmess-ii')]:
        c=values[key];r='/home/'+role+'/repair-candidates/'+commit
        expected=dict(mode='pilot',approval=True,system='sentry-ser5',deployment=d['deployment'],
                      controller_policy=p.digest,one_shot=True,controlled_pilot=True,
                      owner_maintenance=True,maintenance_expires_at=expiry,
                      owner_maintenance_policy=r+'/maintenance/owner-policy.json',
                      pilot_fault_file=r+'/maintenance/FAULT.json')
        if key=='worker':expected.update(repairs_paused=False,max_actions=1,allowance_id=allowance,
                allowance_expires_at=expiry,allowed_actions=['start_camera1_recording'],
                repairable_faults=['manual_recording_stopped'])
        else:expected.update(policy_status='APPROVED',tool_free_session_approved=True,
                agent_id='bmes-diagnostic',session_key='agent:bmes-diagnostic:subagent:bmes-recovery-diagnostics',
                package_version='2026.10.1',adapter_contract='openclaw-2026.10.1-bmes-v1',
                binding_file=r+'/maintenance/diagnostic-binding.json')
        if any(type(c.get(k)) is not type(v) or c[k] != v for k,v in expected.items()):
            raise ValueError('worker/diagnostic scope differs from controller')
        if key=='diagnostic' and str(uuid.UUID(c.get('session_id',''))) != c['session_id']:
            raise ValueError('existing restricted session identity required')
        if key=='diagnostic':
            import re
            if not re.fullmatch('[0-9a-f]{64}',c.get('binding_sha256') or ''):
                raise ValueError('reviewed diagnostic binding digest required')
    if values['routes'] != {'existing_watchtower_addam_dm':{
            'token_file':'/etc/ddk-watchtower/telegram_bot_token',
            'chat_id_file':'/etc/ddk-watchtower/telegram_chat_id'}}:
        raise ValueError('owner delivery route changed')
    return prepared
