"""Synthetic receipt histories only. No SSH, collection, credentials or live claims."""
import contextlib
import copy
import hashlib
import io
import unittest
from unittest.mock import patch

from recovery.observation_acceptance import qualification
from recovery.recording_evidence import canonical, stamp
from recovery.deploy import observation_trial as trial
from test_repair_preparation import fixture

BASE = 1791549000.0


def row(number, offset, segment=0):
    p, v, _ = fixture(BASE + offset + 1)
    at = BASE + offset
    v.update(measurement_started_at=stamp(at-39), measurement_ended_at=stamp(at-.1),
             measurement_seconds=39)
    for c in v['cameras']:
        start = BASE - 20 if segment == 0 else BASE + 890
        c.update(growth_started_at=stamp(at-35), growth_observed_at=stamp(at-3),
                 latest_recording_started_at=stamp(start))
        c['media_sample'].update(clip_ref=hashlib.sha256(f'{c["id"]}:{segment}'.encode()).hexdigest(),
            recording_started_at=stamp(start), check_started_at=stamp(at-2), checked_at=stamp(at-1),
            sample_offset_seconds=1)
    r = {'collection_number': number, 'exit_code': 0, 'stop_reason': None,
         'result': {'delivered': True, 'payload': v, 'receipt': {
             'accepted': True, 'http_status': 202, 'report_id': 100+number,
             'observed_at': v['observed_at'], 'received_at': stamp(at+1)}}}
    resign(r)
    return r


def resign(r):
    digest = hashlib.sha256(canonical(r['result']['payload']).encode()).hexdigest()
    r['result']['digest'] = r['result']['receipt']['digest'] = digest


def history():
    return [row(n+1, n*75, int(n>=12)) for n in range(13)]


def evaluate(rows):
    p, _, _ = fixture(BASE)
    return qualification(rows, p, BASE-60, BASE+1740)


