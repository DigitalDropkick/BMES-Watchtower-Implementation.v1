"""Real temporary-file revocation, synthetic keys only; no host/production I/O."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import uuid
from unittest import mock

from recovery import argus_access_cleanup as cleanup
from recovery.tests.test_boot_inventory import opaque


class AccessCleanupTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.base=Path(self.temp.name);(self.base/'control').mkdir()
        self.plan=str(uuid.uuid4());self.folder=self.base/'access'/self.plan;self.folder.mkdir(parents=True)
        self.roles=copy.deepcopy(cleanup.ROLES)
        for role in self.roles:
            root=self.base/role;root.mkdir();(root/'ssh').mkdir()
            self.roles[role].update(binding=str(root/'binding.json'),marker=str(root/'OBSERVATION_DISABLED'),
                files=tuple(str(root/('credential-'+str(n))) for n in range(3 if role=='argus' else 1)),
                grant=str(root/'ssh/authorized_keys') if role=='watchtower' else None)
        for patcher in (mock.patch.object(cleanup,'BASE',self.base),mock.patch.object(cleanup,'ROLES',self.roles),
                        mock.patch.object(cleanup,'protected'),mock.patch.object(cleanup,'protected_credential_parent'),
                        mock.patch.object(cleanup.os,'chown')):
            patcher.start();self.addCleanup(patcher.stop)

    def prepare(self,role):
        spec=self.roles[role]
        self.manifest={**cleanup.DEFAULT_MANIFEST,'mode':'revoke','policy_status':'APPROVED','approval':True,
            'role':role,'plan_id':self.plan,'candidate_commit':'a'*40,'issued_at':100,'expires_at':1000,
            'collector_sha256':opaque('collector'),'machine_sha256':opaque('machine'),'cleanup_source_sha256':opaque('source'),'new_files':[],'grants':[]}
        for name in spec['files']:
            raw=b'SYNTHETIC-NOT-A-REAL-CREDENTIAL';Path(name).write_bytes(raw)
            self.manifest['new_files'].append({'path':name,'sha256':hashlib.sha256(raw).hexdigest(),'absent_before':True})
        if spec['grant']:
            self.newline=('restrict,from="100.69.40.117",command="/usr/local/libexec/bmes-argus-recording-report-v1" '
                          'ssh-ed25519 AAAASYNTHETIC bmes-argus-observation:'+self.plan+'\n').encode()
            self.oldline=b'ssh-ed25519 OLD-SYNTHETIC preserved-operator-and-sentry\n'
            Path(spec['grant']).write_bytes(self.oldline+self.newline)
            self.manifest['grants']=[{'path':spec['grant'],'line_sha256':hashlib.sha256(self.newline.rstrip()).hexdigest(),'absent_before':True}]
        p={'system':'argus-ser5','observation_deployment_id':self.plan,'candidate_commit':'a'*40,
            'observation_issued_at':100,'observation_expires_at':1000,'collector_sha256':opaque('collector')}
        self.config={'normal_policy':p} if role=='argus' else {cleanup.normal.SECTION:p,'unrelated':{'preserved':True}}
        Path(spec['binding']).write_text(json.dumps(self.config));self.save()

    def save(self): (self.folder/'ACCESS.json').write_text(json.dumps(self.manifest))

    def run_cleanup(self,role):return cleanup.cleanup(role,self.plan,clock=lambda:1001)

    def test_inactive_template_matches_exact_manifest_schema(self):
        template=json.loads((Path(cleanup.__file__).parent/'config/argus-access-cleanup-disabled.json').read_text())
        self.assertEqual(template,cleanup.DEFAULT_MANIFEST)
        self.assertEqual(template['mode'],'disabled');self.assertFalse(template['approval'])

    def test_argus_removes_only_three_exact_new_files_and_retains_audit_config(self):
        self.prepare('argus');extra=self.base/'argus'/'preserved';extra.write_text('old')
        original=Path(self.roles['argus']['binding']).read_bytes()
        result=self.run_cleanup('argus')
        self.assertTrue(result['credentials_revoked']);self.assertTrue(result['disabled'])
        self.assertTrue(all(not Path(p).exists() for p in self.roles['argus']['files']))
        self.assertEqual(extra.read_text(),'old')
        expected=json.loads(original);expected['mode']='disabled'
        self.assertEqual(json.loads(Path(self.roles['argus']['binding']).read_bytes()),expected)
        self.assertTrue((self.folder/'ACCESS.json').exists());self.assertTrue((self.folder/'CLEANUP-RESULT.json').exists())
        again=self.run_cleanup('argus');self.assertTrue(again['credentials_revoked'])
        self.assertTrue(again['retained_result_unchanged'])
        self.assertEqual(again['current_verification_problems'],[])

    def test_watchtower_removes_exact_added_line_and_secret_preserves_other_grants(self):
        self.prepare('watchtower')
        with mock.patch.object(cleanup.os,'chown'):
            result=self.run_cleanup('watchtower')
        self.assertTrue(result['credentials_revoked'],result)
        self.assertEqual(Path(self.roles['watchtower']['grant']).read_bytes(),self.oldline)
        self.assertFalse(Path(self.roles['watchtower']['files'][0]).exists())
        stored=json.loads(Path(self.roles['watchtower']['binding']).read_bytes())
        self.assertEqual(stored['unrelated'],{'preserved':True})
        self.assertEqual(stored[cleanup.normal.SECTION]['mode'],'disabled')

    def test_changed_credential_is_retained_and_cleanup_not_claimed_complete(self):
        self.prepare('argus');changed=Path(self.roles['argus']['files'][0]);changed.write_text('newer-owner-key')
        result=self.run_cleanup('argus')
        self.assertFalse(result['credentials_revoked']);self.assertTrue(result['disabled'])
        self.assertEqual(changed.read_text(),'newer-owner-key')

    def test_newer_observation_binding_prevents_old_disable_or_revocation(self):
        self.prepare('argus');self.config['normal_policy']['observation_deployment_id']=str(uuid.uuid4())
        Path(self.roles['argus']['binding']).write_text(json.dumps(self.config))
        with self.assertRaisesRegex(ValueError,'current_scope_drift'):self.run_cleanup('argus')
        self.assertTrue(all(Path(p).exists() for p in self.roles['argus']['files']))
        self.assertFalse(Path(self.roles['argus']['marker']).exists())
        self.assertFalse((self.folder/'CLEANUP-CLAIM.json').exists())

    def test_prior_sentry_or_operator_grant_hash_cannot_be_revoked(self):
        self.prepare('watchtower')
        self.manifest['grants'][0]['line_sha256']=hashlib.sha256(self.oldline.rstrip()).hexdigest();self.save()
        result=self.run_cleanup('watchtower')
        self.assertFalse(result['credentials_revoked'])
        self.assertEqual(Path(self.roles['watchtower']['grant']).read_bytes(),self.oldline+self.newline)

    def test_duplicate_new_grant_is_conflict_and_file_not_rewritten(self):
        self.prepare('watchtower');Path(self.roles['watchtower']['grant']).write_bytes(self.oldline+self.newline*2)
        result=self.run_cleanup('watchtower');self.assertFalse(result['credentials_revoked'])
        self.assertEqual(Path(self.roles['watchtower']['grant']).read_bytes(),self.oldline+self.newline*2)

    def test_absent_before_missing_extra_file_or_wrong_role_rejects_before_marker(self):
        self.prepare('argus');self.manifest['new_files'][0]['absent_before']=False;self.save()
        with self.assertRaisesRegex(ValueError,'file_scope_invalid'):self.run_cleanup('argus')
        self.assertFalse(Path(self.roles['argus']['marker']).exists())
        self.manifest['new_files'][0]['absent_before']=True;self.manifest['new_files'][0]['path']='/unrelated';self.save()
        with self.assertRaisesRegex(ValueError,'file_scope_invalid'):self.run_cleanup('argus')

    def test_symlink_credential_or_parent_is_not_followed(self):
        self.prepare('argus');path=Path(self.roles['argus']['files'][0]);path.unlink()
        preserved=self.base/'preserved-key';preserved.write_text('old');path.symlink_to(preserved)
        result=self.run_cleanup('argus');self.assertFalse(result['credentials_revoked'])
        self.assertEqual(preserved.read_text(),'old');self.assertTrue(path.is_symlink())

    def test_consumed_cleanup_claim_cannot_automatically_retry_unknown_deletion(self):
        self.prepare('argus');(self.folder/'CLEANUP-CLAIM.json').write_text('{}')
        with self.assertRaises(FileExistsError):self.run_cleanup('argus')
        self.assertTrue(all(Path(p).exists() for p in self.roles['argus']['files']))

    def test_near_match_source_address_is_not_the_fixed_argus_grant(self):
        self.prepare('watchtower')
        wrong=self.newline.replace(b'100.69.40.117',b'100*69*40*117')
        Path(self.roles['watchtower']['grant']).write_bytes(self.oldline+wrong)
        self.manifest['grants'][0]['line_sha256']=hashlib.sha256(wrong.rstrip()).hexdigest();self.save()
        result=self.run_cleanup('watchtower');self.assertFalse(result['credentials_revoked'])
        self.assertEqual(Path(self.roles['watchtower']['grant']).read_bytes(),self.oldline+wrong)

    def test_replaced_writable_home_parent_does_not_claim_current_credential_removed(self):
        self.prepare('argus');item=self.manifest['new_files'][0];path=Path(item['path'])
        original=cleanup.os.unlink
        def swapped(name,*,dir_fd):
            original(name,dir_fd=dir_fd)
            path.parent.rename(path.parent.with_name('retained-old-parent'))
            path.parent.mkdir();path.write_text('new-current-credential')
        with mock.patch.object(cleanup.os,'unlink',side_effect=swapped):
            with self.assertRaisesRegex(ValueError,'parent_replaced'):cleanup.remove_new_file(item)
        self.assertEqual(path.read_text(),'new-current-credential')

    def test_replaced_authorized_keys_parent_retains_uncertain_grant(self):
        self.prepare('watchtower');item=self.manifest['grants'][0];path=Path(item['path'])
        actual=cleanup.revoke_line
        def swapped(where,digest):
            result=actual(where,digest)
            path.parent.rename(path.parent.with_name('old-ssh'));path.parent.mkdir()
            path.write_bytes(self.oldline+self.newline)
            return result
        with mock.patch.object(cleanup,'revoke_line',side_effect=swapped):
            with self.assertRaisesRegex(ValueError,'parent_replaced'):cleanup.remove_new_grant(item,self.plan)
        self.assertEqual(path.read_bytes(),self.oldline+self.newline)

    def test_repeat_checks_restored_credentials_without_rewriting_original_outcome(self):
        self.prepare('argus');result=self.run_cleanup('argus')
        audit=(self.folder/'CLEANUP-RESULT.json').read_bytes()
        restored=Path(self.roles['argus']['files'][0]);restored.write_text('restored-secret-fixture')
        repeated=self.run_cleanup('argus')
        self.assertFalse(repeated['credentials_revoked'])
        self.assertIn('credential_present_after_retained_cleanup',repeated['current_verification_problems'])
        self.assertEqual(restored.read_text(),'restored-secret-fixture')
        self.assertEqual((self.folder/'CLEANUP-RESULT.json').read_bytes(),audit)
        self.assertTrue(result['credentials_revoked'])

    def test_repeat_checks_restored_grant_without_mutating_it(self):
        self.prepare('watchtower');self.run_cleanup('watchtower')
        path=Path(self.roles['watchtower']['grant']);path.write_bytes(self.oldline+self.newline)
        repeated=self.run_cleanup('watchtower')
        self.assertFalse(repeated['credentials_revoked'])
        self.assertIn('grant_present_after_retained_cleanup',repeated['current_verification_problems'])
        self.assertEqual(path.read_bytes(),self.oldline+self.newline)

    def test_disabled_access_manifest_does_not_read_binding_or_modify_state(self):
        self.prepare('argus');self.manifest['mode']='disabled';self.save()
        with mock.patch.object(cleanup,'current_binding',side_effect=AssertionError):result=self.run_cleanup('argus')
        self.assertFalse(result['credentials_revoked']);self.assertFalse((self.folder/'CLEANUP-CLAIM.json').exists())


if __name__=='__main__':unittest.main()
