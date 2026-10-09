"""Remove one completed/inactive demo run only; never stop services or touch production."""
import argparse
import fcntl
from pathlib import Path
import re
from .harness import ROOT


def clean(path):
    base = ROOT/'.local/observation-demo'
    path = Path(path).absolute()
    if (any(p.is_symlink() for p in [ROOT/'.local',base,path]) or path.parent != base
            or not re.fullmatch(r'\d{8}T\d{6}Z-[a-f0-9]{8}',path.name)
            or not path.is_dir()):
        raise ValueError('only a direct, non-symlinked demo run is eligible')
    marker = path/'DEMO_ONLY'
    if marker.is_symlink() or marker.read_text() != 'synthetic BMES demonstration; not a production installation\n':
        raise ValueError('demo ownership marker missing')
    files=list(path.rglob('*'))
    if any(p.is_symlink() or not (p.is_file() or p.is_dir()) for p in files):
        raise ValueError('unexpected file type; refusing cleanup')
    if not (path/'run.lock').is_file():
        raise ValueError('run predates safe cleanup; retain it')
    with (path/'run.lock').open('r') as lock:
        try:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError('demo is active; stop its foreground process first') from None
        # Do not follow links or remove anything outside this validated disposable run.
        for p in sorted(files,key=lambda p:len(p.parts),reverse=True):
            p.unlink() if p.is_file() else p.rmdir()
        path.rmdir()
    latest=base/'LATEST'
    if latest.is_file() and not latest.is_symlink() and latest.read_text().strip()==path.name:
        latest.unlink()
    return {'removed_demo_run':path.name,'production_touched':False}


def main():
    import json
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run',required=True)
    print(json.dumps(clean(p.parse_args().run)))

if __name__=='__main__':main()