class SequenceTests(unittest.TestCase):
    def test_consecutive_sampled_range_has_exact_ids_rollovers_and_warnings(self):
        rows = history()
        rows[5]['result']['payload']['cameras'][3]['media_sample']['warnings']['timestamp'] = 2
        resign(rows[5])
        value = evaluate(rows)
        self.assertTrue(value['consecutive_sampled_qualification'])
        run = value['qualifying_ranges'][0]
        self.assertEqual(run['report_ids'], list(range(101,114)))
        self.assertEqual(run['span_seconds'], 900)
        self.assertEqual(run['rollover_cameras'], [1,2,3,4])
        self.assertEqual(value['reports'][5]['warnings'][4]['timestamp'],2)

    def test_review_unknown_between_green_endpoints_cannot_qualify(self):
        rows = history(); rows[1]['result']['payload']['cameras'][3]['media_sample'] = None; resign(rows[1])
        value = evaluate(rows)
        self.assertFalse(value['consecutive_sampled_qualification'])
        self.assertEqual(value['reports'][1]['states'][4], 'unknown')
        self.assertEqual(value['candidate_ranges'][-1]['report_ids'][0], 103)
        self.assertFalse(value['all_supplied_reports_positive'])

    def test_two_healthy_snapshots_cannot_replace_a_sequence(self):
        value = evaluate([history()[0], history()[-1]])
        self.assertFalse(value['consecutive_sampled_qualification'])
        self.assertTrue(value['correlated_reports_valid'])
        self.assertEqual(len(value['candidate_ranges']),2)

    def test_later_qualifying_range_does_not_erase_prior_unknown(self):
        rows=[row(1,0),row(2,75)];rows[1]['result']['payload']['cameras'][3]['media_sample']=None;resign(rows[1])
        rows += [row(n+3, 150+n*75, int(n>=10)) for n in range(13)]
        value=evaluate(rows)
        self.assertTrue(value['consecutive_sampled_qualification'])
        self.assertEqual(value['qualifying_ranges'][0]['report_ids'],list(range(103,116)))
        self.assertEqual(value['reports'][1]['states'][4],'unknown')
        self.assertFalse(value['all_supplied_reports_positive'])

    def test_genuine_stopped_report_is_retained_and_breaks_range(self):
        rows=history();c=rows[6]['result']['payload']['cameras'][3]
        c.update(growth_bytes=0,growing=False,recording_now=False,recording_fresh=False);resign(rows[6])
        value=evaluate(rows)
        self.assertEqual(value['reports'][6]['states'][4],'stopped')
        self.assertTrue(value['correlated_reports_valid'])
        self.assertFalse(value['consecutive_sampled_qualification'])

    def test_missing_collection_even_within_freshness_breaks_range(self):
        rows=history();del rows[6]
        value=evaluate(rows)
        self.assertFalse(value['consecutive_sampled_qualification'])
        self.assertIn('gap_or_overlapping_measurement',value['reports'][6]['break_reasons'])

    def test_freshness_gap_breaks_even_without_an_explicit_unknown(self):
        rows=history();rows[6]=row(7,700)
        value=evaluate(rows)
        self.assertFalse(value['consecutive_sampled_qualification'])

    def test_duplicate_and_out_of_order_reports_are_not_sorted_or_deduplicated(self):
        for variant in ('duplicate','reverse'):
            rows=history()
            if variant=='duplicate':rows.insert(6,copy.deepcopy(rows[5]))
            else:rows[5],rows[6]=rows[6],rows[5]
            with self.subTest(variant=variant):
                value=evaluate(rows)
                self.assertFalse(value['consecutive_sampled_qualification'])
                self.assertFalse(value['correlated_reports_valid'])
                self.assertEqual(len(value['reports']),len(rows))

    def test_stale_future_malformed_unbound_and_late_receipts_break_range(self):
        changes=[('cycle_id','other'),('inventory_version','other'),('deployment_id','other'),
                 ('system_id','other'),('measurement_version',2)]
        for field,bad in changes:
            rows=history();rows[6]['result']['payload'][field]=bad;resign(rows[6])
            with self.subTest(field=field):self.assertFalse(evaluate(rows)['consecutive_sampled_qualification'])
        for variant in ('stale','future','late','disk','missing-camera','malformed','digest','not-accepted','missing-ordinal'):
            rows=history();r=rows[6];v=r['result']['payload'];receipt=r['result']['receipt']
            if variant=='stale':receipt['received_at']=stamp(BASE+450+181)
            elif variant=='future':receipt['received_at']=stamp(BASE+449)
            elif variant=='late':receipt['received_at']=stamp(BASE+1740)
            elif variant=='disk':v['storage']['disk_identity_digest']='f'*64;resign(r)
            elif variant=='missing-camera':v['cameras'].pop();resign(r)
            elif variant=='malformed':del v['cameras'][0]['growth_bytes'];resign(r)
            elif variant=='digest':receipt['digest']='0'*64
            elif variant=='not-accepted':receipt['http_status']=403
            else:del r['collection_number']
            with self.subTest(variant=variant):
                value=evaluate(rows)
                self.assertFalse(value['correlated_reports_valid'])
                self.assertFalse(value['consecutive_sampled_qualification'])

    def test_growth_with_an_older_playable_sample_is_not_rollover_proof(self):
        rows=history();last=rows[-1]['result']['payload']
        for c in last['cameras']:
            c['media_sample']['recording_started_at']=stamp(BASE-20)
        resign(rows[-1]);value=evaluate(rows)
        self.assertFalse(value['consecutive_sampled_qualification'])
        self.assertEqual(value['last_report_qualification_states'],{i:'unknown' for i in range(1,5)})
        self.assertEqual(value['last_report_normal_states_at_arrival'],{i:'recording' for i in range(1,5)})

    def test_changed_ref_without_new_recording_time_is_not_rollover(self):
        rows=history()
        for c in rows[-1]['result']['payload']['cameras']:
            c['media_sample']['recording_started_at']=c['latest_recording_started_at']=stamp(BASE-20)
        resign(rows[-1]);value=evaluate(rows)
        self.assertFalse(value['consecutive_sampled_qualification'])
        self.assertEqual(value['per_camera_rollover_observations'],[])

    def test_same_ref_cannot_be_retimed_to_new_media(self):
        rows=history()
        for old,new in zip(rows[0]['result']['payload']['cameras'],rows[-1]['result']['payload']['cameras']):
            new['media_sample']['clip_ref']=old['media_sample']['clip_ref']
        resign(rows[-1]);self.assertFalse(evaluate(rows)['consecutive_sampled_qualification'])

    def test_two_different_old_segments_are_not_a_new_rollover(self):
        rows=history()
        for c in rows[-1]['result']['payload']['cameras']:
            c['media_sample']['recording_started_at']=c['latest_recording_started_at']=stamp(BASE-10)
        resign(rows[-1]);value=evaluate(rows)
        self.assertFalse(value['consecutive_sampled_qualification'])
        self.assertEqual(value['per_camera_rollover_observations'],[])

    def test_fresh_receipt_at_absolute_deadline_cannot_complete_range(self):
        p,_,_=fixture(BASE)
        rows=history()  # Final payload is fresh, but receipt arrives at the cutoff.
        value=qualification(rows,p,BASE-60,BASE+901)
        self.assertFalse(value['consecutive_sampled_qualification'])
        self.assertFalse(value['reports'][-1]['valid_correlation'])
        self.assertEqual(value['candidate_ranges'][0]['report_ids'],list(range(101,113)))

    def test_empty_missing_disabled_and_outside_window_do_not_qualify(self):
        self.assertFalse(evaluate([])['consecutive_sampled_qualification'])
        self.assertFalse(evaluate([{}])['consecutive_sampled_qualification'])
        p,_,_=fixture(BASE);p['mode']='disabled'
        self.assertFalse(qualification(history(),p,BASE-60,BASE+1740)['consecutive_sampled_qualification'])
        with self.assertRaises(ValueError):qualification([],p,BASE-60,BASE+1741)
        self.assertFalse(qualification(history(),p,BASE+1,BASE+1700)['consecutive_sampled_qualification'])

    def test_per_camera_rollovers_do_not_equal_all_camera_qualification(self):
        rows=history();rows[-1]['result']['payload']['cameras'][3]['media_sample']=None;resign(rows[-1])
        value=evaluate(rows)
        self.assertEqual({e['camera'] for e in value['per_camera_rollover_observations']},{1,2,3})
        self.assertFalse(value['consecutive_sampled_qualification'])


