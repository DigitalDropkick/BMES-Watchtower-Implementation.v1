"""Offline artifact assertions; no systemd installation or credential creation."""
import json
import hashlib
from pathlib import Path
import stat
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

from recovery.deploy import argus_window_artifacts as prepared
from recovery import argus_access_cleanup as cleanup
from recovery import boot_inventory as core

PLAN='11111111-2222-4333-8444-555555555555'


class ArtifactTests(unittest.TestCase):
    def watchdog(self):
        source=prepared.artifacts(PLAN,1800000000,1800000900)
        name='bmes-argus-access-cleanup-111111112222'
        files={suffix:source['argus/'+name+suffix] for suffix in ('.timer','.service')}
        def props(suffix):
            return {'Id':name+suffix,'LoadState':'loaded','FragmentPath':'/etc/systemd/system/'+name+suffix,
                'DropInPaths':'','NeedDaemonReload':'no','Transient':'no'}
        timer={**props('.timer'),'ActiveState':'active','SubState':'waiting','Result':'success',
            'Unit':name+'.service','Triggers':name+'.service','UnitFileState':'enabled','Persistent':'yes',
            'AccuracyUSec':'1s','RandomizedDelayUSec':'0','LastTriggerUSecMonotonic':'0',
            'TimersCalendar':'{ OnCalendar=2027-01-15 08:14:30 UTC ; next_elapse=@1800000870 }'}
        service={**props('.service'),'ActiveState':'inactive','SubState':'dead','Result':'success',
            'User':'root','MainPID':'0','InvocationID':'','ExecMainStartTimestampMonotonic':'0'}
        return files,timer,service

    def verify(self,files,timer,service,now=1800000010):
        return prepared.verify_watchdog('argus',PLAN,1800000000,1800000900,'c'*64,files,timer,service,now)

    def test_watchdog_receipt_binds_actual_source_scope_and_fixed_deadline(self):
        result=self.verify(*self.watchdog())
        self.assertTrue(result['armed']);self.assertEqual(result['role'],'argus')
        self.assertEqual(result['access_sha256'],'c'*64)
        self.assertEqual(result['cleanup_due_at'],1800000870)
        self.assertEqual(result['expires_at'],1800000900)

    def test_watchdog_rejects_inactive_overridden_used_or_changed_deadline(self):
        for target,key,value in [('timer','ActiveState','inactive'),('timer','DropInPaths','/unreviewed.conf'),
                ('timer','NeedDaemonReload','yes'),('timer','Unit','other.service'),
                ('timer','Transient','yes'),('timer','LastTriggerUSecMonotonic','123'),
                ('timer','TimersCalendar','{ OnCalendar=* ; next_elapse=@1800000900 }'),
                ('timer','TimersCalendar','{ OnCalendar=* ; next_elapse=@1800000870 } { OnCalendar=* ; next_elapse=@1800000900 }'),
                ('service','ActiveState','active'),('service','InvocationID','a'*32),
                ('service','FragmentPath','/run/systemd/transient/other.service')]:
            files,timer,service=self.watchdog()
            (timer if target=='timer' else service)[key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):self.verify(files,timer,service)
        files,timer,service=self.watchdog();files['.service']+='\n# changed\n'
        with self.assertRaisesRegex(ValueError,'source_drift'):self.verify(files,timer,service)
        with self.assertRaisesRegex(ValueError,'window_unavailable'):self.verify(*self.watchdog(),now=1800000865)

    def test_same_short_prefix_different_full_plan_cannot_pass_source_attestation(self):
        files,timer,service=self.watchdog()
        other='11111111-2222-4333-8444-999999999999'
        with self.assertRaisesRegex(ValueError,'source_drift'):
            prepared.verify_watchdog('argus',other,1800000000,1800000900,'c'*64,files,timer,service,1800000010)

    def observed(self, *, supplied=None, binding_failure=False, drift=False):
        files,timer,service=self.watchdog();machine=b'synthetic-machine\n'
        manifest={**cleanup.DEFAULT_MANIFEST,'mode':'revoke','policy_status':'APPROVED','approval':True,
            'role':'argus','plan_id':PLAN,'candidate_commit':prepared.CANDIDATE,
            'issued_at':1800000000,'expires_at':1800000900,'collector_sha256':'d'*64,
            'machine_sha256':hashlib.sha256(machine).hexdigest(),'cleanup_source_sha256':'e'*64,
            'new_files':[{'path':path,'sha256':'f'*64,'absent_before':True} for path in cleanup.ROLES['argus']['files']]}
        read=[manifest,{**manifest,'collector_sha256':'b'*64}] if drift else [manifest,manifest]
        def metadata(path):
            return SimpleNamespace(st_mode=(stat.S_IFREG|0o644 if path.suffix in ('.timer','.service') else stat.S_IFDIR|0o755),
                st_uid=0,st_nlink=1,st_size=100)
        def raw(path):
            if str(path)=='/etc/machine-id':return machine
            return files[path.suffix].encode()
        def run(argv,**kwargs):
            self.assertEqual(kwargs['env']['TZ'],'UTC');self.assertEqual(argv[2],'--timestamp=unix')
            props=timer if argv[3].endswith('.timer') else service
            return SimpleNamespace(returncode=0,stdout='\n'.join(k+'='+v for k,v in props.items()))
        with mock.patch.object(prepared.os,'geteuid',return_value=0),\
             mock.patch.object(cleanup,'read_json',side_effect=read),\
             mock.patch.object(cleanup,'current_binding',side_effect=ValueError('drift') if binding_failure else None) as binding,\
             mock.patch.object(Path,'lstat',metadata),mock.patch.object(Path,'is_symlink',return_value=False),\
             mock.patch.object(Path,'read_bytes',raw),mock.patch.object(prepared.subprocess,'run',side_effect=run) as runner:
            result=prepared.observe_watchdog('argus',PLAN,1800000000,1800000900,
                supplied or core.digest(manifest),clock=lambda:1800000010)
            self.assertEqual(binding.call_count,2);self.assertEqual(runner.call_count,2)
            return result

    def test_actual_observer_checks_manifest_machine_and_current_binding_twice(self):
        result=self.observed()
        self.assertTrue(result['actual_access_verified'])
        self.assertTrue(result['actual_current_binding_verified'])

    def test_actual_observer_does_not_echo_an_unverified_digest_or_drift(self):
        with self.assertRaisesRegex(ValueError,'actual_access_binding_changed'):self.observed(supplied='a'*64)
        with self.assertRaisesRegex(ValueError,'drift'):self.observed(binding_failure=True)
        with self.assertRaisesRegex(ValueError,'actual_access_binding_changed'):self.observed(drift=True)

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
                if name.startswith('argus/'):
                    self.assertIn('--plan-id '+PLAN,service)
                    self.assertIn('--execute-scoped-cleanup',service)
                else:self.assertIn('ExecStart=/usr/bin/false',service)

    def test_fixed_wrapper_uses_existing_root_access_no_new_sudo_rule(self):
        files=prepared.artifacts(PLAN,1800000000,1800000900)
        self.assertFalse(any('sudoers' in name or name.startswith('90-') for name in files))
        outer=files['bmes-argus-recording-report-v1'];inner=files['bmes-argus-relay-root']
        self.assertIn('SSH_ORIGINAL_COMMAND',outer)
        self.assertIn('[ "$#" -eq 0 ]',outer);self.assertIn('[ "$#" -eq 0 ]',inner)
        self.assertIn('/usr/bin/sudo -n -- /usr/local/libexec/bmes-argus-relay-root',outer)
        self.assertIn('/usr/sbin/runuser -u ddk-watchtower --',inner)
        self.assertIn('/usr/bin/env -i --chdir=/opt/ddk-watchtower/argus-normal-observation PATH=',inner)
        self.assertNotIn('\ncd /opt/ddk-watchtower',inner)
        self.assertIn('/var/lib/bmes-argus-observation/control/OBSERVATION_DISABLED',inner)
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
