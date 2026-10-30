"""Synthetic normal-intake transactions and source-derived HTTP handler tests."""
import copy
import datetime as dt
import hashlib
import hmac
import io
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import types
import unittest
from unittest import mock

from bridge.vendor import blue_field_evidence
from recovery import boot_inventory as core
from recovery.isolated_observation import canonical
from recovery.staged import argus_normal_guard as normal
from recovery.tests.test_boot_inventory import BOOT, envelope, opaque
from recovery.tests.test_boot_inventory_capture import policy as roster_policy, roster
from recovery.tests import test_receiver_compatibility as legacy_tests

ROOT = Path(__file__).resolve().parents[2]


def policy(root):
    return {**normal.DEFAULT_POLICY, **roster_policy(), 'disable_file': str(root / 'OBSERVATION_DISABLED')}


def wrap(p, kind='recording', end=400, sequence=1, boot=BOOT):
    evidence = (roster(p, end=end, sequence=sequence, boot=boot)['report'] if kind == 'boot_roster'
                else envelope(p, end=end, sequence=sequence, boot=boot)['report'])
    return {'system_id': normal.SYSTEM, 'contract': normal.CONTRACT, 'kind': kind,
            'observed_at': normal.stamp(evidence['observed_at']),
            'recorder_instance_sha256': opaque('recorder-instance'), 'evidence': evidence}


class ArgusNormalGuardTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.p = policy(self.root); self.policy = {normal.SECTION: self.p}
        self.dbfile = self.root / 'synthetic.db'
        self.db = sqlite3.connect(self.dbfile); self.addCleanup(self.db.close)
        self.db.execute('CREATE TABLE operational_state(scope TEXT,state TEXT,changed_at TEXT)')
        self.db.execute('INSERT INTO operational_state VALUES (?,?,?)',
                        ('blue_moon:argus-ser5', 'DEPLOYED', self.p['operational_state_changed_at']))
        self.db.execute('CREATE TABLE blue_confirmations(system_name TEXT,confirmer_id TEXT)')
        self.db.execute('INSERT INTO blue_confirmations VALUES (?,?)', ('argus-ser5','synthetic-human'))
        normal.initialize(self.db); self.db.commit()

    def send(self, payload, now=None):
        self.db.execute('BEGIN IMMEDIATE')
        try:
            result = normal.ingest_authenticated(self.db, payload, self.policy,
                normal.stamp(payload['evidence']['observed_at'] + .125 if now is None else now), raw_body=canonical(payload))
            self.db.commit(); return result
        except BaseException:
            self.db.rollback(); raise

    def health(self, end=401):
        return normal.guard(self.db, normal.SYSTEM, self.policy, BOOT + end)

    def establish(self):
        self.assertTrue(self.send(wrap(self.p, 'boot_roster', 40, 1))['accepted'])
        self.assertTrue(self.send(wrap(self.p, 'boot_roster', 345, 2))['accepted'])
        self.assertTrue(self.send(wrap(self.p, 'recording', 400, 3))['accepted'])
        self.assertEqual(self.health()[0], 'healthy')

    def test_disabled_default_does_not_touch_state_and_preserves_legacy_and_other_systems(self):
        self.assertEqual(normal.DEFAULT_POLICY['mode'], 'disabled')
        self.assertIsNone(normal.guard(self.db, normal.SYSTEM, {normal.SECTION: normal.DEFAULT_POLICY}, BOOT))
        for system in ('sentry-ser5','ranger-ser5','other'):
            self.assertIsNone(normal.guard(self.db, system, self.policy, BOOT))
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM argus_normal_audit').fetchone()[0],0)
        with self.assertRaisesRegex(ValueError,'receiver_transaction_required'):
            normal.ingest_authenticated(self.db, {}, self.policy, normal.stamp(BOOT))

    def test_passive_roster_and_recording_share_exact_gate_and_sequence(self):
        self.establish()
        row=normal._row(self.db); state=json.loads(row['state_json'])
        self.assertEqual(state['qualification_due_at'],BOOT+340.125)
        self.assertEqual(state['last_sequence'],3)
        self.assertEqual(len(state['baseline']),4)
        raw=self.db.execute('SELECT payload_json,classification_json FROM argus_normal_reports ORDER BY id').fetchall()
        self.assertEqual(json.loads(raw[0][0]),wrap(self.p,'boot_roster',40,1))
        self.assertEqual(json.loads(raw[1][1])['expected_device_views'],state['baseline'])
        self.assertEqual(self.db.execute('SELECT * FROM blue_confirmations').fetchall(),[('argus-ser5','synthetic-human')])

    def test_recording_alone_cannot_manufacture_passive_boot_cohort(self):
        self.assertTrue(self.send(wrap(self.p,'recording',40,1))['accepted'])
        self.assertTrue(self.send(wrap(self.p,'recording',345,2))['accepted'])
        result=self.health(346)
        self.assertEqual(result[0],'unknown'); self.assertFalse(result[3]['evidence']['baseline_established'])
        self.assertEqual(json.loads(normal._row(self.db)['state_json'])['qualification_due_at'],BOOT+340.125)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM argus_normal_reports').fetchone()[0],2)

    def test_incomplete_roster_cannot_delegate_boot_selection_to_recording_report(self):
        value=wrap(self.p,'boot_roster',40,1)
        value['evidence']['witnesses'].pop()
        self.assertTrue(self.send(value)['accepted'])
        self.assertIsNone(normal._row(self.db)['roster_boot_id'])
        self.send(wrap(self.p,'recording',80,2))
        state=json.loads(normal._row(self.db)['state_json'])
        self.assertIsNone(state['boot_inventory'])
        self.send(wrap(self.p,'recording',400,3))
        self.assertFalse(self.health(401)[3]['evidence']['baseline_established'])

    def test_late_roster_never_backfills_current_boot(self):
        self.send(wrap(self.p,'boot_roster',500,1)); self.send(wrap(self.p,'recording',850,2))
        self.assertFalse(self.health(851)[3]['evidence']['baseline_established'])
        self.assertEqual(self.health(851)[0],'unknown')

    def test_stale_disabled_removed_policy_and_rejected_report_withdraw_cached_confidence(self):
        self.establish(); self.assertEqual(self.health(581)[0],'report_stale')
        self.p['mode']='disabled'; self.assertEqual(self.health()[0],'unknown')
        self.p['mode']='observe'
        self.assertEqual(normal.guard(self.db,normal.SYSTEM,{},BOOT+401)[0],'unknown')
        (self.root/'OBSERVATION_DISABLED').touch(); self.assertEqual(self.health()[0],'unknown')
        (self.root/'OBSERVATION_DISABLED').unlink()
        value=wrap(self.p,'recording',410,4); value['evidence']['storage_sha256']='f'*64
        self.assertFalse(self.send(value)['accepted']); self.assertEqual(self.health(411)[0],'unknown')
        self.assertTrue(all(v['status']=='unknown' for v in self.health(411)[3]['evidence']['current_view_measurements'].values()))
        self.assertTrue(self.send(wrap(self.p,'recording',420,5))['accepted']); self.assertEqual(self.health(421)[0],'healthy')

    def test_replays_and_restart_preserve_original_gate_and_withdraw(self):
        self.establish(); before=json.loads(normal._row(self.db)['state_json'])
        self.assertFalse(self.send(wrap(self.p,'recording',400,3),BOOT+402)['accepted'])
        with sqlite3.connect(self.dbfile) as reopened:
            state=json.loads(normal._row(reopened)['state_json'])
            self.assertEqual(state['qualification_due_at'],before['qualification_due_at'])
            self.assertEqual(state['last_sequence'],3)
            self.assertEqual(normal.guard(reopened,normal.SYSTEM,self.policy,BOOT+403)[0],'unknown')
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM argus_normal_reports').fetchone()[0],3)

    def test_new_boot_requires_new_roster_and_retains_old_boot_and_rejects_replay(self):
        self.establish()
        payload=wrap(self.p,'recording',40,1,BOOT+1000)
        payload['evidence']['boot_id']='9c883e2b-5273-4ebf-8eba-a077ce356422'
        self.assertTrue(self.send(payload)['accepted'])
        result=self.health(1041)
        self.assertEqual(result[0],'unknown'); self.assertFalse(result[3]['evidence']['baseline_established'])
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM argus_normal_history').fetchone()[0],1)
        self.assertFalse(self.send(wrap(self.p,'recording',1100,4),BOOT+1101)['accepted'])
        self.assertEqual(normal._row(self.db)['boot_id'],payload['evidence']['boot_id'])

    def test_state_clock_policy_storage_host_and_instance_drift_rejected(self):
        self.establish()
        for key in ('storage_sha256','host_sha256','inventory_sha256','collector_sha256'):
            value=wrap(self.p,'recording',410,4); value['evidence'][key]='f'*64
            self.assertFalse(self.send(value)['accepted'])
        value=wrap(self.p,'recording',410,4); value['recorder_instance_sha256']='f'*64
        self.assertFalse(self.send(value)['accepted'])
        self.assertFalse(self.send(wrap(self.p,'recording',410,4),BOOT+409)['accepted'])
        self.db.execute("UPDATE operational_state SET changed_at='changed'");self.db.commit()
        self.assertFalse(self.send(wrap(self.p,'recording',410,4))['accepted'])
        self.assertEqual(self.health(411)[0],'unknown')

    def test_malformed_or_removed_policy_sections_never_abort_the_guard(self):
        self.establish()
        for malformed in (None, [], 'invalid', {}):
            candidate={normal.SECTION:malformed}
            self.assertFalse(normal.enabled(normal.SYSTEM,candidate))
            self.assertEqual(normal.guard(self.db,normal.SYSTEM,candidate,BOOT+401)[0],'unknown')

    def test_zero_growth_with_confirmed_stop_is_application_degraded_but_missing_measurement_is_unknown(self):
        self.establish()
        value=wrap(self.p,'recording',410,4)
        view=value['evidence']['devices'][0]['views'][0]
        view.update(growth_bytes=0,recording_now=False)
        self.assertTrue(self.send(value)['accepted'])
        self.assertEqual(self.health(411)[0],'field_degraded')
        value=wrap(self.p,'recording',420,5)
        value['evidence']['devices'][0]['views'][0].update(growth_bytes=0,growth_measured=None,recording_now=False)
        self.send(value);self.assertEqual(self.health(421)[0],'unknown')

    def test_corrupt_durable_state_never_aborts_guard_or_claims_health(self):
        self.establish()
        for bad in ('[1]', '{}', '{"last_observed_at":"bad"}', 'invalid-json'):
            self.db.execute('UPDATE argus_normal_state SET state_json=?',(bad,)); self.db.commit()
            self.assertEqual(self.health()[0],'unknown')

    def test_installed_guard_patch_applies_and_routes_argus_only(self):
        target=self.root/'blue_field_guard.py'
        target.write_text((ROOT/'recovery/tests/fixtures/argus_normal_guard_method.txt').read_text())
        applied=subprocess.run(['patch','--batch','--fuzz=0',str(target),str(ROOT/'recovery/staged/argus-normal-field-guard.patch')],capture_output=True,text=True)
        self.assertEqual(applied.returncode,0,applied.stdout+applied.stderr)
        namespace={}
        exec(compile(target.read_text(),str(target),'exec'),namespace)
        self.establish()
        with mock.patch('recovery.staged.argus_normal_guard.time.time',return_value=BOOT+401):
            self.assertEqual(namespace['evaluate_system'](self.db,normal.SYSTEM,self.policy)[0],'healthy')
        # No human/checklist tables are referenced by this Argus branch.
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM blue_confirmations').fetchone()[0],1)

    def test_existing_deployed_classifier_retains_problem_and_recovery_semantics(self):
        namespace={}
        exec(compile((ROOT/'recovery/tests/fixtures/topology_classify.py').read_text(),'topology_fixture','exec'),namespace)
        classify=namespace['classify_group']
        members=[{'name':name,'state':'healthy'} for name in ['argus-ser5','sentry-ser5','ranger-ser5']]
        context={'systems':{name:{'state':'DEPLOYED','changed_at':self.p['operational_state_changed_at']} for name in ['argus-ser5','sentry-ser5','ranger-ser5']},
                 'field_states':{name:{'field_state':'healthy'} for name in ['argus-ser5','sentry-ser5','ranger-ser5']}}
        for field,expected in [('unknown','deployment_observability_degraded'),('report_stale','deployment_observability_degraded'),
                               ('field_degraded','deployment_application_degraded'),('healthy','healthy')]:
            context['field_states']['argus-ser5']['field_state']=field
            self.assertEqual(classify('blue_moon_portable',{'policy':'deployment_aware'},members,context)[0],expected)
        members[1]['state']='unreachable'
        self.assertEqual(classify('blue_moon_portable',{'policy':'deployment_aware'},members,context)[0],'deployment_member_outage')

    def test_transaction_rollback_cannot_commit_split_normal_state(self):
        payload=wrap(self.p,'boot_roster',40,1)
        self.db.execute('BEGIN IMMEDIATE')
        self.assertTrue(normal.ingest_authenticated(self.db,payload,self.policy,normal.stamp(BOOT+40.125))['accepted'])
        self.db.rollback()
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM argus_normal_reports').fetchone()[0],0)
        self.assertIsNone(normal._row(self.db))


