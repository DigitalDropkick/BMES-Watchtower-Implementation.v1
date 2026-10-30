"""Synthetic ownership/source layouts and real temporary scoped cleanup.

These do not install a mirror, provision a host or establish live permissions.
"""
import copy
import hashlib
import json
import os
from pathlib import Path
import stat
import sqlite3
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

from recovery import argus_watchtower_admin as admin
from recovery import argus_access_cleanup as cleanup
from recovery.deploy import argus_bootstrap_loader as loader
from recovery.tests import test_argus_access_cleanup as cleanup_fixtures
from recovery.tests import test_argus_watchtower_provision as provisioning_fixtures


class MirrorBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)/'root-safe-runtime';self.root.mkdir()
        patcher=mock.patch.object(admin,'MIRROR',self.root);patcher.start();self.addCleanup(patcher.stop)
        self.files={}
        for i in range(319):
            name='recovery/fixture-'+str(i)+'.txt';raw=b'x'*328036 if i==0 else b'source\n'
            path=self.root/name;path.parent.mkdir(exist_ok=True);path.write_bytes(raw);path.chmod(0o644)
            self.files[name]=admin.sha(raw)
        self.manifest={'role':'watchtower-admin','candidate_commit':admin.CANDIDATE,'archive_sha256':admin.ARCHIVE,
            'source_root':str(self.root),'file_hashes':self.files}
        self.path=self.root/'ADMIN-RUNTIME-INSTALLATION.json';self.path.write_text(json.dumps(self.manifest))
        actual=Path.lstat
        def metadata(path):
            st=actual(path)
            return SimpleNamespace(st_mode=st.st_mode,st_uid=0,st_nlink=st.st_nlink,st_size=st.st_size)
        self.metadata=metadata

    def verify(self):
        with mock.patch.object(cleanup,'protected'),mock.patch.object(Path,'lstat',self.metadata):
            return admin.verify_mirror(admin.sha(self.path.read_bytes()))

    def test_full_319_file_mirror_including_large_retained_evidence_is_verified(self):
        self.assertEqual(self.verify(),self.files)

    def test_altered_source_wrong_role_and_missing_file_reject(self):
        path=self.root/'recovery/fixture-2.txt';path.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError,'source_drift'):self.verify()
        path.write_bytes(b'source\n');self.manifest['role']='watchtower';self.path.write_text(json.dumps(self.manifest))
        with self.assertRaisesRegex(ValueError,'identity_drift'):self.verify()
        self.manifest['role']='watchtower-admin';self.path.write_text(json.dumps(self.manifest));path.unlink()
        with self.assertRaises(FileNotFoundError):self.verify()

    def test_manifest_protection_is_checked_before_any_read(self):
        def protect(path,**kwargs):
            if Path(path)==self.path:raise ValueError('not_protected')
        with (mock.patch.object(cleanup,'protected',side_effect=protect),
             mock.patch.object(Path,'read_bytes',side_effect=AssertionError('read-before-protection'))):
            with self.assertRaisesRegex(ValueError,'not_protected'):admin.verify_mirror('f'*64)

    def test_actual_failed_ownership_shape_is_not_accepted_as_root_source(self):
        target=Path('/opt/ddk-watchtower/argus-normal-observation/recovery/example.py')
        def metadata(path):return SimpleNamespace(st_uid=999 if path==Path('/opt/ddk-watchtower') else 0,
            st_mode=(stat.S_IFREG|0o644)if path==target else(stat.S_IFDIR|0o755),st_size=32,st_nlink=1)
        with mock.patch.object(Path,'lstat',metadata),mock.patch.object(Path,'is_symlink',return_value=False):
            with self.assertRaisesRegex(ValueError,'parent_unprotected'):loader.protected(target)
        safe=Path('/opt/bmes-argus-administration/runtime')/admin.CANDIDATE/'recovery/example.py'
        def root_owned(path):return SimpleNamespace(st_uid=0,st_mode=(stat.S_IFREG|0o644)if path==safe else(stat.S_IFDIR|0o755),st_size=32,st_nlink=1)
        with mock.patch.object(Path,'lstat',root_owned),mock.patch.object(Path,'is_symlink',return_value=False):loader.protected(safe)


