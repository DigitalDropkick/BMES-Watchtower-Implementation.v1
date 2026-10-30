"""Finite, local normal-path demo. Every camera and evaluation time is synthetic.

Real loopback HTTP/HMAC, source-derived receiver plus exact staged patch, SQLite
transactions and the actual field-guard hook. No host/SSH/model/notifier access.
The generated viewer is a static record of executed outcomes, not a live console.
"""
import argparse
import datetime as dt
import hashlib
import hmac
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import threading
import time
import types
import urllib.error
import urllib.request
import uuid
from unittest.mock import patch

from bridge.vendor import blue_field_evidence
from recovery import boot_inventory as core
from recovery import argus_normal_transport as transport
from recovery.isolated_observation import canonical
from recovery.staged import argus_normal_guard as normal
from recovery.tests.test_boot_inventory import BOOT, envelope, opaque
from recovery.tests.test_boot_inventory_capture import roster
from recovery.tests.test_argus_normal_guard import policy as fixture_policy


ROOT = Path(__file__).resolve().parents[1]
MARKER = 'BMES_SYNTHETIC_NORMAL_DEMO_V1'
FILES = {'DEMO-ONLY', 'OBSERVATION_DISABLED', 'normal-demo.sqlite3', 'receiver-method.py',
    'guard-method.py', 'receiver-method.py.orig', 'guard-method.py.orig',
    'result.json', 'index.html', 'policy-disabled.json'}
SOURCE_FILES = ('recovery/argus_normal_demo.py', 'recovery/staged/argus_normal_guard.py',
    'recovery/staged/argus-normal-receiver.patch', 'recovery/staged/argus-normal-field-guard.patch',
    'recovery/boot_inventory.py', 'recovery/boot_inventory_capture.py',
    'recovery/argus_normal_transport.py',
    'recovery/tests/fixtures/legacy_receiver.py', 'recovery/tests/fixtures/argus_normal_receiver_method.txt',
    'recovery/tests/fixtures/argus_normal_guard_method.txt', 'recovery/tests/test_boot_inventory.py',
    'recovery/tests/test_boot_inventory_capture.py', 'recovery/tests/test_argus_normal_guard.py')


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def write(path, value):
    with path.open('x', encoding='utf-8') as output:
        output.write(value)
    path.chmod(0o600)


def patched_source(root, name, fixture, patch_name, prefix=''):
    target = root / name
    write(target, prefix + (ROOT / 'recovery/tests/fixtures' / fixture).read_text())
    result = subprocess.run(['/usr/bin/patch', '--batch', '--fuzz=0', '--no-backup-if-mismatch', str(target),
        str(ROOT / 'recovery/staged' / patch_name)], capture_output=True, timeout=5)
    require(result.returncode == 0, 'reviewed_source_patch_did_not_apply')
    return target.read_text()


def synthetic_wrapper(policy, kind, end, sequence):
    report = (roster(policy, end=end, sequence=sequence, count=5, dual=True)['report']
              if kind == 'boot_roster' else
              envelope(policy, end=end, sequence=sequence, count=5, double_view=True)['report'])
    return {'system_id': normal.SYSTEM, 'contract': normal.CONTRACT, 'kind': kind,
        'observed_at': normal.stamp(report['observed_at']),
        'recorder_instance_sha256': opaque('recorder-instance'), 'evidence': report}


class LocalServer(ThreadingHTTPServer):
    daemon_threads = True

    def get_request(self):
        connection, address = super().get_request()
        connection.settimeout(3)
        return connection, address


