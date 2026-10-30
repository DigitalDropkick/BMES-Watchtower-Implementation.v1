"""Actual loopback HTTP; synthetic cameras, credentials and evaluation times.

Exercises the source-derived installed HMAC handler with the exact staged patch,
normal relay serialization, SQLite transaction and deterministic field guard.
No SSH, production address, camera, provider or notification is contacted.
"""
import hashlib
import hmac
from http.server import ThreadingHTTPServer
import json
import uuid
import sqlite3
import threading
import unittest
import urllib.error
import urllib.request
from unittest import mock

from bridge.vendor import blue_field_evidence
from recovery import argus_normal_transport as transport
from recovery.isolated_observation import canonical
from recovery.staged import argus_normal_guard as normal
from recovery.tests import test_argus_normal_guard as fixture


class ArgusNormalHTTPTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixture.ArgusNormalReceiverTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        handler = type('LocalSyntheticHandler', (self.fixture.module.Handler,),
                       {'log_message': lambda *_: None})
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), handler)
        self.server.daemon_threads = True
        self.thread = threading.Thread(target=self.server.serve_forever,
                                       kwargs={'poll_interval': .01}, daemon=True)
        self.thread.start()
        self.addCleanup(self.close_server)
        self.url = 'http://127.0.0.1:' + str(self.server.server_port) + '/field/report'
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def close_server(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.assertFalse(self.thread.is_alive())

    def post(self, payload, now, *, forged=False):
        raw = canonical(payload)
        signature = ('0' * 64 if forged else
                     hmac.new(self.fixture.legacy.secret, raw, hashlib.sha256).hexdigest())
        parent = self

        class LocalEndpoint:
            def open(self, request, timeout):
                # Keep the production relay's fixed target assertion, redirecting
                # only this test's opener to its ephemeral local HTTP listener.
                parent.assertEqual(request.full_url, 'http://127.0.0.1:8792/field/report')
                local = urllib.request.Request(parent.url, data=request.data,
                    headers=dict(request.header_items()), method=request.get_method())
                return parent.opener.open(local, timeout=timeout)

        with mock.patch.object(blue_field_evidence, 'load_policy', return_value=self.fixture.policy), \
                mock.patch.object(normal.time, 'time', return_value=now), \
                mock.patch.object(transport, 'active', return_value=True), \
                mock.patch.object(transport, 'runtime'):
            try:
                receipt = transport.relay({'payload': payload, 'signature': signature},
                                          {}, opener=LocalEndpoint())
                return receipt["http_status"], receipt
            except urllib.error.HTTPError as error:
                with error:
                    return error.code, json.loads(error.read(4096))

    def test_actual_http_preflight_is_read_only_and_correlates_receiver_capability(self):
        request={'system_id':normal.SYSTEM,'contract':normal.PREFLIGHT_CONTRACT,'request_id':str(uuid.uuid4())}
        before=self.fixture.module.DB_PATH.read_bytes()
        status,receipt=self.post(request,fixture.BOOT+10)
        self.assertEqual(status,200);self.assertTrue(receipt['ready'])
        self.assertIsNone(receipt['state_ack'])
        self.assertEqual(receipt['request_id'],request['request_id'])
        self.assertEqual(before,self.fixture.module.DB_PATH.read_bytes())

    def health(self, now):
        with sqlite3.connect(self.fixture.module.DB_PATH) as db:
            return normal.guard(db, normal.SYSTEM, self.fixture.policy, now)

    def establish(self):
        for kind, end, sequence in [('boot_roster', 40, 1), ('boot_roster', 345, 2),
                                    ('recording', 400, 3)]:
            payload = fixture.wrap(self.fixture.p, kind, end, sequence)
            status, receipt = self.post(payload, fixture.BOOT + end + .125)
            self.assertEqual(status, 202)
            self.assertTrue(receipt['accepted'])
            self.assertEqual(receipt['report_sha256'], hashlib.sha256(canonical(payload)).hexdigest())

    def test_real_http_relay_and_sqlite_show_synthetic_fresh_stale_fresh_then_missing(self):
        self.establish()
        self.assertEqual(self.health(fixture.BOOT + 401)[0], 'healthy')
        self.assertEqual(self.health(fixture.BOOT + 581)[0], 'report_stale')
        resumed = fixture.wrap(self.fixture.p, 'recording', 620, 4)
        self.assertEqual(self.post(resumed, fixture.BOOT + 620.125)[0], 202)
        self.assertEqual(self.health(fixture.BOOT + 621)[0], 'healthy')
        missing = fixture.wrap(self.fixture.p, 'recording', 660, 5)
        missing['evidence']['devices'][0]['views'][0].update(
            growth_bytes=None, growth_measured=None, decode_verified=None,
            decoded_frames=None, media_observed_at=None)
        self.assertEqual(self.post(missing, fixture.BOOT + 660.125)[0], 202)
        self.assertEqual(self.health(fixture.BOOT + 661)[0], 'unknown')
        with sqlite3.connect(self.fixture.module.DB_PATH) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM blue_field_reports').fetchone()[0], 5)
            self.assertEqual(db.execute('SELECT count(*) FROM argus_normal_reports').fetchone()[0], 5)
        self.fixture.p['mode'] = 'disabled'
        self.assertEqual(self.post(fixture.wrap(self.fixture.p, 'recording', 700, 6),
                                   fixture.BOOT + 700.125)[0], 403)
        self.assertEqual(self.health(fixture.BOOT + 701)[0], 'unknown')

    def test_http_authentication_failure_preserves_state_and_replay_withdraws(self):
        self.establish()
        value = fixture.wrap(self.fixture.p, 'recording', 410, 4)
        self.assertEqual(self.post(value, fixture.BOOT + 410.125, forged=True)[0], 401)
        self.assertEqual(self.health(fixture.BOOT + 411)[0], 'healthy')
        self.assertEqual(self.post(fixture.wrap(self.fixture.p, 'recording', 400, 3),
                                   fixture.BOOT + 412)[0], 400)
        self.assertEqual(self.health(fixture.BOOT + 413)[0], 'unknown')
        with sqlite3.connect(self.fixture.module.DB_PATH) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM blue_field_reports').fetchone()[0], 3)

    def test_http_keeps_original_submicrosecond_times_and_rejects_future_value(self):
        observed = fixture.BOOT + 40.1234567
        received = observed + .1234567
        payload = fixture.wrap(self.fixture.p, 'boot_roster', observed - fixture.BOOT, 1)
        status, receipt = self.post(payload, received)
        self.assertEqual(status, 202)
        self.assertEqual(receipt['received_at_unix'], received)
        with sqlite3.connect(self.fixture.module.DB_PATH) as db:
            epochs = db.execute('SELECT observed_epoch,received_epoch FROM argus_normal_reports').fetchone()
            self.assertEqual(epochs, (observed, received))
        arrival = fixture.BOOT + 40.5
        future = arrival + 2**-22
        self.assertEqual(normal.stamp(arrival), normal.stamp(future))
        value = fixture.wrap(self.fixture.p, 'boot_roster', future - fixture.BOOT, 2)
        self.assertEqual(self.post(value, arrival)[0], 400)


if __name__ == '__main__':
    unittest.main()