class ScopedAdminCleanupTests(unittest.TestCase):
    def setUp(self):
        self.fixture=cleanup_fixtures.AccessCleanupTests();self.fixture.setUp();self.addCleanup(self.fixture.doCleanups)
        f=self.fixture;f.prepare('watchtower');self.folder=f.folder;self.plan=f.plan
        for name,path in {'BASE':f.base,'MARKER':f.base/'control/OBSERVATION_DISABLED'}.items():
            patcher=mock.patch.object(admin,name,path);patcher.start();self.addCleanup(patcher.stop)
        self.binding={'schema_version':1,'role':'watchtower','plan_id':self.plan,'candidate_commit':admin.CANDIDATE,
            'tools_commit':'c'*40,'tools_manifest_sha256':'d'*64,'installed_manifest_sha256':'e'*64}
        (self.folder/'ADMIN-BINDING.json').write_text(json.dumps(self.binding))
        f.manifest.update(candidate_commit=admin.CANDIDATE,cleanup_source_sha256=admin.sha(Path(admin.__file__).read_bytes()),
            machine_sha256=admin.sha(Path('/etc/machine-id').read_bytes()));f.save()
        f.config[cleanup.normal.SECTION].update(candidate_commit=admin.CANDIDATE,disable_file=str(admin.MARKER),
            runtime_source=str(admin.NORMAL_ROOT),mode='observe')
        Path(f.roles['watchtower']['binding']).write_text(json.dumps(f.config))
        self.receipt={'checked':True,'role':'watchtower','candidate_commit':admin.CANDIDATE,'candidate_root':str(admin.MIRROR),
                      **admin.artifact_binding(self.binding)}
        for patcher in (mock.patch.object(admin,'local_binding',return_value=admin.artifact_binding(self.binding)),
            mock.patch.object(admin.os,'geteuid',return_value=0),mock.patch.object(admin.socket,'gethostname',return_value='vps-vii-watchtower'),
            mock.patch.object(admin.pwd,'getpwnam',return_value=SimpleNamespace(pw_uid=999,pw_gid=988,pw_dir='/opt/ddk-watchtower'))):
            patcher.start();self.addCleanup(patcher.stop)

    def run_cleanup(self):return admin.execute_cleanup(self.plan,self.receipt,clock=lambda:1001)

    def test_new_executor_disables_root_marker_and_revokes_only_new_access(self):
        result=self.run_cleanup();f=self.fixture
        self.assertTrue(result['disabled']);self.assertTrue(result['credentials_revoked'],result)
        self.assertTrue(admin.MARKER.exists());self.assertFalse(Path(f.roles['watchtower']['marker']).exists())
        self.assertFalse(Path(f.roles['watchtower']['files'][0]).exists())
        self.assertEqual(Path(f.roles['watchtower']['grant']).read_bytes(),f.oldline)
        value=json.loads(Path(f.roles['watchtower']['binding']).read_bytes())
        self.assertEqual(value['unrelated'],{'preserved':True});self.assertEqual(value[cleanup.normal.SECTION]['mode'],'disabled')
        self.assertEqual(result['access_sha256'],cleanup.core.digest(f.manifest))

    def test_recreated_key_or_grant_is_not_deleted_by_repeated_cleanup(self):
        self.run_cleanup();audit=(self.folder/'CLEANUP-RESULT.json').read_bytes();f=self.fixture
        secret=Path(f.roles['watchtower']['files'][0]);secret.write_bytes(b'newer-owner-key')
        grants=Path(f.roles['watchtower']['grant']);grants.write_bytes(f.oldline+f.newline)
        result=self.run_cleanup();self.assertFalse(result['credentials_revoked'])
        self.assertEqual(secret.read_bytes(),b'newer-owner-key');self.assertEqual(grants.read_bytes(),f.oldline+f.newline)
        self.assertEqual((self.folder/'CLEANUP-RESULT.json').read_bytes(),audit)

    def test_wrong_role_source_machine_or_duration_stops_before_mutation(self):
        for field,value in [('role','argus'),('cleanup_source_sha256','f'*64),('machine_sha256','f'*64),('expires_at',1900)]:
            old=self.fixture.manifest[field];self.fixture.manifest[field]=value;self.fixture.save()
            with self.assertRaises(ValueError):self.run_cleanup()
            self.assertFalse((self.folder/'CLEANUP-CLAIM.json').exists());self.assertFalse(admin.MARKER.exists())
            self.fixture.manifest[field]=old;self.fixture.save()

    def test_old_home_source_or_unverified_loader_does_not_authorize_cleanup(self):
        self.receipt['candidate_root']=str(admin.NORMAL_ROOT)
        with self.assertRaisesRegex(ValueError,'verified_loader_required'):self.run_cleanup()
        self.assertFalse(admin.MARKER.exists())

    def test_newer_plan_or_old_service_marker_binding_blocks_cleanup(self):
        f=self.fixture;path=Path(f.roles['watchtower']['binding']);original=copy.deepcopy(f.config)
        for name,value in [('observation_deployment_id','aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee'),
                           ('disable_file',str(admin.NORMAL_ROOT/'OBSERVATION_DISABLED'))]:
            changed=copy.deepcopy(original);changed[cleanup.normal.SECTION][name]=value;path.write_text(json.dumps(changed))
            with self.assertRaises(ValueError):self.run_cleanup()
            self.assertFalse(admin.MARKER.exists());self.assertTrue(Path(f.roles['watchtower']['files'][0]).exists())

    def test_unknown_cleanup_claim_cannot_be_retried(self):
        (self.folder/'CLEANUP-CLAIM.json').write_text('{}')
        with self.assertRaises(FileExistsError):self.run_cleanup()
        self.assertFalse(admin.MARKER.exists())


