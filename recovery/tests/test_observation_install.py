"""Installer account-boundary regressions; no live users, sudoers or keys."""
import os
from pathlib import Path
import subprocess
import tempfile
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