class Demo:
    def __init__(self, root):
        self.root = root
        self.p = fixture_policy(root)
        self.p.update(observation_deployment_id=str(uuid.uuid4()),
                      operational_state_changed_at='2026-01-01T00:00:00.000000+00:00')
        self.policy = {normal.SECTION: self.p}
        self.events = []
        self.secret = b'synthetic-demo-only-public-fixture-not-a-production-key'
        self.server = self.thread = None
        self.module = types.ModuleType('bmes_synthetic_normal_receiver')
        source = (ROOT / 'recovery/tests/fixtures/legacy_receiver.py').read_text()
        exec(compile(source, '<source-derived-receiver-fixture>', 'exec'), self.module.__dict__)
        self.module.DB_PATH = root / 'normal-demo.sqlite3'
        self.module.SECRETS = root / 'synthetic-auth'
        self.module.SECRETS.mkdir(mode=0o700)
        write(self.module.SECRETS / normal.SYSTEM, self.secret.decode())
        self.module.initialize()
        self.module.DB_PATH.chmod(0o600)
        receiver = patched_source(root, 'receiver-method.py', 'argus_normal_receiver_method.txt',
                                  'argus-normal-receiver.patch', 'class Patched:\n')
        exec(compile(receiver, '<exact-staged-receiver-patch>', 'exec'), self.module.__dict__)
        self.module.Handler.do_POST = self.module.Patched.do_POST
        guard = patched_source(root, 'guard-method.py', 'argus_normal_guard_method.txt',
                               'argus-normal-field-guard.patch')
        namespace = {}
        exec(compile(guard, '<exact-staged-guard-patch>', 'exec'), namespace)
        self.guard = namespace['evaluate_system']
        with sqlite3.connect(self.module.DB_PATH) as db:
            db.executescript('CREATE TABLE operational_state(scope,state,changed_at);'
                             'CREATE TABLE blue_confirmations(system_name,confirmer_id);'
                             'CREATE TABLE blue_readiness_checks(system_name,check_id,status);')
            db.execute('INSERT INTO operational_state VALUES (?,?,?)',
                       ('blue_moon:argus-ser5', 'DEPLOYED', self.p['operational_state_changed_at']))
            db.execute('INSERT INTO blue_confirmations VALUES (?,?)', ('argus-ser5', 'synthetic-human-record'))
            db.execute('INSERT INTO blue_readiness_checks VALUES (?,?,?)', ('argus-ser5', 'human-demo-only', 'PENDING'))
            normal.initialize(db)
        self.preserved = self.human_rows()
        sample = synthetic_wrapper(self.p, 'boot_roster', 40, 1)['evidence']
        self.slots = {v['view_id']: v['slot'] for v in sample['configured_views']}

    def human_rows(self):
        with sqlite3.connect(self.module.DB_PATH) as db:
            return {table: db.execute('SELECT * FROM ' + table).fetchall()
                    for table in ('operational_state', 'blue_confirmations', 'blue_readiness_checks')}

    def open(self):
        handler = type('QuietSyntheticHandler', (self.module.Handler,), {'log_message': lambda *_: None})
        self.server = LocalServer(('127.0.0.1', 0), handler)
        self.thread = threading.Thread(target=self.server.serve_forever,
                                       kwargs={'poll_interval': .01}, daemon=True)
        self.thread.start()
        self.url = 'http://127.0.0.1:' + str(self.server.server_port) + '/field/report'
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def close(self):
        # Observation is disabled before removing this demo's public fake key.
        self.p.update(mode='disabled', approval=False)
        marker = self.root / 'OBSERVATION_DISABLED'
        if not marker.exists():
            write(marker, 'Synthetic demo completed; no production capability.\n')
        try:
            if self.server:
                self.server.shutdown()
                self.server.server_close()
                self.thread.join(timeout=4)
                require(not self.thread.is_alive() and self.server.fileno() == -1, 'demo_listener_did_not_close')
        finally:
            auth = self.module.SECRETS / normal.SYSTEM
            if auth.exists():
                auth.unlink()
            if self.module.SECRETS.exists():
                self.module.SECRETS.rmdir()
        return {'observation_disabled': marker.is_file(), 'mode': self.p['mode'],
            'synthetic_key_removed': not self.module.SECRETS.exists(),
            'listener_closed': self.server is None or self.server.fileno() == -1,
            'background_processes_started': 0, 'production_hosts_contacted': False}

    def post(self, payload, now, forged=False):
        body = canonical(payload)
        signature = ('0' * 64 if forged else hmac.new(self.secret, body, hashlib.sha256).hexdigest())
        request = urllib.request.Request(self.url, data=body, method='POST', headers={
            'X-DDK-System': normal.SYSTEM, 'X-DDK-Signature': signature, 'Content-Type': 'application/json'})
        with patch.object(blue_field_evidence, 'load_policy', return_value=self.policy), \
             patch.object(normal.time, 'time', return_value=now):
            try:
                with self.opener.open(request, timeout=4) as response:
                    status, raw = response.status, response.read(65537)
            except urllib.error.HTTPError as response:
                with response:
                    status, raw = response.code, response.read(65537)
        require(len(raw) <= 65536, 'demo_receiver_response_limit')
        receipt = json.loads(raw)
        if status in (200, 202):
            receipt = transport.checked_receipt(payload, receipt, status)
        if status == 202:
            require(receipt['accepted'] is True and receipt['report_sha256'] == core.digest(payload),
                    'demo_receipt_digest_mismatch')
            require(receipt['received_at_unix'] == now, 'demo_receipt_precision_changed')
            with sqlite3.connect(self.module.DB_PATH) as db:
                row = db.execute('SELECT id,digest,observed_epoch,received_epoch,payload_json '
                    'FROM argus_normal_reports WHERE digest=?', (receipt['report_sha256'],)).fetchone()
                state = normal._row(db)
                expected = normal.state_ack(json.loads(state['state_json']), state['roster_boot_id'])
                normal_count = db.execute('SELECT count(*) FROM blue_field_reports').fetchone()[0]
                argus_count = db.execute('SELECT count(*) FROM argus_normal_reports').fetchone()[0]
            require(row and json.loads(row[4]) == payload and row[2] == payload['evidence']['observed_at']
                    and row[3] == now and receipt['state_ack'] == expected and normal_count == argus_count,
                    'demo_committed_receipt_or_atomicity_mismatch')
            receipt = {**receipt, 'normal_report_id': row[0], 'original_numeric_timestamps_preserved': True}
        return status, receipt

    def inspect(self, name, now, expected, *, receipt=None, http_status=None, note=''):
        with sqlite3.connect(self.module.DB_PATH) as db, patch.object(normal.time, 'time', return_value=now):
            outcome = self.guard(db, normal.SYSTEM, self.policy)
            row = normal._row(db)
            state = json.loads(row['state_json']) if row else None
        require(outcome[0] == expected, 'demo_unexpected_' + name + '_guard_result')
        current = outcome[3].get('evidence', {})
        views = [{'slot': self.slots.get(view), 'view_id': view, **measurement}
                 for view, measurement in current.get('current_view_measurements', {}).items()]
        event = {'name': name, 'simulated_seconds_after_boot': now - BOOT,
            'field_state': outcome[0], 'reason': current.get('reason'), 'note': note,
            'baseline_established': bool(state and state['baseline'] is not None),
            'qualification_due_seconds': state['qualification_due_at'] - BOOT if state else None,
            'last_sequence': state['last_sequence'] if state else None,
            'expected_devices': len(state['baseline']) if state and state['baseline'] else None,
            'expected_views': sum(map(len, state['baseline'].values())) if state and state['baseline'] else None,
            'views': sorted(views, key=lambda value: value['slot'] or 0),
            'http_status': http_status, 'receipt': receipt}
        if expected in ('unknown', 'report_stale'):
            require(not any(v['status'] == 'sampled_recording' for v in views)
                    if name in ('stale', 'invalid', 'disabled') else True, 'expired_or_invalid_sample_retained')
        if expected == 'healthy':
            require(len(views) == 6 and all(v['status'] == 'sampled_recording' for v in views),
                    'demo_incomplete_healthy_view_set')
        self.events.append(event)
        return event

    def send_step(self, name, kind, end, sequence, expected, *, modify=None, status_expected=202, note=''):
        payload = synthetic_wrapper(self.p, kind, end, sequence)
        if modify:
            modify(payload)
        status, receipt = self.post(payload, BOOT + end + .125)
        require(status == status_expected, 'demo_unexpected_' + name + '_http_status')
        return self.inspect(name, BOOT + end + 1, expected, receipt=receipt, http_status=status, note=note)

    def walkthrough(self):
        self.open()
        preflight = {'system_id': normal.SYSTEM, 'contract': normal.PREFLIGHT_CONTRACT,
                     'request_id': str(uuid.uuid4())}
        before = hashlib.sha256(self.module.DB_PATH.read_bytes()).hexdigest()
        status, capability = self.post(preflight, BOOT + 10.125)
        require(status == 200 and capability['ready'] is True and capability['state_ack'] is None
                and capability['request_id'] == preflight['request_id']
                and before == hashlib.sha256(self.module.DB_PATH.read_bytes()).hexdigest(),
                'demo_authenticated_preflight_not_read_only')
        self.inspect('preflight', BOOT + 11, 'no_report', http_status=status, receipt=capability,
                     note='Actual local authenticated receiver capability; no report or boot state created.')
        first = self.send_step('boot-roster', 'boot_roster', 40, 1, 'unknown',
                              note='Synthetic source presence admitted; recording remains unproved.')
        early = self.send_step('before-gate', 'boot_roster', 339, 2, 'unknown',
                              note='Still before the immutable first receipt +300s gate.')
        require(not early['baseline_established'] and first['qualification_due_seconds'] == early['qualification_due_seconds'],
                'demo_qualification_gate_reset_or_bypassed')
        qualified = self.send_step('five-minute-gate', 'boot_roster', 345, 3, 'unknown',
                         note='The same five synthetic devices/six views are frozen; no recording proof yet.')
        require(qualified['baseline_established'] and qualified['expected_devices'] == 5
                and qualified['expected_views'] == 6, 'demo_cohort_did_not_freeze')
        self.send_step('fresh', 'recording', 400, 4, 'healthy',
                       note='Synthetic growth and playable evidence qualify all six view measurements.')
        forged = synthetic_wrapper(self.p, 'recording', 430, 5)
        status, receipt = self.post(forged, BOOT + 430.125, forged=True)
        require(status == 401, 'demo_invalid_hmac_not_rejected')
        self.inspect('invalid-signature', BOOT + 431, 'healthy', http_status=status, receipt=receipt,
                     note='An unauthenticated request is rejected; it cannot overwrite valid evidence.')
        self.inspect('stale', BOOT + 581.125, 'report_stale',
                     note='No report sent. Simulated clock advances181.125s beyond the accepted observation; all confidence is withdrawn.')
        self.send_step('fresh-again', 'recording', 620, 5, 'healthy',
                       note='A new valid authenticated report restores sampled confidence.')
        def missing(payload):
            payload['evidence']['devices'][0]['views'][0].update(growth_bytes=None, growth_measured=None,
                decode_verified=None, decoded_frames=None, media_observed_at=None)
        lost = self.send_step('missing', 'recording', 660, 6, 'unknown', modify=missing,
                             note='One missing measurement remains unknown; the five-device/six-view baseline is retained.')
        require(lost['expected_devices'] == 5 and lost['expected_views'] == 6
                and any(v['status'] == 'unknown' for v in lost['views']), 'demo_missing_view_hidden')
        self.send_step('invalid', 'recording', 700, 7, 'unknown', status_expected=400,
            modify=lambda value: value['evidence'].update(storage_sha256='f' * 64),
            note='Authenticated wrong storage binding is rejected and withdraws confidence.')
        self.p['mode'] = 'disabled'
        self.send_step('disabled', 'recording', 740, 8, 'unknown', status_expected=403,
                       note='The local observation policy is disabled; intake rejects further reports.')
        require(self.human_rows() == self.preserved, 'demo_human_or_operational_rows_changed')
        with sqlite3.connect(self.module.DB_PATH) as db:
            require(db.execute('PRAGMA integrity_check').fetchone()[0] == 'ok', 'demo_database_integrity_failure')
            require(db.execute('SELECT count(*) FROM argus_normal_reports').fetchone()[0] == 6,
                    'demo_unexpected_accepted_report_count')
        return capability


