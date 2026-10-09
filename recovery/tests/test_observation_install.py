"""Installer account-boundary regressions; no live users, sudoers or keys."""
import os
import json
from pathlib import Path
import subprocess
import tempfile
import sys
import unittest
from unittest.mock import patch

from recovery.deploy import observation_install as install


class WrapperBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup)
        self.base=Path(self.t.name);self.root=self.base/'private-root';self.root.mkdir(mode=0o700)
        self.directory=self.root/'observation-windows'/'sentry-observation-20261009-0356';self.directory.mkdir(parents=True)
        self.public=self.base/'public-libexec'

    def test_public_ssh_gate_is_outside_private_runtime_ancestor(self):
        with patch.object(install,'WRAPPERS',self.public),patch.object(install.subprocess,'run',return_value=subprocess.CompletedProcess([],126)),patch.object(install,'run',return_value='') as runtime:
            result=install.stage_wrappers(self.root,self.directory)
        public=Path(result['public_wrapper']);private=Path(result['private_relay'])
        self.assertFalse(public.is_relative_to(self.root));self.assertTrue(private.is_relative_to(self.root))
        self.assertEqual(public.stat().st_mode & 0o777,0o755)
        runtime.assert_called_once_with(['sudo','-n','-u','ddk-watchtower','/usr/bin/test','-x',str(private)])

    def test_actual_shell_rejects_other_commands_before_sudo(self):
        outer,_=install.wrapper_texts(self.root,self.directory)
        p=self.base/'gate';p.write_text(outer);p.chmod(0o755)
        for command in ('','sh','bmes-sentry-recording-report-v1; touch unwanted'):
            result=subprocess.run([str(p)],env={'PATH':'/usr/bin:/bin','SSH_ORIGINAL_COMMAND':command},capture_output=True)
            self.assertEqual(result.returncode,126);self.assertEqual(result.stderr,b'')

    def test_inaccessible_gate_stops_staging_before_credentials(self):
        with patch.object(install,'WRAPPERS',self.public),patch.object(install.subprocess,'run',return_value=subprocess.CompletedProcess([],1)),patch.object(install,'run') as runtime:
            with self.assertRaisesRegex(ValueError,'SSH account'):install.stage_wrappers(self.root,self.directory)
        runtime.assert_not_called();self.assertFalse((self.directory/'WINDOW.json').exists());self.assertFalse((self.directory/'report.secret').exists())

    def test_no_permission_widening_or_arbitrary_relay(self):
        outer,inner=install.wrapper_texts(self.root,self.directory)
        self.assertIn('sudo -n -u ddk-watchtower '+str(self.directory/'report-relay'),outer)
        self.assertNotIn('$@',outer+inner);self.assertNotIn('chmod',outer+inner)
        self.assertNotIn('eval',outer+inner);self.assertEqual(outer.count('SSH_ORIGINAL_COMMAND'),1)

    def test_different_existing_relay_is_preserved(self):
        relay=self.directory/'report-relay';relay.write_text('owner work')
        with patch.object(install,'WRAPPERS',self.public):
            with self.assertRaisesRegex(ValueError,'different existing relay'):install.stage_wrappers(self.root,self.directory)
        self.assertEqual(relay.read_text(),'owner work')


