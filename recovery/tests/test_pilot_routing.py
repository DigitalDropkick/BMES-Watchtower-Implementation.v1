"""Apply the real staff-delivery hook to synthetic topology/delivery history."""
import copy
import json
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

from bridge.vendor import blue_field_evidence
from recovery.recording_evidence import stamp
from recovery.staged.sentry_normal_guard import owner_only_event, owner_only_route

ROOT=Path(__file__).resolve().parents[2]
GROUP='blue_moon_portable'


class RoutingTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        target=Path(self.tmp.name)/'staff.py'
        target.write_text((ROOT/'recovery/tests/fixtures/staff_delivery.py').read_text())
        applied=subprocess.run(['patch','--batch','--fuzz=0',str(target),str(ROOT/'recovery/staged/sentry-owner-route.patch')],
                               capture_output=True,text=True)
        self.assertEqual(applied.returncode,0,applied.stdout+applied.stderr)
        self.module={};exec(compile(target.read_text(),str(target),'exec'),self.module)
        self.path=Path(self.tmp.name)/'routing.db';self.db=sqlite3.connect(self.path);self.db.row_factory=sqlite3.Row
        self.addCleanup(lambda:self.db.close())
        self.db.executescript('''CREATE TABLE topology_group_events(id INTEGER PRIMARY KEY,group_name,old_state,new_state,observed_at,context_json,summary);
          CREATE TABLE topology_group_current(group_name PRIMARY KEY,state,last_evaluated_at);
          CREATE TABLE blue_telegram_users(user_id,role,enabled);
          CREATE TABLE topology_notification_outbox(id,state); INSERT INTO topology_notification_outbox VALUES(1,'retained-owner-route');''')
        self.module['initialize'](self.db)
        self.db.execute("INSERT INTO blue_telegram_users VALUES('synthetic-staff','viewer',1)")
        self.db.execute("INSERT INTO blue_alert_recipients(user_id,chat_id) VALUES('synthetic-staff','synthetic-staff')")
        self.now=time.time()
        self.policy={'normal_recording':{'mode':'observe','policy_status':'APPROVED','owner_only_window':{
            'approved':True,'starts_at':stamp(self.now-60),'expires_at':stamp(self.now+60),
            'deployment_state_changed_at':'binding','expected_systems':['sentry-ser5','other-test-system']}}}
        self.healthy={'members':[{'name':n,'state':'healthy'} for n in ['sentry-ser5','other-test-system']],
            'operational_state':{'systems':{n:{'state':'DEPLOYED','changed_at':'binding'} for n in ['sentry-ser5','other-test-system']},
                                 'field_states':{n:{'field_state':'healthy'} for n in ['sentry-ser5','other-test-system']}}}
        self.degraded=copy.deepcopy(self.healthy)
        self.degraded['operational_state']['field_states']['sentry-ser5']['field_state']='field_degraded'
        self.event(1,'healthy','healthy',self.healthy,self.now-90)
        self.sender=Mock(return_value='synthetic-message-id')

    def event(self,ident,old,new,context,at=None):
        self.db.execute('INSERT INTO topology_group_events VALUES(?,?,?,?,?,?,?)',
                        (ident,GROUP,old,new,stamp(self.now-1 if at is None else at),json.dumps(context),'synthetic event'))
        self.db.execute('INSERT OR REPLACE INTO topology_group_current VALUES(?,?,?)',(GROUP,new,stamp(self.now)))
        self.db.commit()
        return self.db.execute('SELECT * FROM topology_group_events WHERE id=?',(ident,)).fetchone()

    def deliver(self):
        with patch.object(blue_field_evidence,'load_policy',return_value=self.policy):
            self.module['deliver'](self.db,'synthetic-token','synthetic-owner',lambda *_:True,lambda _:'synthetic fault',sender=self.sender)
        self.assertEqual(self.db.execute('SELECT state FROM topology_notification_outbox').fetchone()[0],'retained-owner-route')

    def test_pilot_degradation_and_correlated_recovery_do_not_reach_staff(self):
        self.event(2,'healthy','deployment_application_degraded',self.degraded,self.now-30)
        self.deliver();self.sender.assert_not_called()
        event=self.event(3,'deployment_application_degraded','healthy',self.healthy)
        self.assertTrue(owner_only_route(self.db,event,self.policy))
        self.deliver();self.sender.assert_not_called()
        self.assertEqual(self.db.execute('SELECT count(*) FROM blue_alert_deliveries').fetchone()[0],0)

    def test_window_expiry_and_restart_keep_original_degradation_recovery_pair(self):
        self.policy['normal_recording']['owner_only_window'].update(starts_at=stamp(self.now-90),expires_at=stamp(self.now-20))
        self.event(2,'healthy','deployment_observability_degraded',self.degraded,self.now-30)
        self.deliver();self.sender.assert_not_called()
        self.db.close();self.db=sqlite3.connect(self.path);self.db.row_factory=sqlite3.Row
        event=self.event(3,'deployment_observability_degraded','healthy',self.healthy)
        self.assertTrue(owner_only_route(self.db,event,self.policy))
        self.deliver();self.sender.assert_not_called()

    def test_mixed_fault_and_its_recovery_keep_ordinary_delivery(self):
        mixed=copy.deepcopy(self.degraded)
        mixed['operational_state']['field_states']['other-test-system']['field_state']='field_degraded'
        self.event(2,'healthy','deployment_application_outage',mixed,self.now-30);self.deliver()
        self.assertEqual(self.sender.call_count,1)
        self.event(3,'deployment_application_outage','deployment_application_degraded',self.degraded,self.now-20);self.deliver()
        self.assertEqual(self.sender.call_count,1)
        self.event(4,'deployment_application_degraded','healthy',self.healthy);self.deliver()
        self.assertEqual(self.sender.call_count,2)
        self.assertIn('REPORTED INCIDENT CLEARED',self.sender.call_args.args[2])

    def test_previous_staff_delivery_requires_recovery_even_for_a_sentry_only_event(self):
        event=self.event(2,'healthy','deployment_application_degraded',self.degraded,self.now-30)
        self.db.execute("INSERT INTO blue_alert_deliveries(event_id,user_id,queued_at,status,sent_at) VALUES(2,'synthetic-staff',?,'sent',?)",
                        (stamp(self.now-30),stamp(self.now-29)));self.db.commit()
        event=self.event(3,'deployment_application_degraded','healthy',self.healthy)
        self.assertFalse(owner_only_route(self.db,event,self.policy));self.deliver()
        self.assertEqual(self.sender.call_count,1)

    def test_network_other_system_wrong_group_binding_and_incomplete_context_not_suppressed(self):
        event=dict(self.event(2,'healthy','deployment_application_degraded',self.degraded))
        self.assertTrue(owner_only_event(event,self.policy))
        variants=[{**event,'group_name':'other-group'}]
        for change in ['network','other','binding','missing']:
            ctx=copy.deepcopy(self.degraded)
            if change=='network':ctx['members'][0]['state']='unreachable'
            if change=='other':ctx['operational_state']['field_states']['other-test-system']['field_state']='unknown'
            if change=='binding':ctx['operational_state']['systems']['sentry-ser5']['changed_at']='new-deployment'
            if change=='missing':ctx['operational_state']['systems'].pop('other-test-system')
            variants.append({**event,'context_json':json.dumps(ctx)})
        for candidate in variants:self.assertFalse(owner_only_event(candidate,self.policy))
        self.policy['normal_recording']['mode']='disabled'
        self.deliver();self.assertEqual(self.sender.call_count,1)

    def test_unpaired_or_broken_history_never_suppresses_recovery(self):
        self.event(2,'unexpected_state','deployment_application_degraded',self.degraded,self.now-30)
        event=self.event(3,'deployment_application_degraded','healthy',self.healthy)
        self.assertFalse(owner_only_route(self.db,event,self.policy))
        self.db.execute('DELETE FROM topology_group_events WHERE id=1');self.db.commit()
        self.assertFalse(owner_only_route(self.db,event,self.policy))

    def test_setup_observation_does_not_create_deployed_recording_alerts(self):
        namespace={}
        exec(compile((ROOT/'recovery/tests/fixtures/topology_classify.py').read_text(),'topology_fixture','exec'),namespace)
        classify=namespace['classify_group']
        for context in [self.healthy,self.degraded]:
            context=copy.deepcopy(context)
            context['operational_state']['systems']['sentry-ser5']['state']='SETUP'
            state,*_=classify(GROUP,{'policy':'deployment_aware'},context['members'],context['operational_state'])
            self.assertEqual(state,'healthy')
        # Other deployed system faults remain visible during Sentry observation.
        context['members'][1]['state']='unreachable'
        self.assertEqual(classify(GROUP,{'policy':'deployment_aware'},context['members'],context['operational_state'])[0],
                         'deployment_member_outage')


if __name__=='__main__':unittest.main()
