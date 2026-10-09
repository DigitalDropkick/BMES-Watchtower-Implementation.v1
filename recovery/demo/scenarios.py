"""Repeatable synthetic scenarios through real BMES logic; all effects stay local."""
import datetime as dt
import json
from pathlib import Path
from types import SimpleNamespace
import uuid
from unittest.mock import patch

from recovery import adapters
from recovery.adapters import IndependentVerifier, WatchtowerSource, run_job, run_notification
from recovery.core import Engine, Policy
from recovery.diagnostic_contract import identity
from recovery.pilot_messages import render
from recovery.repair_receipt import ACTION, RepairResult
from recovery.recording_evidence import stamp
from recovery.worker import execute
from .harness import Clock, Harness, ROOT, SYSTEM, digest, report


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def observation(root, realtime=False, progress=print):
    clock = Clock(realtime)
    events = []
    with Harness(root, clock) as h:
        def record(name, response=None):
            s = h.snapshot(name, response)
            events.append(s)
            progress(name + ': ' + ', '.join(s['checklist'].values()))
            return s
        require(set(record('missing')['checklist'].values()) == {'PENDING'}, 'missing evidence passed')
        bad = report(clock()+1)
        require(h.post(bad)[0] == 400, 'future report accepted')
        require(h.post(report(clock()-.125), forged=True)[0] == 401, 'forged signature accepted')
        bad = report(clock()-.125); bad['cameras'].pop()
        require(h.post(bad)[0] == 400, 'incomplete inventory accepted')
        require(record('invalid-rejected')['accepted_reports'] == 0, 'rejection wrote a report')
        value = report(clock()-.125)
        response = h.post(value)
        require(response[0] == 202, 'valid signed report rejected')
        fresh = record('fresh', response)
        require(set(fresh['checklist'].values()) == {'PASS'}, 'fresh did not pass')
        require(fresh['latest']['digest'] == digest(value), 'receiver changed report fields')
        require(fresh['latest']['observed_at'] == value['observed_at'], 'observation timestamp changed')
        require(dt.datetime.fromisoformat(fresh['latest']['observed_at']) <= dt.datetime.fromisoformat(fresh['latest']['received_at']), 'future stored observation')
        require('.' in fresh['latest']['received_at'], 'fractional arrival lost')
        require(h.post(value)[0] == 409, 'replayed report accepted')
        progress('Pausing only synthetic reports for 181 seconds' + (' (wall clock).' if realtime else ' (explicit simulated clock).'))
        clock.advance(181)
        # A fresh guard instance/function call reads retained DB state, without a new report.
        stale = record('stale')
        require(set(stale['checklist'].values()) == {'PENDING'}, 'stale evidence left cached PASS')
        require(stale['accepted_reports'] == fresh['accepted_reports'], 'expiry manufactured input')
        value = report(clock()-.125)
        resumed = record('fresh-resumed', h.post(value))
        require(set(resumed['checklist'].values()) == {'PASS'}, 'fresh evidence did not restore confidence')
        clock.advance(.25)
        value = report(clock()-.125)
        value['cameras'][3].update(growth_bytes=None, growing=None, growth_reason='measurement_unavailable', media_sample=None)
        unknown = record('camera4-unknown', h.post(value))
        require(unknown['response'][0] == 202 and unknown['checklist']['recording_4_growing'] == 'PENDING', 'unknown evidence did not arrive or went green')
        clock.advance(.25)
        value = report(clock()-.125)
        c = value['cameras'][0]
        c.update(growth_bytes=0, growing=False, recording_now=False, recording_fresh=False)
        c['media_sample']['recording_started_at'] = stamp(clock()-3600)
        # The synthetic fixture uses a 35-second complete measured growth window.
        stopped = record('camera1-stopped-old-optional-playback', h.post(value))
        require(stopped['response'][0] == 202 and stopped['checklist']['recording_1_growing'] == 'FAIL', 'negative evidence blocked by optional old media')
        clock.advance(.25)
        value = report(clock()-.125)
        value['cameras'][0]['media_sample']['recording_started_at'] = stamp(clock()-3600)
        old = record('growth-with-old-video-unknown', h.post(value))
        require(old['response'][0] == 202 and old['checklist']['recording_1_growing'] == 'PENDING', 'old media claimed recording proof')
        # Invalid reports do not replace a still-fresh valid current report.
        clock.advance(.25)
        value = report(clock()-.125); value['cycle_id'] = 'wrong-synthetic-cycle'
        require(h.post(value)[0] == 400, 'wrong cycle accepted')
        final = record('fresh-final', h.post(report(clock()-.125)))
        require(set(final['checklist'].values()) == {'PASS'}, 'final confidence incorrect')
        with h.connect() as db:
            received = [dict(id=r[0], observed_at=r[1], received_at=r[2], digest=digest(json.loads(r[3])))
                        for r in db.execute('SELECT id,observed_at,received_at,payload_json FROM blue_field_reports')]
        return dict(kind='synthetic observation', clock='wall' if realtime else 'simulated +181s',
                    report_fresh_seconds=180, receiver_method_ast_sha256=h.receiver_hash,
                    events=events, accepted=received, passed=True)