class ExistingInstallationTests(unittest.TestCase):
    def test_sampler_is_in_sentry_scope_only_and_cannot_be_omitted(self):
        self.assertIn('recovery/active_video.py',install.source_names('sentry'))
        self.assertNotIn('recovery/active_video.py',install.source_names('watchtower'))
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);directory=root/'new-window'
            for name in ('DISABLED','OBSERVATION_DISABLED','OBSERVATION_CLOSED'):(root/name).touch()
            payload={'sources':{n:'source' for n in install.SOURCES},'expected':{}}
            with patch.object(install,'identity',return_value=('sentry',root,directory,None)):
                with self.assertRaisesRegex(ValueError,'source scope'):install.stage('test',payload)
                payload['sources']['recovery/active_video.py']='sampler'
                with self.assertRaisesRegex(ValueError,'source hashes'):install.stage('test',payload)
            self.assertFalse(directory.exists())

    def test_sentry_sampler_replacement_is_hash_guarded_and_does_not_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);directory=root/'new-window';staged=directory/'staged';staged.mkdir(parents=True)
            names=install.source_names('sentry')
            for name in names:
                live=root/name;live.parent.mkdir(parents=True,exist_ok=True);live.write_text('original')
                candidate=staged/name;candidate.parent.mkdir(parents=True,exist_ok=True)
                candidate.write_text('reviewed sampler' if name=='recovery/active_video.py' else 'original')
            meta={'prechange_hashes':{str(root/n):install.w.digest(root/n) for n in names},
                  'candidate_hashes':{n:install.w.digest(staged/n) for n in names},'commit':'reviewed'}
            (directory/'STAGED.json').write_text(json.dumps(meta));(directory/'DISABLED').touch()
            with patch.object(install,'identity',return_value=('sentry',root,directory,None)),patch.object(install,'run') as run:
                (root/'recovery/active_video.py').write_text('intervening owner work')
                with self.assertRaisesRegex(ValueError,'drift since backup'):install.install('test')
                self.assertEqual((root/'recovery/active_video.py').read_text(),'intervening owner work')
                (root/'recovery/active_video.py').write_text('original')
                (directory/'WINDOW.json').touch()
                with self.assertRaisesRegex(ValueError,'after window claim'):install.install('test')
                (directory/'WINDOW.json').unlink()  # Temporary test fixture only.
                result=install.install('test')
            run.assert_not_called()
            self.assertEqual(result['changed_files'],[str(root/'recovery/active_video.py')])
            self.assertEqual(result['installed_hashes'][str(root/'recovery/active_video.py')],meta['candidate_hashes']['recovery/active_video.py'])
            self.assertTrue(result['observation_disabled']);self.assertEqual(result['refreshed'],[])

    def test_receiver_patch_accepts_only_one_known_call(self):
        old='normal.reject_regression(conn, payload)'
        new='normal.reject_regression(conn, payload, normal_policy)'
        self.assertEqual(install.receiver_candidate(old),new)
        self.assertEqual(install.receiver_candidate(new),new)
        for text in ('unrelated code',old+'\n'+new,new+'\n'+new):
            with self.assertRaisesRegex(ValueError,'transaction call mismatch'):
                install.receiver_candidate(text)

    def test_identical_live_sources_do_not_replace_or_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);directory=root/'window';staged=directory/'staged';staged.mkdir(parents=True)
            receiver=root/'receiver.py';receiver.write_text('receiver')
            targets={n:root/n for n in install.SOURCES}
            targets['field_report_receiver.py']=receiver
            for name,target in targets.items():
                target.parent.mkdir(parents=True,exist_ok=True)
                if not target.exists():target.write_text('source')
                candidate=staged/name;candidate.parent.mkdir(parents=True,exist_ok=True);candidate.write_bytes(target.read_bytes())
            meta={'prechange_hashes':{str(p):install.w.digest(p) for p in targets.values()},
                  'candidate_hashes':{n:install.w.digest(staged/n) for n in install.SOURCES},
                  'candidate_receiver_hash':install.w.digest(staged/'field_report_receiver.py'),
                  'binding':{},'commit':'candidate'}
            (directory/'STAGED.json').write_text(json.dumps(meta));(directory/'DISABLED').touch()
            inodes={str(p):p.stat().st_ino for p in targets.values()}
            with patch.object(install,'identity',return_value=('watchtower',root,directory,None)),patch.object(install,'RECEIVER',receiver),patch.object(install,'assert_setup'),patch.object(install,'run') as run:
                result=install.install('test')
            run.assert_not_called();self.assertEqual(result['changed_files'],[]);self.assertEqual(result['refreshed'],[])
            self.assertEqual(inodes,{str(p):p.stat().st_ino for p in targets.values()})

    def test_new_task_configuration_isolated_and_bounded(self):
        config={'window_id':'sentry-observation-20261009-1218',
                'acknowledged_at':'2026-10-09T12:18:05+00:00',
                'task_deadline':'2026-10-09T16:18:05+00:00',
                'audit_directory':'.local/test-new-window','binding':{'cycle_id':'new'}}
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'task.json'
            def probe(value):
                p.write_text(json.dumps(value))
                return subprocess.run([sys.executable,'-B','-c',
                    'from recovery.deploy import observation_operator as op;print(op.WINDOW_ID);print(op.LOCAL);print(op.DIRS)'],
                    env={**os.environ,'BMES_OBSERVATION_TASK_FILE':str(p)},capture_output=True,text=True)
            result=probe(config)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertIn(config['window_id'],result.stdout);self.assertNotIn('0356',result.stdout)
            self.assertNotEqual(probe({**config,'task_deadline':'2026-10-09T16:18:06+00:00'}).returncode,0)
            self.assertNotEqual(probe({**config,'audit_directory':'/tmp/outside-project'}).returncode,0)
