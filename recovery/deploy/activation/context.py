"""Transport for the reviewed replacement candidate; no source patching.

Host command bodies are packaged source. Each mutating step is explicit and recorded.
Never imports/runs old trial entrypoints or exports camera source or credential data.
"""
import ast, datetime as dt, hashlib, importlib.util, json, pathlib, shlex, subprocess, sys, time, uuid
P=pathlib.Path
DATABASE='/opt/ddk-watchtower/data/watchtower.db'
HOSTS={'watchtower':'astro@100.96.25.43','sentry':'sentry','worker':'sentry'}
USERS={'watchtower':'ddk-watchtower','sentry':'bmess-ii','worker':'ddropkick'}
def initialize(commit, artifacts):
 import re
 if not re.fullmatch('[0-9a-f]{40}',commit):raise ValueError('full candidate commit required')
 global BASE,REPO,COMMIT,ROOTS,PREFIX
 BASE=P(artifacts).resolve();BASE.mkdir(mode=0o700,parents=True,exist_ok=True)
 if BASE.stat().st_mode & 0o077:raise ValueError('private artifact directory required')
 REPO=P(__file__).resolve().parents[3];COMMIT=commit;PREFIX='bmes-rp-'+commit[:12]
 ROOTS={role:parent+'/'+commit for role,parent in {
  'watchtower':'/opt/ddk-watchtower/repair-candidates',
  'sentry':'/home/bmess-ii/repair-candidates','worker':'/home/ddropkick/repair-candidates'}.items()}
def save(name,value):
 with (BASE/(name+'.json')).open('x') as f:json.dump(value,f,indent=2);f.write('\n')
def remote(role,code,timeout=45):
 prefix='ROLE='+repr(role)+'\nROOT='+repr(ROOTS[role])+'\nCOMMIT='+repr(COMMIT)+'\nUSER='+repr(USERS[role])+'\n'
 p=subprocess.run(['ssh','-T','-o','BatchMode=yes','-o','ConnectTimeout=8',HOSTS[role],'sudo -n /usr/bin/python3 -B -'],input=prefix+code,text=True,capture_output=True,timeout=timeout)
 if p.returncode:raise RuntimeError('Administrative step failed on '+role+' (exit '+str(p.returncode)+'); no automatic retry')
 return json.loads(p.stdout)
