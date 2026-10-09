"""Synthetic local cgroup probe; not Sentry recorder workload validation."""
import json
from pathlib import Path
import resource
import sys
import time
from recovery.active_video import sample

p=Path(sys.argv[1]);start=time.monotonic();rows=[]
# The same installed sampler runs sequentially for four synthetic camera samples.
# Retain the collector's actual 35-second observation wait within the cgroup.
time.sleep(35)
for i in range(4):
 s=p.stat();r=sample(dict(path=p,size=s.st_size,inode=(s.st_dev,s.st_ino),created=time.time()-20))
 if not r:raise RuntimeError('bounded sample failed under proposed cap')
 rows.append({'camera':i+1,'frames':r['decoded_frames'],'warnings':r['warnings']})
cg=Path('/sys/fs/cgroup')/Path('/proc/self/cgroup').read_text().strip().split('::')[1].lstrip('/')
usage=resource.getrusage(resource.RUSAGE_CHILDREN)
print(json.dumps(dict(label='SYNTHETIC LOCAL CGROUP: not Sentry load proof',elapsed_seconds=time.monotonic()-start,
 samples=rows,cpu_max=(cg/'cpu.max').read_text().strip(),memory_max=(cg/'memory.max').read_text().strip(),
 memory_peak_bytes=int((cg/'memory.peak').read_text()),child_cpu_seconds=usage.ru_utime+usage.ru_stime)))
