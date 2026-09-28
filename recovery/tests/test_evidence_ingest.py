import copy
import hashlib
import hmac
from pathlib import Path
import sqlite3
import tempfile
import unittest
from recovery.evidence_ingest import ingest, validate
from recovery.recording_evidence import canonical, stamp


class EvidenceIntakeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.db = Path(self.tmp.name) / 'evidence.sqlite3'
        self.key = b'x' * 32
        self.now = 1790610000
        self.policy = {'deployment_id': 'synthetic-deployment', 'inventory_version': 'synthetic-v1',
                       'disk_identity_digest': 'a'*64, 'max_completed_clip_age_seconds': 1200,
                       'report_fresh_seconds': 180, 'systems': {'sentry-ser5': {'cameras': [{'slot': i, 'agent_id': i} for i in range(1, 5)]}}}
        self.payload = {'system_id': 'sentry-ser5', 'deployment_id': 'synthetic-deployment', 'inventory_version': 'synthetic-v1',
                        'measurement_version': 1, 'inventory_matched': True, 'configuration_unchanged': True,
                        'observed_at': stamp(self.now-1), 'measurement_started_at': stamp(self.now-22),
                        'measurement_ended_at': stamp(self.now-2), 'measurement_seconds': 21,
                        'agent': {'process_alive': True, 'http_ok': True}, 'storage': {'mount_verified': True, 'baseline_confirmed': True,
                        'disk_identity_digest': 'a'*64, 'free_percent': 50, 'available_bytes': 500, 'total_bytes': 1000},
                        'cameras': [{'id': i, 'active': True, 'recording_enabled': True, 'recording_fresh': True, 'growing': True,
                        'playback_verified': True, 'growth_observed_at': stamp(self.now-2), 'playback_checked_at': stamp(self.now-8),
                        'completed_clip_at': stamp(self.now-30), 'growth_started_at': stamp(self.now-21), 'decoded_frames': [20,20,20],
                        'sample_seconds': 2, 'duration_seconds': 900, 'recording_started_at': stamp(self.now-930),
                        'clip_ref': 'b'*64, 'growth_bytes': 100, 'rollovers': 0, 'latest_recording_started_at': stamp(self.now-29)} for i in range(1,5)]}

    def send(self, payload):
        signature = hmac.new(self.key, canonical(payload).encode(), hashlib.sha256).hexdigest()
        return ingest({'payload':payload, 'signature':signature}, self.key, self.policy, self.db, self.now)

    def test_authenticated_complete_report_and_restart_replay_rejection(self):
        self.assertTrue(self.send(self.payload)['authenticated'])
        with self.assertRaises(ValueError): self.send(self.payload)
        older = copy.deepcopy(self.payload); older['observed_at'] = stamp(self.now-1.5)
        with self.assertRaises(ValueError): self.send(older)
        with sqlite3.connect(self.db) as db:
            self.assertEqual(db.execute('select count(*) from evidence_reports').fetchone()[0], 1)
            self.assertEqual(db.execute('select payload_json from blue_field_current').fetchone()[0], canonical(self.payload))

    def test_forged_signature_creates_no_ledger(self):
        with self.assertRaises(ValueError): ingest({'payload': self.payload, 'signature':'bad'}, self.key, self.policy, self.db, self.now)
        self.assertFalse(self.db.exists())

    def test_stale_future_unbound_incomplete_and_private_fields_rejected(self):
        variants = []
        for k,v in [('observed_at', stamp(self.now+1)), ('observed_at', stamp(self.now-61)), ('deployment_id','wrong'),
                    ('inventory_matched',False), ('configuration_unchanged',False), ('private','secret')]:
            p=copy.deepcopy(self.payload);p[k]=v;variants.append(p)
        p=copy.deepcopy(self.payload);p['cameras'].pop();variants.append(p)
        for k,v in [('growth_bytes',0),('decoded_frames',[0,0,0]),('playback_checked_at',stamp(self.now+1)),
                    ('completed_clip_at',stamp(self.now-1201)),('growing','true'),('name','private'),('duration_seconds',float('inf'))]:
            p=copy.deepcopy(self.payload);p['cameras'][0][k]=v;variants.append(p)
        for p in variants:
            with self.subTest(p=p):
                with self.assertRaises((ValueError, TypeError)): self.send(p)
        self.assertFalse(self.db.exists())


if __name__ == '__main__': unittest.main()