def render(result):
    # Embedded data is synthetic and escapes '<' so it cannot close the script.
    encoded = json.dumps(result, ensure_ascii=True, allow_nan=False).replace('<', '\\u003c')
    return VIEWER.replace('__RESULT__', encoded)


def source_revision(declared=None):
    require(declared is None or re.fullmatch('[0-9a-f]{40}', declared), 'invalid_declared_source_commit')
    try:
        command = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=ROOT,
            capture_output=True, text=True, timeout=3)
        actual = command.stdout.strip() if command.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        actual = None
    require(actual is None or re.fullmatch('[0-9a-f]{40}', actual), 'invalid_checkout_source_commit')
    require(not (actual and declared) or actual == declared, 'declared_source_commit_disagrees_with_checkout')
    return {'source_commit': actual or declared,
            'source_revision_origin': 'git_checkout' if actual else 'declared_archive' if declared else 'archive_commit_unavailable'}


def run(output, declared_commit=None):
    root = Path(output).absolute()
    require(not root.exists() and not root.is_symlink(), 'demo_output_must_be_new')
    revision = source_revision(declared_commit)
    root.mkdir(mode=0o700, parents=False)
    write(root / 'DEMO-ONLY', MARKER + '\n')
    started = time.monotonic()
    demo, error = None, None
    result = {'schema_version': 1, 'outcome': 'FAIL', 'synthetic_inputs_and_clocks': True,
        'proof_scope': 'Real local HTTP/HMAC/SQLite and staged guard code; synthetic cameras, boot and evaluation time.',
        'not_proved': ['production integration', 'real startup capture', 'recording continuity', 'repair', 'notification delivery'],
        'source_sha256': {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in SOURCE_FILES},
        **revision, 'events': []}
    try:
        demo = Demo(root)
        demo.walkthrough()
        result.update(outcome='PASS', events=demo.events, human_and_operational_records_unchanged=True,
                      accepted_report_count=6)
    except BaseException as failure:
        error = failure
        result.update(failure_type=type(failure).__name__, events=demo.events if demo else [])
        if isinstance(failure, ValueError) and re.fullmatch('(demo|reviewed_source)_[a-z0-9_]+', str(failure)):
            result['failure_code'] = str(failure)
    finally:
        try:
            if demo:
                result['cleanup'] = demo.close()
                write(root / 'policy-disabled.json', json.dumps(demo.policy, indent=2, sort_keys=True) + '\n')
            else:
                write(root / 'OBSERVATION_DISABLED', 'Initialization did not complete.\n')
                # Only this exact public synthetic key may be removed here.
                key = root / 'synthetic-auth' / normal.SYSTEM
                if key.is_file() and not key.is_symlink():
                    key.unlink()
                    key.parent.rmdir()
                result['cleanup'] = {'observation_disabled': True, 'listener_closed': True,
                                     'synthetic_key_removed': not key.exists()}
        except BaseException as cleanup_error:
            result.update(outcome='FAIL', cleanup_failure_type=type(cleanup_error).__name__)
            error = cleanup_error
        result['actual_elapsed_seconds'] = time.monotonic() - started
        result['finished_at_utc'] = dt.datetime.now(dt.timezone.utc).isoformat()
        write(root / 'result.json', json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + '\n')
        write(root / 'index.html', render(result))
    if error:
        raise RuntimeError('demo_failed_see_retained_result') from None
    return result


