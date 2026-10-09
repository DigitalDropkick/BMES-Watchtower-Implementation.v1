"""Local-only executable BMES demonstration and saved evidence viewer."""
import argparse
import datetime as dt
import fcntl
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import time
import uuid

from .harness import ROOT
from .scenarios import observation, recovery_scenarios


def source_manifest():
    paths = ['recovery/adapters.py','recovery/core.py','recovery/worker.py','recovery/normal_evidence.py',
             'recovery/staged/sentry_normal_guard.py','recovery/staged/sentry-normal-receiver.patch',
             'bridge/vendor/blue_field_evidence.py']
    paths += [str(p.relative_to(ROOT)) for p in sorted((ROOT/'recovery/demo').glob('*')) if p.is_file()]
    return {n:hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in paths}


def source_revision():
    # A retained source archive is runnable without a .git directory. Verify its
    # manifest before trusting the recorded revision; never silently use a parent
    # repository's unrelated commit when an exported demo is unpacked inside it.
    exported = ROOT / 'DEMO-SOURCE.json'
    if exported.exists():
        value = json.loads(exported.read_text())
        for name, expected in value['files'].items():
            path = Path(name)
            if path.is_absolute() or '..' in path.parts or hashlib.sha256((ROOT/path).read_bytes()).hexdigest() != expected:
                raise ValueError('exported demo source verification failed')
        return value['commit']
    return subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()


def run(realtime=False, observation_only=False):
    revision = source_revision()
    os.umask(0o077)
    # No configurable destination or endpoint: data stays in this checkout's ignored .local.
    base = ROOT / '.local' / 'observation-demo'
    if any(p.is_symlink() for p in [ROOT/'.local',base]):
        raise ValueError('symlinked demo root refused')
    base.mkdir(parents=True, exist_ok=True, mode=0o700)
    root = base / (dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+uuid.uuid4().hex[:8])
    root.mkdir(mode=0o700)
    (root/'DEMO_ONLY').write_text('synthetic BMES demonstration; not a production installation\n')
    lock = (root/'run.lock').open('w')
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    (root/'pid.json').write_text(json.dumps({'pid':os.getpid(),'started':time.time(),'run':str(root)}))
    started = time.monotonic()
    def stop(*args):
        raise KeyboardInterrupt
    old_handler = signal.signal(signal.SIGTERM, stop)
    try:
        print('SYNTHETIC BMES DEMO — no real cameras, models, repairs or notifications', flush=True)
        print('Run directory: '+str(root), flush=True)
        (root/'observation').mkdir()
        result = dict(scope='ISOLATED SYNTHETIC DEMO — not live integration, recording or repair proof',
                      started_at=dt.datetime.now(dt.timezone.utc).isoformat(),
                      observation=observation(root/'observation', realtime, lambda s:print(s,flush=True)))
        (root/'OBSERVATION.json').write_text(json.dumps(result['observation'],indent=2)+'\n')
        if not observation_only:
            (root/'recovery').mkdir()
            result['recovery']=recovery_scenarios(root/'recovery', lambda s:print(s,flush=True))
        result.update(passed=True, elapsed_seconds=round(time.monotonic()-started,3),
                      max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                      source_hashes=source_manifest(),
                      commit=revision)
        (root/'RESULT.json').write_text(json.dumps(result,indent=2)+'\n')
        raw=json.dumps(result).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
        template=(Path(__file__).parent/'viewer.html').read_text()
        (root/'index.html').write_text(template.replace('/*DEMO_DATA*/',raw))
        (base/'LATEST').write_text(root.name+'\n')
        (root/'COMPLETE').write_text(result['scope']+'\n')
        print('PASS — viewer: '+str(root/'index.html'),flush=True)
        return root
    except BaseException as exc:
        (root/'INCOMPLETE').write_text(type(exc).__name__+'; no production work occurred\n')
        raise
    finally:
        signal.signal(signal.SIGTERM,old_handler)
        (root/'pid.json').unlink(missing_ok=True)
        lock.close()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--realtime',action='store_true',help='actually wait 181 seconds with reporting paused (default: labeled simulated clock)')
    p.add_argument('--observation-only',action='store_true',help='skip the additional synthetic recovery scenarios')
    args=p.parse_args()
    run(args.realtime,args.observation_only)

if __name__=='__main__':
    main()