class SyntheticDiagnostic:
    """No model: deterministic contract fixture citing the real local snapshot."""
    def __init__(self, h):
        self.h = h
    def snapshot(self):
        with self.h.connect() as db:
            raw = db.execute('SELECT payload_json FROM blue_field_current').fetchone()[0]
        value = json.loads(raw)
        return dict(ref='receiver', digest=digest(value), observed_at=dt.datetime.fromisoformat(value['observed_at']).timestamp(),
                    health='unhealthy', camera_count=4)
    def execute(self, job, accepted):
        require(accepted({'type':'accepted', **identity(job)}), 'synthetic diagnostic receipt rejected')
        return dict(schema=1, **identity(job), classification='recording_fault', proposed_action=ACTION,
                    evidence=[{k:job['snapshot'][k] for k in ['ref','digest','observed_at']}])


class LocalWorker:
    """Real constrained worker and SQLite reservation; recorder API is a fake object."""
    def __init__(self, root, p, clock, *, outcome='success'):
        self.root, self.p, self.clock, self.outcome = root, p, clock, outcome
        self.calls = []
        self.config = dict(mode='pilot', approval=True, system=SYSTEM, deployment=p['deployment'],
                           controller_policy=p.digest, allowed_actions=[ACTION], repairable_faults=['manual_recording_stopped'],
                           max_actions=1, one_shot=True, allowance_id=p['worker_allowance_id'],
                           allowance_expires_at=clock()+1800, cooldown_seconds=60)
    def api(self, command):
        self.calls.append(command)
        if command == 'status':
            return {'objectList':[dict(id=1, typeID=2, data=dict(online=True, recording=False, recordMode=2))]}
        if command != 'start':
            raise AssertionError('expanded executor authority')
        if self.outcome == 'unknown':
            raise TimeoutError('synthetic recorder result unavailable')
        return {'status':'ok'}
    def execute(self, job):
        value = execute(job, self.config, self.root, api=self.api, clock=self.clock)
        self.clock.advance(.5)
        return RepairResult(value['outcome'], value)


class LocalNotifier:
    """Local-only sink. Never reads Telegram routes or credentials."""
    def __init__(self, root, accept=True):
        self.path, self.accept = root / 'notification-preview.jsonl', accept
    def send(self, notice):
        with self.path.open('a') as f:
            f.write(json.dumps(dict(id=notice['id'], event=notice['event'], route='synthetic-owner',
                                    attempt=notice['attempts'], text=render(notice),
                                    delivery='accepted-by-local-sink' if self.accept else 'synthetic-failure'))+'\n')
        return self.accept


def controller_policy(h, allowance, **changes):
    p = json.loads((ROOT / 'recovery/config/repair-controller-disabled.json').read_text())
    evidence = h.root / 'evidence-policy.json'
    evidence.write_text(json.dumps(h.policy))
    p.update(mode='simulation', policy_status='SYNTHETIC_ONLY', deployment=h.policy['deployment_id'],
             operators=['synthetic-operator'], diagnostics_enabled=True, diagnostic_agent='synthetic-agent',
             repairs_paused=False, default_action=ACTION, allowed_actions=[ACTION],
             repairable_faults=['manual_recording_stopped'], worker_allowance_id=allowance,
             primary_routes=['synthetic-owner'], escalation_routes=['synthetic-owner'],
             source_database=str(h.db_path), production_state_database=str(h.db_path),
             evidence_policy=str(evidence), deployment_state_changed_at='synthetic-binding',
             notification_format='repairpilot-v1', reminder_seconds=1800)
    p.update(changes)
    return Policy(p)


def fault_windows(h):
    # Synthetic readiness only; production lifecycle/confirmations are never accessed.
    with h.connect() as db:
        db.execute("UPDATE operational_state SET state='DEPLOYED'")
    for offset in [65, .125]:
        value = report(h.clock()-offset)
        value['cameras'][0].update(growth_bytes=0, growing=False, recording_now=False, recording_fresh=False)
        require(h.post(value)[0] == 202, 'synthetic fault report rejected')


