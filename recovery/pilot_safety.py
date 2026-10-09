"""Durable controlled-fault boundary, independent from the diagnostic model.

The future onsite operator reserves FAULT.json BEFORE the one camera-1 stop.
An unknown stop consumes this allowance. The two nonsecret receipts are copied
verbatim to the fresh controller maintenance directory; neither may be replaced.
"""
import json
import contextlib
import math
from pathlib import Path
import time
import urllib.request

from .observation_window import write_new


def fault(policy, now):
    directory = Path(policy['pilot_fault_file']).parent
    f = json.loads((directory/'FAULT.json').read_bytes())
    r = json.loads((directory/'FAULT-RESULT.json').read_bytes())
    if policy.get('owner_maintenance'):
        from .owner_maintenance import require_config
        window = require_config(policy, now)
        if f.get('started_at', -1) < window['start_epoch']:
            raise ValueError('fault predates owner maintenance activation')
    if (f.get('version') != 1 or f.get('system') != 'sentry-ser5'
            or f.get('deployment') != policy['deployment'] or f.get('camera') != 1
            or f.get('action') != 'recordStop' or r != {'fault_id':f['fault_id'], 'outcome':'api_accepted'}
            or type(f.get('started_at')) not in (float,int) or not math.isfinite(f['started_at'])
            or not 0 <= f['started_at'] <= now
            or f['started_at'] + 1800 > policy['maintenance_expires_at']-300):
        raise ValueError('controlled fault receipt missing or unbound')
    return f


def action_allowed(policy, job, now):
    if not policy.get('controlled_pilot'):
        return True
    try:
        if policy.get('owner_maintenance'):
            from .owner_maintenance import require_config
            require_config(policy, now)
        f = fault(policy, now)
        return (not (Path(policy['pilot_fault_file']).parent/'MANUAL_TAKEOVER').exists()
                and job.get('fault_started_at') == f['started_at']
                and job['deadline'] == f['started_at']+1800
                and now+7 < min(job['expires'], f['started_at']+300, policy['maintenance_expires_at']))
    except (OSError, ValueError, KeyError, TypeError):
        return False


def stop_api(command):
    urls = {'status':'http://127.0.0.1:8090/command/getObjects',
            'stop':'http://127.0.0.1:8090/command/recordStop?ot=2&oid=1'}
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args): return None
    op = urllib.request.build_opener(NoRedirect, urllib.request.ProxyHandler({}))
    with op.open(urls[command], timeout=3 if command=='status' else 7) as response:
        raw=response.read(262145)
    if len(raw)>262144: raise ValueError('oversize API response')
    return json.loads(raw)


def stop_once(config, directory, *, api=stop_api, clock=time.time):
    """Future approved local operator entrypoint, never remotely/model exposed."""
    directory=Path(directory)
    if (config.get('mode') != 'pilot' or config.get('fault_approved') is not True
            or (Path(__file__).resolve().parents[1]/'DISABLED').exists()
            or (directory/'DISABLED').exists() or (directory/'MANUAL_TAKEOVER').exists()):
        return {'disabled':True}
    now=clock()
    if config.get('owner_maintenance'):
        from .owner_maintenance import require_config
        require_config(config, now)
    if (not config['baseline_verified_at'] <= now <= config['baseline_verified_at']+60
            or now+2100 > config['maintenance_expires_at']
            or config.get('camera') != 1 or config.get('expected_cameras') != [1,2,3,4]
            or config.get('clock_uncertainty_seconds',99)>2):
        raise ValueError('fault preflight expired or incomplete')
    # This API flag check supplements the operator's freshly independently
    # verified evidence; flags alone are never proof of recording health.
    rows=api('status')['objectList']
    cameras={r['id']:r.get('data',{}) for r in rows if r.get('typeID')==2}
    if (set(cameras) != {1,2,3,4} or any(cameras[i].get('recording') is not True
            or cameras[i].get('online') is not True for i in cameras) or cameras[1].get('recordMode') != 2):
        raise ValueError('fault prerequisites changed')
    f=dict(version=1, fault_id=config['fault_id'], system='sentry-ser5', deployment=config['deployment'],
           camera=1, action='recordStop', started_at=clock())
    write_new(directory/'FAULT.json', f)
    outcome='unknown'
    if not (directory/'DISABLED').exists() and not (directory/'MANUAL_TAKEOVER').exists():
        try:
            if config.get('owner_maintenance'):
                require_config(config, clock())
            value=api('stop')
            if isinstance(value,dict) and value.get('status')=='ok': outcome='api_accepted'
        except (OSError,ValueError,KeyError,TypeError): pass
    r=dict(fault_id=f['fault_id'], outcome=outcome)
    write_new(directory/'FAULT-RESULT.json', r)
    return {**f, **r}


def baseline(policy, *, now=None):
    """Read-only normal intake proof before an operator may arm the fixed fault."""
    from .adapters import readonly
    from .normal_evidence import assess, validate, ts
    from .maintenance import check
    at=time.time() if now is None else now
    if policy.get('mode') != 'pilot' or policy.get('policy_status') != 'APPROVED':
        raise ValueError('explicit pilot approval required')
    expected=json.loads(Path(policy['evidence_policy']).read_bytes())
    with contextlib.closing(readonly(policy['source_database'])) as db:
        w=check(expected,conn=db,now=at,deployed=True,reserve=2100)
        rows=db.execute("SELECT id,payload_json,received_at FROM blue_field_reports WHERE system_id='sentry-ser5' ORDER BY id DESC LIMIT 2").fetchall()
        if len(rows)!=2:raise ValueError('two fresh baseline windows required')
        values=[]
        for row in reversed(rows):
            p=json.loads(row['payload_json']);digest=validate(p,expected,at)
            if (any(s!='recording' for s in assess(p,expected,at).values())
                    or not ts(p['observed_at'])<=ts(row['received_at'])<=at
                    or any(ts(c['growth_observed_at'])-ts(c['growth_started_at'])<30 for c in p['cameras'])):
                raise ValueError('baseline is not complete positive recording evidence')
            values.append((row['id'],digest,p))
        for c,prior in zip(sorted(values[1][2]['cameras'],key=lambda c:c['id']),sorted(values[0][2]['cameras'],key=lambda c:c['id'])):
            if not 0 <= ts(c['growth_started_at'])-ts(prior['growth_observed_at']) <= 120:
                raise ValueError('baseline windows must be consecutive and non-overlapping')
        return dict(baseline_verified_at=at,maintenance_expires_at=w['deadline_epoch'],deployment=w['window_id'],
                    reports=[dict(id=i,digest=d) for i,d,_ in values],expected_cameras=[1,2,3,4])


def main():
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('command',choices=['baseline','stop-once']);p.add_argument('--config',required=True)
    p.add_argument('--state');p.add_argument('--output')
    a=p.parse_args();config=json.loads(Path(a.config).read_bytes())
    if a.command=='baseline':
        if not a.output:raise ValueError('new output file required')
        value=baseline(config);write_new(a.output,value);print(json.dumps(value))
    else:
        if not a.state:raise ValueError('new fault state required')
        print(json.dumps(stop_once(config,a.state)))


if __name__=='__main__':main()
