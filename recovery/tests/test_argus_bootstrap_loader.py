"""Fresh-process import rehearsal with temporary synthetic runtime/sidecar trees."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import stat
from types import SimpleNamespace
from unittest.mock import patch

from recovery.deploy import argus_bootstrap_loader as loader


class BootstrapLoaderTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.base=self.root/'candidate';self.base.mkdir()
        self.commit='c'*40;self.tools_parent=self.root/'tools';self.tools=self.tools_parent/self.commit
        self.tools.mkdir(parents=True)
        values={'recovery/__init__.py':b"ORIGIN='candidate73'\n",
            'recovery/argus_startup_runtime.py':b"SOURCE='candidate-runtime'\n",
            'recovery/argus_access_cleanup.py':b"SOURCE='candidate-cleanup'\n",
            'recovery/argus_normal_transport.py':b"SOURCE='candidate-transport'\n"}
        values.update({'bridge/fixture-'+str(i)+'.txt':b'non-code fixture\n' for i in range(315)})
        for name,raw in values.items():self.write(self.base/name,raw)
        (self.base/'recovery/deploy').mkdir()
        installed={'candidate_commit':loader.CANDIDATE,'archive_sha256':loader.ARCHIVE,
                   'source_root':str(self.base),'file_hashes':{name:self.sha(raw) for name,raw in values.items()}}
        self.manifest=self.base/'INSTALL-MANIFEST.json';self.write(self.manifest,json.dumps(installed).encode())
        modules={
            'recovery/deploy/argus_bootstrap_loader.py':Path(loader.__file__).read_bytes(),
            'recovery/deploy/argus_window_artifacts.py':b"VALUE='observer-sidecar'\n",
            'recovery/argus_report_provision.py':b'from . import argus_startup_runtime as runtime\nVALUE=runtime.SOURCE\n',
            'recovery/argus_watchtower_provision.py':b'from . import argus_access_cleanup as cleanup\nVALUE=cleanup.SOURCE\n',
            'recovery/argus_watchtower_admin.py':b'VALUE="root-safe-admin-sidecar"\n',
            'recovery/argus_window_coordinator.py':b'def attest_local(role,plan_id,tools_commit):\n return dict(attested=True,role=role,plan_id=plan_id)\n',
            'recovery/argus_private_provisioning.py':b'from . import argus_report_provision as provision\nfrom .deploy import argus_window_artifacts as watchdog\nVALUE=(provision.VALUE,watchdog.VALUE)\n'}
        for name,raw in modules.items():self.write(self.tools/name,raw)
        self.tools_manifest=self.tools/'TOOLS-INSTALLATION.json'
        self.write(self.tools_manifest,json.dumps({'commit':self.commit,'source_sha256':{
            name:self.sha(raw) for name,raw in modules.items()}}).encode())

    def sha(self,raw):return hashlib.sha256(raw).hexdigest()
    def write(self,path,raw):
        path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw)

    def invoke(self,prelude='',*,role='argus'):
        install_name=loader.INSTALL_NAMES[role]
        script='''import importlib.util,json,pathlib,sys
p=pathlib.Path(SOURCE)
s=importlib.util.spec_from_file_location('checked_bootstrap',p)
m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
m.TOOLS_PARENT=pathlib.Path(TOOLS_PARENT);m.ROOTS[ROLE]=pathlib.Path(BASE)
m.actual_role=lambda role:None
# Synthetic ownership boundary only: the actual imports and all bytes are real.
m.protected=lambda path,**kwargs:None
PRELUDE
try:
 bundle=m.load(ROLE,COMMIT,tools_manifest_sha256=TOOLS_SHA,installed_manifest_sha256=INSTALLED_SHA)
 print(json.dumps({'ok':True,'receipt':bundle['receipt'],
  'private_value':bundle['modules']['argus_private_provisioning'].VALUE,
  'runtime_path':str(bundle['modules']['argus_report_provision'].runtime.__file__)}))
except Exception as error:
 print(json.dumps({'ok':False,'reason':str(error)}))
'''.replace('PRELUDE',prelude)
        constants={'SOURCE':str(self.tools/loader.LOADER),'TOOLS_PARENT':str(self.tools_parent),
            'ROLE':role,'BASE':str(self.base),'COMMIT':self.commit,'TOOLS_SHA':self.sha(self.tools_manifest.read_bytes()),
            'INSTALLED_SHA':self.sha((self.base/install_name).read_bytes())}
        prefix='\n'.join(key+'='+repr(value) for key,value in constants.items())+'\n'
        result=subprocess.run([sys.executable,'-E','-s','-B','-c',prefix+script],capture_output=True,text=True,timeout=5,cwd=self.root)
        self.assertEqual(result.returncode,0,result.stderr)
        return json.loads(result.stdout)

    def test_actual_fresh_process_loads_sidecars_and_preserves_base_namespace(self):
        before={str(p):self.sha(p.read_bytes()) for p in self.base.rglob('*') if p.is_file()}
        result=self.invoke()
        self.assertTrue(result['ok'],result)
        self.assertEqual(result['private_value'],['candidate-runtime','observer-sidecar'])
        self.assertEqual(result['runtime_path'],str(self.base/'recovery/argus_startup_runtime.py'))
        self.assertEqual(result['receipt']['runtime_file_count'],319)
        self.assertFalse(result['receipt']['provisioning_performed'])
        self.assertEqual(before,{str(p):self.sha(p.read_bytes()) for p in self.base.rglob('*') if p.is_file()})

    def test_watchtower_admin_mirror_schema_has_only_exact_runtime_sources(self):
        argus=json.loads(self.manifest.read_bytes())
        installed={'candidate_commit':loader.CANDIDATE,'archive_sha256':loader.ARCHIVE,'role':'watchtower-admin',
                   'source_root':str(self.base),'file_hashes':argus['file_hashes']}
        self.write(self.base/'ADMIN-RUNTIME-INSTALLATION.json',json.dumps(installed).encode())
        result=self.invoke(role='watchtower')
        self.assertTrue(result['ok'],result)
        self.assertEqual(result['receipt']['role'],'watchtower')

    def test_changed_candidate_or_extra_importable_file_fails_before_sidecar_import(self):
        target=self.base/'recovery/argus_startup_runtime.py'
        target.write_text('raise AssertionError("must not import")\n')
        self.assertEqual(self.invoke()['reason'],'bootstrap_hash_drift')
        target.write_bytes(b"SOURCE='candidate-runtime'\n")
        self.write(self.base/'recovery/unreviewed.py',b'raise AssertionError\n')
        self.assertEqual(self.invoke()['reason'],'bootstrap_unmanifested_importable_file')

    def test_changed_sidecar_or_manifest_path_fails_closed(self):
        self.write(self.tools/'recovery/argus_report_provision.py',b'raise AssertionError\n')
        self.assertEqual(self.invoke()['reason'],'bootstrap_hash_drift')

    def test_incomplete_installed_manifest_is_not_accepted(self):
        value=json.loads(self.manifest.read_bytes());value['file_hashes'].pop('bridge/fixture-0.txt')
        self.manifest.write_text(json.dumps(value))
        self.assertEqual(self.invoke()['reason'],'bootstrap_complete_runtime_manifest_required')

    def test_existing_foreign_package_is_not_silently_replaced(self):
        prelude="import types\nsys.modules['recovery']=types.SimpleNamespace(__file__='/tmp/foreign/recovery/__init__.py')"
        self.assertEqual(self.invoke(prelude)['reason'],'bootstrap_foreign_runtime_already_imported')

    def test_root_owned_leaf_does_not_authorize_service_owned_watchtower_ancestor(self):
        # Reproduce the actual-host boundary without changing local ownership.
        leaf=Path('/opt/ddk-watchtower/argus-normal-observation/recovery/argus_access_cleanup.py')
        def metadata(path):
            directory=path!=leaf
            return SimpleNamespace(st_uid=999 if path==Path('/opt/ddk-watchtower') else 0,
                st_mode=(stat.S_IFDIR|0o750) if directory else (stat.S_IFREG|0o644),
                st_nlink=1,st_size=100)
        with patch.object(Path,'lstat',metadata),patch.object(Path,'is_symlink',return_value=False):
            with self.assertRaisesRegex(ValueError,'bootstrap_parent_unprotected'):
                loader.protected(leaf)


if __name__=='__main__':unittest.main()