def recovery_scenarios(root, progress=print):
    results = []
    for scenario in ['verified-recovery', 'false-success-old-clip', 'agent-unavailable', 'unknown-action', 'cancelled', 'delivery-failure']:
        case = root / scenario; case.mkdir(mode=0o700)
        clock = Clock()
        with Harness(case, clock) as h, patch.object(adapters, 'time', SimpleNamespace(time=clock)):
            fault_windows(h)
            p = controller_policy(h, str(uuid.uuid4()), **({'diagnostics_enabled':False, 'repairs_paused':True} if scenario == 'delivery-failure' else {}))
            engine = Engine(case / 'controller', p, clock)
            source = WatchtowerSource(p).events()
            require(len(source) == 1 and source[0]['fault'] == 'manual_recording_stopped', 'two measured windows did not detect exact fault')
            incident = engine.ingest(source[0])
            original_deadline = engine.status()['incidents'][0]['deadline']
            require(engine.ingest(source[0]) == incident, 'duplicate incident split')
            sink = LocalNotifier(case, accept=scenario!='delivery-failure')
            run_notification(engine, sink)
            if scenario == 'agent-unavailable':
                diagnostic = engine.claim('diagnose')
                require(diagnostic is not None, 'automatic diagnosis waited for human ack')
                # A fresh independent engine enforces deadlines without a model result.
                clock.value = original_deadline + .01
                engine = Engine(case / 'controller', p, clock); engine.sweep()
                require(engine.status()['incidents'][0]['escalation'] == 'deadline_expired', 'unavailable model blocked watchdog')
            elif scenario == 'delivery-failure':
                for _ in range(2):
                    clock.advance(31); run_notification(engine, sink)
                require(any(n['state']=='failed' and n['attempts']==3 for n in engine.status()['notifications']), 'delivery failure not bounded')
                require(any(n['event'].startswith('delivery_failed:') for n in engine.status()['notifications']), 'delivery failure not surfaced')
            else:
                require(run_job(engine, 'diagnose', SyntheticDiagnostic(h)), 'diagnostic dispatch missing')
                worker = LocalWorker(case/'worker', p, clock, outcome='unknown' if scenario=='unknown-action' else 'success')
                if scenario == 'cancelled':
                    job = engine.claim('repair')
                    require(engine.cancel(incident, 'synthetic-operator'), 'cancel refused')
                    require(not engine.current_lease(job), 'cancel did not fence work')
                    require(not engine.complete(job, 'success'), 'late cancelled result accepted')
                    require(not worker.calls, 'cancel caused recorder action')
                else:
                    require(run_job(engine, 'repair', worker), 'repair dispatch missing')
                    require(worker.calls == ['status','start'], 'fixed worker did not make one bounded attempt')
                    if scenario == 'unknown-action':
                        require(engine.status()['pilot_outcomes'][0]['outcome']=='UNKNOWN', 'unknown outcome promoted')
                        require(engine.claim('repair') is None, 'unknown action retried')
                    else:
                        basis = next(j for j in engine.status()['jobs'] if j['kind']=='verify')['basis']
                        # Synthetic new video is needed; the real verifier reads only receiver evidence.
                        clock.advance(70)
                        value = report(clock()-.125)
                        if scenario == 'false-success-old-clip':
                            value['cameras'][0]['media_sample']['recording_started_at'] = stamp(basis-10)
                        require(h.post(value)[0]==202, 'post-action report rejected')
                        require(run_job(engine, 'verify', IndependentVerifier(p, clock)), 'verifier not polled')
                        if scenario == 'verified-recovery':
                            require(engine.status()['pilot_outcomes'][0]['outcome']=='PASS', 'independent synthetic post-action proof failed')
                        else:
                            require(engine.status()['incidents'][0]['state']=='open', 'old clip falsely verified recovery')
                            clock.value = original_deadline+.01
                            Engine(case/'controller', p, clock).sweep()
                            require(engine.status()['incidents'][0]['escalation']=='deadline_expired', 'false success did not escalate')
            status = engine.status()
            require(status['incidents'][0]['deadline']==original_deadline, 'retry/reset extended absolute deadline')
            for _ in range(8):
                if not run_notification(engine, sink):
                    break
            # Reopen durable controller and show the same retained outcome.
            restarted = Engine(case/'controller', p, clock).status()
            require(restarted['incidents']==status['incidents'], 'controller restart lost incident')
            result = dict(scenario=scenario, kind='synthetic recovery; no live action/model/delivery',
                          passed=True, deadline=original_deadline, incident_state=status['incidents'][0]['state'],
                          escalation=status['incidents'][0]['escalation'], action_attempts=status['incidents'][0]['attempts'],
                          pilot_outcomes=status['pilot_outcomes'], deadline_preserved=True, restart_preserved=True,
                          notices=[{k:n[k] for k in ['event','state','attempts']} for n in restarted['notifications']])
            results.append(result); progress(scenario+': PASS (synthetic)')
    return results
