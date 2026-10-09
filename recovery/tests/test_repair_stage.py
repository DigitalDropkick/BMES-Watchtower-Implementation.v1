"""Fresh disabled staging only, isolated paths and synthetic archives."""
import hashlib
import io
import json
import os
from pathlib import Path
import tarfile
import tempfile
import unittest
from recovery.deploy.stage_repair_candidate import stage, rollback

class StageTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
  source=Path(__file__).resolve().parents[1]/'active_video.py'
  self.files={'recovery/active_video.py':source.read_bytes(),'recovery/config/test.json':b'{"mode":"disabled"}'}
  self.commit='a'*40
 def bundle(self):
  m=dict(commit=self.commit,mode='disabled',target='repair-pilot',files={k:hashlib.sha256(v).hexdigest() for k,v in self.files.items()})
  a=self.root/'source.tgz'
  with tarfile.open(a,'w:gz') as t:
   for k,v in {**self.files,'RELEASE.json':json.dumps(m).encode()}.items():
    i=tarfile.TarInfo(k);i.size=len(v);t.addfile(i,io.BytesIO(v))
  return a,hashlib.sha256(a.read_bytes()).hexdigest()
 def test_stage_preserves_installed_tree_and_rollback_retains_state(self):
  old=self.root/'old';old.mkdir();(old/'ledger').write_text('preserve')
  a,h=self.bundle();result=stage(a,h,self.root/'candidates',os.getuid(),os.getgid(),'watchtower');d=Path(result['destination'])
  self.assertTrue((d/'DISABLED').exists());self.assertTrue((d/'worker-state/PAUSE_REPAIRS').exists())
  (d/'pilot-state/ledger').write_text('new-audit')
  self.assertFalse(rollback(d)['production_files_changed'])
  self.assertEqual((d/'pilot-state/ledger').read_text(),'new-audit');self.assertEqual((old/'ledger').read_text(),'preserve')
  with self.assertRaises(ValueError):stage(a,h,self.root/'candidates',os.getuid(),os.getgid(),'watchtower')
 def test_bad_sampler_or_enabled_config_rejected_before_directory_creation(self):
  for key,value in [('recovery/active_video.py',b'changed'),('recovery/config/test.json',b'{"mode":"pilot"}')]:
   before=self.files[key];self.files[key]=value;a,h=self.bundle()
   with self.assertRaises(ValueError):stage(a,h,self.root/'candidates',os.getuid(),os.getgid(),'sentry')
   self.assertFalse((self.root/'candidates').exists());self.files[key]=before
 def test_symlink_parent_refused(self):
  a,h=self.bundle();(self.root/'link').symlink_to(self.root,target_is_directory=True)
  with self.assertRaises(ValueError):stage(a,h,self.root/'link',os.getuid(),os.getgid(),'worker')


class CleanupTests(StageTests):
 def test_cleanup_removes_only_new_matching_secrets_and_never_old_evidence(self):
  from recovery.maintenance_cleanup import close
  a,h=self.bundle();d=Path(stage(a,h,self.root/'candidates',os.getuid(),os.getgid(),'sentry')['destination'])
  key=d/'maintenance/ssh/new';key.parent.mkdir();key.write_bytes(b'synthetic-not-a-real-key')
  keep=d/'pilot-state/ledger';keep.write_text('retained')
  access=dict(role='sentry',commit=self.commit,grants=[],new_files=[dict(path=str(key),sha256=hashlib.sha256(key.read_bytes()).hexdigest(),absent_before=True)])
  self.assertTrue(close(d,access=access)['credentials_revoked']);self.assertFalse(key.exists())
  self.assertEqual(keep.read_text(),'retained');self.assertTrue((d/'maintenance/OBSERVATION_DISABLED').exists())
 def test_cleanup_conflict_stays_disabled_and_retains_foreign_file(self):
  from recovery.maintenance_cleanup import close
  a,h=self.bundle();d=Path(stage(a,h,self.root/'candidates',os.getuid(),os.getgid(),'sentry')['destination'])
  key=d/'maintenance/ssh/new';key.parent.mkdir();key.write_bytes(b'changed')
  access=dict(role='sentry',commit=self.commit,grants=[],new_files=[dict(path=str(key),sha256='0'*64,absent_before=True)])
  self.assertFalse(close(d,access=access)['credentials_revoked']);self.assertTrue(key.exists());self.assertTrue((d/'DISABLED').exists())


class GrantCleanupTests(unittest.TestCase):
 def test_exact_new_line_removed_other_lines_and_file_mode_preserved(self):
  from recovery.maintenance_cleanup import revoke_line
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp)/'authorized_keys';old=b'old-operator-key\n';new=b'restrict synthetic-new-key\n';p.write_bytes(old+new+b'other-old-key\n');p.chmod(0o600)
   digest=hashlib.sha256(new.rstrip(b'\n')).hexdigest()
   self.assertIsNone(revoke_line(p,digest));self.assertEqual(p.read_bytes(),old+b'other-old-key\n')
   self.assertEqual(p.stat().st_mode&0o777,0o600);self.assertIsNone(revoke_line(p,digest))
 def test_duplicate_or_symlink_never_rewrites_key_file(self):
  from recovery.maintenance_cleanup import revoke_line
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp)/'authorized_keys';p.write_bytes(b'new\nnew\n');raw=p.read_bytes()
   self.assertEqual(revoke_line(p,hashlib.sha256(b'new').hexdigest()),'duplicate_grant');self.assertEqual(p.read_bytes(),raw)
   q=Path(tmp)/'link';q.symlink_to(p)
   self.assertEqual(revoke_line(q,'a'*64),'grant_symlink')