def cleanup(output):
    root = Path(output).absolute()
    require(root.is_dir() and not root.is_symlink() and root.stat().st_uid == os.getuid(), 'not_owned_demo_directory')
    require((root / 'DEMO-ONLY').read_text() == MARKER + '\n', 'not_a_demo_directory')
    entries = list(root.iterdir())
    require(all(p.name in FILES and p.is_file() and not p.is_symlink() for p in entries),
            'unexpected_file_preserved_no_cleanup')
    for path in entries:
        path.unlink()
    root.rmdir()


VIEWER = '''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>BMES · Local observation walkthrough</title>
<style>*{box-sizing:border-box}body{margin:0;background:#f3f5f7;color:#17293b;font:16px/1.5 system-ui,sans-serif}main{max-width:1060px;margin:auto;padding:40px 24px}.eyebrow{color:#496878;font-weight:700;letter-spacing:.12em;font-size:12px}h1{font-size:36px;line-height:1.15;margin:12px 0}h2{font-size:22px;margin:0 0 12px}.warning{background:#fff0ce;border-left:4px solid #ba7e14;padding:16px;margin:24px 0}.cards{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}.card,section{background:white;border:1px solid #dce3e8;border-radius:10px;padding:20px;margin:0 0 16px}.card strong{font-size:23px;display:block}.muted{color:#617586}nav{display:flex;flex-wrap:wrap;gap:7px;margin-bottom:22px}button{border:1px solid #b4c2ce;background:white;padding:8px 11px;border-radius:6px;cursor:pointer;font:inherit;font-size:13px}button[aria-current=true]{background:#17293b;color:white;border-color:#17293b}.state{font-weight:700;color:#155c44}.state.unknown,.state.report_stale{color:#82530e}table{border-collapse:collapse;width:100%;font-size:14px}th,td{padding:10px 7px;text-align:left;border-bottom:1px solid #e4eaee}code{font-size:12px;overflow-wrap:anywhere}pre{overflow:auto;max-height:350px;background:#f5f7f9;padding:12px;font-size:12px}details{margin:18px 0}a{color:#176882}.row{display:flex;justify-content:space-between;gap:20px}@media(max-width:650px){.cards{grid-template-columns:1fr}.row{display:block}main{padding:24px 16px}h1{font-size:29px}table{font-size:12px}}</style>
<main><div class="eyebrow">BMES / NORMAL REPORTING PATH</div><h1>Watch evidence arrive,<br>expire and return.</h1>
<p class="muted">A saved walkthrough of the real receiver and deterministic guard, executed locally.</p>
<div class="warning"><strong>Synthetic cameras and simulated time.</strong> HTTP, HMAC authentication, SQLite and guard evaluation ran for real on localhost. This is not production recording, startup, recovery or notification proof.</div>
<div class="cards"><div class="card">Executed checks<strong id="overall"></strong></div><div class="card">Accepted local reports<strong id="accepted"></strong></div><div class="card">Final state<strong id="closed"></strong></div></div>
<section><h2>Walk through the evidence</h2><p class="muted">Choose an executed step. The five-minute gate and stale interval use a simulated clock; the demo does not wait or change the system clock.</p><nav id="steps" aria-label="Executed steps"></nav>
<div class="row"><h2 id="step"></h2><strong id="state" class="state"></strong></div><p id="note"></p><p class="muted" id="timing"></p>
<table><thead><tr><th>Synthetic view</th><th>Recording evidence</th><th>Growth bytes</th><th>Decoded frames</th></tr></thead><tbody id="views"></tbody></table>
<details><summary>Inspect this step’s receipt and measured outcome</summary><pre id="detail"></pre></details></section>
<section><h2>What this demonstrates</h2><p id="proof-note"></p><p id="cleanup-note"></p><details><summary>Source revisions, hashes and cleanup evidence</summary><pre id="provenance"></pre></details></section>
<p class="muted">The SQLite database and <a href="result.json">result.json</a> beside this file contain the full synthetic audit. All source timestamps below are labeled as simulated.</p></main>
<script id="result" type="application/json">__RESULT__</script><script>
const r=JSON.parse(document.getElementById('result').textContent);const el=id=>document.getElementById(id);
el('overall').textContent=r.outcome;el('accepted').textContent=r.accepted_report_count??'incomplete';el('closed').textContent=r.cleanup?.listener_closed&&r.cleanup?.observation_disabled?'Disabled · closed':'CHECK CLEANUP';
el('proof-note').textContent=r.outcome==='PASS'?'Authenticated reports commit together with their evaluated state. Fresh complete evidence produces sampled confidence. Stale, missing or rejected evidence loses confidence. Neither the frozen cohort nor synthetic human records are rewritten to manufacture success.':'This run did not complete every check. Inspect the retained failure and executed steps below; no unperformed acceptance check is claimed.';
el('cleanup-note').textContent=r.cleanup?.listener_closed&&r.cleanup?.observation_disabled&&r.cleanup?.synthetic_key_removed?'No process remains running. The listener closed, local observation is disabled, and its public fake signing key was removed. Reloading this file only reads saved results.':'Cleanup is not fully verified. Review the exact cleanup/failure fields before assuming the local listener or fake key is gone. Reloading this file only reads saved results.';
const buttons=[];r.events.forEach((event,i)=>{const b=document.createElement('button');b.textContent=event.name.replaceAll('-',' ');b.onclick=()=>show(i);el('steps').append(b);buttons.push(b)});
function show(i){const e=r.events[i];buttons.forEach((b,j)=>b.setAttribute('aria-current',String(i===j)));el('step').textContent=e.name.replaceAll('-',' ');el('state').textContent=e.field_state;el('state').className='state '+e.field_state;el('note').textContent=e.note;el('timing').textContent='Simulated boot +'+e.simulated_seconds_after_boot+'s · immutable gate +'+(e.qualification_due_seconds??'not created')+'s · expected '+(e.expected_devices??'not frozen')+' devices / '+(e.expected_views??'not frozen')+' views';el('views').replaceChildren();e.views.forEach(v=>{const tr=document.createElement('tr');[v.slot??'opaque',v.status,v.growth_bytes??'unknown',v.decoded_frames??'unknown'].forEach(value=>{const td=document.createElement('td');td.textContent=String(value);tr.append(td)});el('views').append(tr)});if(!e.views.length){const tr=document.createElement('tr'),td=document.createElement('td');td.colSpan=4;td.textContent='No recording measurements yet.';tr.append(td);el('views').append(tr)}el('detail').textContent=JSON.stringify(e,null,2)}
el('provenance').textContent=JSON.stringify({source_commit:r.source_commit,source_sha256:r.source_sha256,cleanup:r.cleanup,actual_elapsed_seconds:r.actual_elapsed_seconds,not_proved:r.not_proved},null,2);if(r.events.length)show(Math.min(4,r.events.length-1));
</script></html>'''


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, help='New directory; refuses to reuse any existing result.')
    parser.add_argument('--source-commit', help='Optional40-hex archive revision; Git checkout must agree when present.')
    parser.add_argument('--cleanup', type=Path, help='Delete only a verified finished demo directory; no processes killed.')
    args = parser.parse_args(argv)
    require(not (args.output and args.cleanup), 'choose_run_or_cleanup')
    if args.cleanup:
        cleanup(args.cleanup)
        print('Removed only the verified local demo artifacts.')
        return 0
    output = args.output or Path.cwd() / ('bmes-normal-demo-' + uuid.uuid4().hex[:12])
    result = run(output, args.source_commit)
    print('PASS: synthetic normal-path demo; listener closed and observation disabled.')
    print('Viewer: ' + str(output.absolute() / 'index.html'))
    print('Audit: ' + str(output.absolute() / 'result.json'))
    return 0 if result['outcome'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