class CoordinatorSequenceTests(unittest.TestCase):
    def test_green_before_and_after_pause_cannot_hide_unknown_in_history(self):
        rows=history()
        rows[1]['result']['payload']['cameras'][3]['media_sample']=None;resign(rows[1])
        rows += [row(n, (n-1)*75, 1) for n in range(14,19)]
        # Keep the range after the unknown too short for 900s by breaking it again.
        rows[10]['result']['payload']['cameras'][3]['media_sample']=None;resign(rows[10])
        p,_,_=fixture(BASE);p.update(system_id='sentry-ser5',deployment_id=trial.op.WINDOW_ID,cycle_id=trial.op.BINDING['cycle_id'])
        for r in rows:r['result']['payload'].update(deployment_id=p['deployment_id'],cycle_id=p['cycle_id']);resign(r)
        saved={};counter=iter(rows)
        def collect(*_):return copy.deepcopy(next(counter)),{}
        def checks(label,expected,*_):
            return {'checks':[{'check_key':k,'status':v} for k,v in expected.items()],
                    'report':{'id':117,'age_seconds':191}}
        output=io.StringIO()
        with patch.object(trial,'start',return_value=({},dict(start_epoch=BASE-60,deadline_epoch=BASE+1740))), \
             patch.object(trial,'collection',side_effect=collect),patch.object(trial,'wait_until'), \
             patch.object(trial,'wait_checks',side_effect=checks),patch.object(trial.op,'remote',side_effect=[p,{'synthetic':True}]), \
             patch.object(trial.op,'save',side_effect=lambda k,v:saved.update({k:v})), \
             patch.object(trial.P,'read_text',return_value='synthetic helper never executed'), \
             patch.object(trial.time,'time',return_value=BASE+1276),contextlib.redirect_stdout(output):
            trial.run()
        value=saved['ACCEPTANCE']
        self.assertEqual(value['recording_result'],'PARTIAL')
        self.assertFalse(value['pre_pause_qualification']['consecutive_sampled_qualification'])
        self.assertTrue(all(v=='PASS' for v in value['fresh_checks'].values()))
        self.assertTrue(all(v=='PASS' for v in value['resumed_checks'].values()))
        self.assertNotIn('full_positive_sequence',value);self.assertNotIn('all_four_rollover',value)
        self.assertNotIn('ACCEPTANCE COMPLETE',output.getvalue())
        self.assertIn('recording result PARTIAL',output.getvalue())
        self.assertEqual(value['reports'],18)