class UnprivilegedServiceProofTests(unittest.TestCase):
    def setUp(self):
        self.fixture=provisioning_fixtures.WatchtowerProvisionTests();self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups);f=self.fixture
        self.request={'runtime_manifest_sha256':f.plan['expected_before']['normal_runtime_manifest_sha256'],
            'expected_source_sha256':f.source_manifest,'operational_state':f.p['operational_state'],
            'operational_state_changed_at':f.p['operational_state_changed_at']}

    def test_real_temporary_sqlite_and_all_source_data_are_read_only(self):
        before=admin.DATABASE.read_bytes();result=self.fixture.service_proof(self.request)
        self.assertTrue(result['verified']);self.assertEqual(result['account_uid'],999)
        self.assertTrue(result['root_control_traversable']);self.assertTrue(result['normal_history_empty'])
        self.assertEqual(admin.DATABASE.read_bytes(),before)
        self.assertEqual(set(result),{'verified','account_uid','normal_runtime_manifest_sha256','runtime_sources_sha256',
            'runtime_sources_verified','operational_state','operational_state_changed_at','normal_history_empty',
            'relay_disabled','stop_markers_present','root_control_traversable','root_stop_marker_present'})

    def test_standalone_proof_refuses_root_or_wrong_account(self):
        with self.assertRaisesRegex(ValueError,'account_required'):admin.service_proof(self.request)
        with mock.patch.object(admin.os,'geteuid',return_value=999),mock.patch.object(admin.pwd,'getpwuid',
            return_value=SimpleNamespace(pw_name='astro',pw_dir='/home/astro')):
            with self.assertRaisesRegex(ValueError,'account_drift'):admin.service_proof(self.request)

    def test_root_launcher_drops_uid_before_python_and_never_opens_sqlite(self):
        from recovery import argus_normal_transport
        expected=self.fixture.service_proof(self.request);captured=[]
        actual=admin.run_service_proof
        # The fixture mocks this seam for normal prepare tests; exercise the
        # original function through the descriptor stored on the module source.
        import importlib.util
        spec=importlib.util.spec_from_file_location('proof_only',admin.__file__)
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        def run(argv,**kwargs):captured.append((argv,kwargs));return SimpleNamespace(returncode=0,stdout=json.dumps(expected).encode())
        with mock.patch.object(argus_normal_transport,'bounded_report_run',side_effect=run),\
             mock.patch.object(sqlite3,'connect',side_effect=AssertionError('root-database-read')):
            self.assertEqual(module.run_service_proof(self.request),expected)
        argv,kwargs=captured[0]
        self.assertEqual(argv[:4],['/usr/sbin/runuser','-u','ddk-watchtower','--'])
        self.assertIn('-i',argv);self.assertIn('-E',argv);self.assertIn('-s',argv);self.assertIn('-B',argv)
        self.assertEqual(argv[-1],'--service-proof');self.assertEqual(kwargs['timeout'],8);self.assertEqual(kwargs['output_limit'],4096)
        self.assertEqual(json.loads(kwargs['input']),self.request)

    def test_prior_report_history_and_state_drift_are_explicit_failures(self):
        with sqlite3.connect(admin.DATABASE)as db:db.execute("INSERT INTO argus_normal_closures VALUES ('old','time',1,'old-request')")
        with self.assertRaisesRegex(ValueError,'history_present'):self.fixture.service_proof(self.request)
        with sqlite3.connect(admin.DATABASE)as db:
            db.execute('DELETE FROM argus_normal_closures');db.execute("UPDATE operational_state SET state='TRANSIT'")
        with self.assertRaisesRegex(ValueError,'operational_drift'):self.fixture.service_proof(self.request)


if __name__=='__main__':unittest.main()
