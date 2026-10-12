"""Construct the exact approved runtime configuration without activating it."""
from . import context as ctx
import json
from recovery.core import Policy

def configs(pilot,expiry,session,allowance,setup_changed_at):
 r=ctx.ROOTS['watchtower'];s=ctx.ROOTS['sentry'];w=ctx.ROOTS['worker']
 d=json.loads((ctx.REPO/'recovery/config/repair-controller-disabled.json').read_bytes())
 d.update(mode='pilot',policy_status='APPROVED',policy_version='sentry-replacement-driver-v1',deployment=pilot,
          diagnostics_enabled=True,diagnostic_agent='bmes-diagnostic',diagnostic_session_key=session['session_key'],
          repairs_paused=False,allowed_actions=['start_camera1_recording'],repairable_faults=['manual_recording_stopped'],
          default_action='start_camera1_recording',operators=['astro','ddk-watchtower'],
          primary_routes=['existing_watchtower_addam_dm'],escalation_routes=['existing_watchtower_addam_dm'],
          source_database=ctx.DATABASE,production_state_database=ctx.DATABASE,evidence_policy=r+'/maintenance/normal-evidence.json',
          ssh_destination='ddropkick@100.122.49.102',worker_path=w+'/recovery/worker.py',worker_config=w+'/worker.json',worker_state=w+'/worker-state',
          worker_allowance_id=allowance,notification_routes_file=r+'/maintenance/owner-routes.json',
          controlled_pilot=True,owner_maintenance=True,controller_root=r,invocation_state=r+'/invocation-state',
          maintenance_expires_at=expiry,pilot_fault_file=r+'/maintenance/FAULT.json',
          deployment_state_changed_at=setup_changed_at,
          pilot_approval={k:True for k in ['policy','maintenance_window','worker','recording_inventory','notification_recipients','notification_delivery','adapter_contract','diagnostic_contract']})
 # Flags refer to the owner's approval plus separately saved completed preflights.
 # They are not a claim that the future message has already been delivered.
 p=Policy(d)
 worker=json.loads((ctx.REPO/'recovery/config/worker-disabled.json').read_bytes())
 worker.update(mode='pilot',approval=True,repairs_paused=False,deployment=pilot,
               allowed_actions=['start_camera1_recording'],repairable_faults=['manual_recording_stopped'],
               controller_policy=p.digest,one_shot=True,max_actions=1,allowance_id=allowance,allowance_expires_at=expiry,
               controlled_pilot=True,owner_maintenance=True,owner_maintenance_policy=w+'/maintenance/owner-policy.json',
               maintenance_expires_at=expiry,pilot_fault_file=w+'/maintenance/FAULT.json')
 diag=json.loads((ctx.REPO/'recovery/config/diagnostic-disabled.json').read_bytes())
 diag.update(mode='pilot',policy_status='APPROVED',approval=True,tool_free_session_approved=True,
             deployment=pilot,controller_policy=p.digest,agent_id='bmes-diagnostic',session_key=session['session_key'],session_id=session['session_id'],
             binding_file=s+'/maintenance/diagnostic-binding.json',binding_sha256=session.get('binding_sha256'),
             one_shot=True,controlled_pilot=True,owner_maintenance=True,owner_maintenance_policy=s+'/maintenance/owner-policy.json',
             maintenance_expires_at=expiry,pilot_fault_file=s+'/maintenance/FAULT.json')
 routes={'existing_watchtower_addam_dm':{'token_file':'/etc/ddk-watchtower/telegram_bot_token','chat_id_file':'/etc/ddk-watchtower/telegram_chat_id'}}
 return {'controller':d,'controller_digest':p.digest,'worker':worker,'diagnostic':diag,'routes':routes}
