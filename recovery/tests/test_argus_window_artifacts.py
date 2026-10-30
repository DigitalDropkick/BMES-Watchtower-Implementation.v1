"""Offline artifact assertions; no systemd installation or credential creation."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from recovery.deploy import argus_window_artifacts as prepared

PLAN='11111111-2222-4333-8444-555555555555'


class ArtifactTests(unittest.TestCase):
    def test_exact_window_and_absolute_independent_cleanup(self):
        files=prepared.artifacts(PLAN,1800000000,1800000900)
        self.assertEqual(len(files),7)
        window=json.loads(files['WINDOW.json'])
        self.assertEqual(window['cleanup_due_at'],1800000870)
        self.assertFalse(window['armed']);self.assertFalse(window['credentials_created'])
        self.assertEqual(window['mode'],'disabled')
        timers=[v for k,v in files.items() if k.endswith('.timer')]
        self.assertEqual(len(timers),2);self.assertEqual(timers[0],timers[1])
        for timer in timers:
            self.assertIn('OnCalendar=2027-01-15 08:14:30.000000 UTC',timer)
            self.assertIn('Persistent=yes',timer)
            self.assertNotIn('OnBootSec',timer);self.assertNotIn('OnUnitActiveSec',timer)
        for name,service in files.items():
            if name.endswith('.service'):
                self.assertIn('Restart=no',service)
                self.assertIn('RuntimeMaxSec=25s',service)
                self.assertIn('PrivateNetwork=yes',service)
                self.assertIn('--plan-id '+PLAN,service)
                self.assertIn('--execute-scoped-cleanup',service)

    def test_fixed_wrapper_uses_existing_root_access_no_new_sudo_rule(self):
        files=prepared.artifacts(PLAN,1800000000,1800000900)
        self.assertFalse(any('sudoers' in name or name.startswith('90-') for name in files))
        outer=files['bmes-argus-recording-report-v1'];inner=files['bmes-argus-relay-root']
        self.assertIn('SSH_ORIGINAL_COMMAND',outer)
        self.assertIn('[ "$#" -eq 0 ]',outer);self.assertIn('[ "$#" -eq 0 ]',inner)
        self.assertIn('/usr/bin/sudo -n -- /usr/local/libexec/bmes-argus-relay-root',outer)
        self.assertIn('/usr/sbin/runuser -u ddk-watchtower --',inner)
        self.assertIn('/usr/bin/env -i PATH=',inner)
        self.assertNotIn('eval ',outer+inner)
        with tempfile.TemporaryDirectory() as temp:
            for name in ('bmes-argus-recording-report-v1','bmes-argus-relay-root'):
                target=Path(temp)/name;target.write_text(files[name])
                subprocess.run(['/bin/sh','-n',str(target)],check=True,capture_output=True)
                rejected=subprocess.run(['/bin/sh',str(target),'unexpected'],capture_output=True,timeout=2)
                self.assertEqual(rejected.returncode,64)

    def test_scope_rejects_changed_duration_nonfinite_or_noncanonical_identity(self):
        for end in (1800000899,1800000901,1800001800,float('inf'),float('nan')):
            with self.subTest(end=end),self.assertRaises(ValueError):
                prepared.artifacts(PLAN,1800000000,end)
        for plan in ('../bad',PLAN.upper(),'11111111222243338444555555555555'):
            if plan==PLAN:continue
            with self.subTest(plan=plan),self.assertRaises(ValueError):
                prepared.artifacts(plan,1800000000,1800000900)

    def test_cli_is_create_only_and_preserves_existing_output(self):
        with tempfile.TemporaryDirectory() as temp:
            output=Path(temp)/'prepared'
            argv=['python3','-B','-m','recovery.deploy.argus_window_artifacts','--plan-id',PLAN,
                  '--issued-at','1800000000','--expires-at','1800000900','--output',str(output)]
            first=subprocess.run(argv,capture_output=True,text=True,timeout=3)
            self.assertEqual(first.returncode,0,first.stderr)
            self.assertTrue(json.loads(first.stdout)['prepared_only'])
            before={str(p.relative_to(output)):p.read_bytes() for p in output.rglob('*') if p.is_file()}
            second=subprocess.run(argv,capture_output=True,text=True,timeout=3)
            self.assertNotEqual(second.returncode,0)
            self.assertEqual(before,{str(p.relative_to(output)):p.read_bytes() for p in output.rglob('*') if p.is_file()})


if __name__=='__main__':unittest.main()