class ArgusNormalReceiverTests(unittest.TestCase):
    def setUp(self):
        self.legacy=legacy_tests.ReceiverCompatibilityTests(); self.legacy.setUp(); self.addCleanup(self.legacy.doCleanups)
        self.module=self.legacy.receiver('legacy_receiver')
        self.p=policy(self.legacy.root);self.policy={normal.SECTION:self.p}
        (self.module.SECRETS/'argus-ser5').write_bytes(self.legacy.secret)
        target=self.legacy.root/'field_report_receiver.py'
        target.write_text('class Patched:\n'+(ROOT/'recovery/tests/fixtures/argus_normal_receiver_method.txt').read_text())
        applied=subprocess.run(['patch','--batch','--fuzz=0',str(target),str(ROOT/'recovery/staged/argus-normal-receiver.patch')],capture_output=True,text=True)
        self.assertEqual(applied.returncode,0,applied.stdout+applied.stderr)
        exec(compile(target.read_text(),str(target),'exec'),self.module.__dict__)
        self.module.Handler.do_POST=self.module.Patched.do_POST
        with sqlite3.connect(self.module.DB_PATH) as db:
            db.execute('CREATE TABLE operational_state(scope,state,changed_at)')
            db.execute('INSERT INTO operational_state VALUES (?,?,?)',('blue_moon:argus-ser5','DEPLOYED',self.p['operational_state_changed_at']))
            normal.initialize(db)

    def post(self,payload,*,now=None,signature=None,raw=None,system='argus-ser5'):
        body=canonical(payload) if raw is None else raw
        now=payload['evidence']['observed_at']+.125 if now is None else now
        handler=object.__new__(self.module.Handler);handler.path='/field/report';handler.rfile=io.BytesIO(body)
        handler.headers={'X-DDK-System':system,'Content-Length':str(len(body)),
                         'X-DDK-Signature':signature or hmac.new(self.legacy.secret,body,hashlib.sha256).hexdigest()}
        replies=[];handler.reply=lambda status,value:replies.append((status,value))
        class ClockDate(dt.datetime):
            @classmethod
            def now(cls,tz=None):return dt.datetime.fromtimestamp(now,tz or dt.timezone.utc)
        with mock.patch.object(blue_field_evidence,'load_policy',return_value=self.policy), \
                mock.patch.object(self.module,'datetime',types.SimpleNamespace(datetime=ClockDate,timezone=dt.timezone)), \
                mock.patch('recovery.staged.argus_normal_guard.time.time',return_value=now):
            handler.do_POST()
        return replies[0]

    def test_actual_patched_handler_authenticates_preserves_fields_precision_and_rejects_duplicate(self):
        payload=wrap(self.p,'boot_roster',40.25,1)
        self.assertEqual(self.post(payload)[0],202)
        with sqlite3.connect(self.module.DB_PATH) as db:
            row=db.execute('SELECT payload_json,observed_at,received_at FROM blue_field_current').fetchone()
            self.assertEqual(json.loads(row[0]),payload)
            self.assertEqual(normal.parsed(row[2]),BOOT+40.375)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM argus_normal_reports').fetchone()[0],1)
        self.assertEqual(self.post(payload,now=BOOT+41)[0],400)
        self.assertEqual(self.post(payload,signature='forged')[0],401)
        with sqlite3.connect(self.module.DB_PATH) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM argus_normal_audit').fetchone()[0],2)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM blue_field_reports').fetchone()[0],1)

    def test_disabled_contract_cannot_fall_through_legacy_healthy(self):
        self.p['mode']='disabled'
        self.assertEqual(self.post(wrap(self.p,'boot_roster',40,1))[0],403)
        with sqlite3.connect(self.module.DB_PATH) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM blue_field_reports').fetchone()[0],0)

    def test_submicrosecond_source_and_receipt_are_retained_without_accepting_future_numeric_time(self):
        observed=BOOT+40.1234567
        now=observed+.1234567
        value=wrap(self.p,'boot_roster',observed-BOOT,1)
        self.assertEqual(self.post(value,now=now)[0],202)
        with sqlite3.connect(self.module.DB_PATH) as db:
            received,stored,raw=db.execute('SELECT received_epoch,observed_epoch,payload_json FROM argus_normal_reports').fetchone()
            self.assertEqual(received,now);self.assertEqual(stored,observed)
            self.assertEqual(json.loads(raw),value)
        # Both ISO strings render the same microsecond; numeric evidence is
        # still future-dated and must be rejected, never rounded into validity.
        arrival=BOOT+40.5
        future=arrival+2**-22
        self.assertEqual(normal.stamp(arrival),normal.stamp(future))
        self.assertEqual(self.post(wrap(self.p,'boot_roster',future-BOOT,2),now=arrival)[0],400)

    def test_authenticated_duplicate_json_keys_are_rejected_inside_transaction(self):
        payload=wrap(self.p,'boot_roster',40,1)
        raw=canonical(payload).replace(b'"contract":',b'"contract":"ignored","contract":',1)
        self.assertEqual(self.post(payload,raw=raw)[0],400)
        with sqlite3.connect(self.module.DB_PATH) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM argus_normal_audit').fetchone()[0],1)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM blue_field_reports').fetchone()[0],0)

    def test_authenticated_malformed_json_withdraws_prior_health_before_legacy_parser(self):
        for kind,end,sequence in [('boot_roster',40,1),('boot_roster',345,2),('recording',400,3)]:
            self.assertEqual(self.post(wrap(self.p,kind,end,sequence))[0],202)
        self.assertEqual(self.post(wrap(self.p,'recording',410,4),raw=b'{bad-json')[0],400)
        with sqlite3.connect(self.module.DB_PATH) as db:
            self.assertEqual(normal.guard(db,normal.SYSTEM,self.policy,BOOT+411)[0],'unknown')
            self.assertEqual(db.execute('SELECT COUNT(*) FROM blue_field_reports').fetchone()[0],3)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM argus_normal_audit').fetchone()[0],4)

    def test_sentry_v3_precision_and_replay_remain_unchanged(self):
        with mock.patch.object(sys, 'path', [str(ROOT/'recovery/tests'), *sys.path]):
            from recovery.tests.test_repair_preparation import fixture
        p,value,now=fixture(BOOT+400.25)
        p.update(mode='observe',policy_status='APPROVED')
        self.policy['normal_recording']=p
        with mock.patch('recovery.staged.sentry_normal_guard.time.time',return_value=now+.125):
            self.assertEqual(self.post(value,system='sentry-ser5',now=now+.125)[0],202)
            self.assertEqual(self.post(value,system='sentry-ser5',now=now+.125)[0],409)
        with sqlite3.connect(self.module.DB_PATH) as db:
            row=db.execute("SELECT received_at,payload_json FROM blue_field_current WHERE system_id='sentry-ser5'").fetchone()
            self.assertEqual(normal.parsed(row[0]),now+.125)
            self.assertEqual(json.loads(row[1]),value)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM argus_normal_reports').fetchone()[0],0)

    def test_hmac_failure_does_not_poison_health_and_legacy_sentry_path_is_unchanged(self):
        for kind,end,sequence in [('boot_roster',40,1),('boot_roster',345,2),('recording',400,3)]:
            self.assertEqual(self.post(wrap(self.p,kind,end,sequence))[0],202)
        self.assertEqual(self.post(wrap(self.p,'recording',410,4),signature='forged')[0],401)
        with sqlite3.connect(self.module.DB_PATH) as db:
            self.assertEqual(normal.guard(db,normal.SYSTEM,self.policy,BOOT+411)[0],'healthy')
        sentry=copy.deepcopy(self.legacy.payload)
        sentry['observed_at']=normal.stamp(BOOT+412)
        self.assertEqual(self.post(sentry,system='sentry-ser5',now=BOOT+413)[0],202)


if __name__=='__main__':unittest.main()
