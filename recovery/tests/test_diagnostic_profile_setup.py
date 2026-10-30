"""Synthetic state and fake subprocess; no host credential or SDK writes."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
import uuid
from unittest.mock import Mock, patch

from recovery import diagnostic_profile_setup as setup


def fixture():
    config = {'gateway': {'bind': 'loopback', 'port': 18789,
                         'auth': {'mode': 'token', 'token': 'SYNTHETIC-GATEWAY'}},
              'agents': {'defaults': {'heartbeat': {'every': '6h'}},
                         'entries': {'main': {'heartbeat': {}}, 'bmes-diagnostic': {
                             'agentDir': '/home/bmesecurity/.openclaw/agents/bmes-diagnostic/agent',
                             'workspace': '/home/bmesecurity/.openclaw/workspace-bmes-diagnostic',
                             'model': {'primary': 'anthropic/claude-sonnet-5-5', 'fallbacks': []},
                             'tools': {'deny': ['*']}, 'heartbeat': {'every': '0m'}}}}}
    raw = json.dumps(config).encode()
    plan = dict(schema=1, system='argus-ser5', approval=True, policy_status='APPROVED',
                profile_id=setup.PROFILE, session_id=str(uuid.uuid4()), lifecycle_revision=str(uuid.uuid4()),
                gateway_config_sha256=hashlib.sha256(raw).hexdigest(), owner_selection_sha256='a'*64)
    entry = dict(sessionId=plan['session_id'], lifecycleRevision=plan['lifecycle_revision'],
                 providerOverride='anthropic', modelOverride='claude-sonnet-5-5', modelOverrideSource='user',
                 agentRuntimeOverride='openclaw', sendPolicy='deny', inheritedToolPolicyVersion=1,
                 inheritedToolDeny=['*'], toolOverrides={'webSearch': False})
    return plan, raw, entry, {'version': 1, 'profiles': {}}, {}, {'profiles': {}}, ({'profiles': {}}, {})


class ProfileSetupTests(unittest.TestCase):
    def test_prekey_restrictions_allow_missing_dedicated_profile_pin(self):
        facts = setup.verify_setup_snapshot(*fixture())
        self.assertEqual(facts['system'], 'argus-ser5')
        self.assertFalse(facts['profile_exists'])
        self.assertNotIn('SYNTHETIC-GATEWAY', json.dumps(facts))

    def test_wrong_host_profile_pin_and_lost_restrictions_rejected(self):
        for field, value in [('sendPolicy', 'allow'), ('inheritedToolDeny', []),
                             ('authProfileOverride', 'anthropic:manual'), ('modelOverrideSource', 'auto')]:
            values = list(fixture()); values[2][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                setup.verify_setup_snapshot(*values)
        values = list(fixture()); values[0]['system'] = 'sentry-ser5'
        with self.assertRaises(ValueError): setup.verify_setup_snapshot(*values)

    def test_global_config_shared_profile_and_global_order_fail_closed(self):
        values = list(fixture()); values[1] += b' '
        with self.assertRaises(ValueError): setup.verify_setup_snapshot(*values)
        values = list(fixture()); values[5]['profiles'][setup.PROFILE] = {'type': 'api_key'}
        with self.assertRaises(ValueError): setup.verify_setup_snapshot(*values)
        values = list(fixture()); config = json.loads(values[1]); config['auth'] = {'order': {'anthropic': [setup.PROFILE]}}
        values[1] = json.dumps(config).encode(); values[0]['gateway_config_sha256'] = hashlib.sha256(values[1]).hexdigest()
        with self.assertRaises(ValueError): setup.verify_setup_snapshot(*values)

    def test_profile_postconditions_expose_only_digest_and_preserve_baseline(self):
        values = list(fixture()); before = setup.verify_setup_snapshot(*values)
        values[3]['profiles'][setup.PROFILE] = {'type': 'api_key', 'provider': 'anthropic', 'key': 'SYNTHETIC-KEY-ONLY'}
        values[4] = {'version': 1, 'order': {'anthropic': [setup.PROFILE]}}
        after = setup.verify_setup_snapshot(*values)
        self.assertTrue(after['profile_valid']); self.assertTrue(after['order_correct'])
        for field in ('shared_sha256', 'main_sha256', 'other_local_sha256', 'other_state_sha256', 'session_sha256'):
            self.assertEqual(before[field], after[field])
        self.assertNotIn('SYNTHETIC-KEY-ONLY', json.dumps(after))

    def test_checks_precede_hidden_prompt_and_secret_is_only_child_stdin(self):
        events = []; secret = 'SYNTHETIC-KEY-ONLY'
        def inspect(root, phase): events.append('inspect')
        def prompt(message): events.append('prompt'); return secret
        def run(argv, **kwargs):
            events.append('run'); self.assertNotIn(secret, repr(argv)); self.assertNotIn(secret, repr(kwargs['env']))
            self.assertEqual(kwargs['input'], secret)
            return SimpleNamespace(returncode=0, stdout=json.dumps({'status': 'profile-created-disabled', 'profile_id': setup.PROFILE}))
        with patch('sys.stdin.isatty', return_value=True), patch('sys.stderr.isatty', return_value=True):
            result = setup.enter_key(Path('/synthetic/root'), inspect=inspect, prompt=prompt, run=run)
        self.assertEqual(events, ['inspect', 'prompt', 'run'])
        self.assertEqual(result['status'], 'profile-created-disabled')

    def test_non_tty_or_failed_preflight_never_asks_for_key(self):
        prompt = Mock(); run = Mock()
        with patch('sys.stdin.isatty', return_value=False), self.assertRaises(ValueError):
            setup.enter_key(Path('/synthetic'), inspect=Mock(), prompt=prompt, run=run)
        with patch('sys.stdin.isatty', return_value=True), patch('sys.stderr.isatty', return_value=True), self.assertRaises(ValueError):
            setup.enter_key(Path('/synthetic'), inspect=Mock(side_effect=ValueError('blocked')), prompt=prompt, run=run)
        prompt.assert_not_called(); run.assert_not_called()

    def test_failure_output_does_not_forward_secret_or_child_diagnostics(self):
        output = io.StringIO()
        with patch('sys.argv', ['setup']), patch.object(setup, 'enter_key', side_effect=ValueError('SYNTHETIC-KEY-ONLY')), contextlib.redirect_stdout(output):
            self.assertEqual(setup.main(), 1)
        self.assertNotIn('SYNTHETIC', output.getvalue())
        self.assertEqual(json.loads(output.getvalue())['status'], 'blocked-or-unknown')

    def test_symlink_is_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d); target = root/'target'; target.write_text('nonsecret'); link = root/'link'; link.symlink_to(target)
            with self.assertRaises(ValueError): setup.safe_path(link)

    def test_registration_and_session_receipts_preserved_without_accepting_allowances(self):
        names = ['REGISTRATION-RESERVATION.json', 'REGISTRATION-RESULT.json',
                 'session-setup-'+str(uuid.uuid4())+'-create.result.json',
                 'session-setup-'+str(uuid.uuid4())+'-pin.claim.json']
        for name in names:
            self.assertTrue(setup.allowed_state_file(name, 'before'))
        for name in ['diagnostics.sqlite3', 'SMOKE-RESERVATION.json', 'invocation.json',
                     'PROFILE-SETUP-CLAIM.json', 'PROFILE-SETUP-RESULT.json']:
            self.assertFalse(setup.allowed_state_file(name, 'before'))
        self.assertTrue(setup.allowed_state_file('PROFILE-SETUP-CLAIM.json', 'staged'))
        self.assertTrue(setup.allowed_state_file('PROFILE-SETUP-RESULT.json', 'after'))

    def test_private_npm_group_keeps_same_writer_boundary(self):
        file = Path('/home/runtime/npm/source.mjs')
        def metadata(p):
            owner = 1000 if str(p).startswith('/home/runtime') else 0
            return SimpleNamespace(st_uid=owner, st_gid=owner,
                                   st_mode=0o664 if p == file else 0o775 if owner else 0o755)
        with patch.object(setup.os, 'geteuid', return_value=1000), patch.object(setup.os, 'getegid', return_value=1000), \
             patch.object(setup.pwd, 'getpwuid', return_value=SimpleNamespace(pw_name='runtime')), \
             patch.object(setup.pwd, 'getpwall', return_value=[SimpleNamespace(pw_name='runtime', pw_gid=1000)]), \
             patch.object(setup.grp, 'getgrgid', return_value=SimpleNamespace(gr_mem=[])), \
             patch.object(Path, 'is_symlink', return_value=False), patch.object(Path, 'is_file', return_value=True), \
             patch.object(Path, 'stat', metadata):
            self.assertEqual(setup.private_runtime_path(file), file)
            for field, value in [('st_uid', 1001), ('st_gid', 1001), ('st_mode', 0o666)]:
                def bad(p):
                    st = metadata(p)
                    if p == file: setattr(st, field, value)
                    return st
                with self.subTest(field=field), patch.object(Path, 'stat', bad), self.assertRaises(ValueError):
                    setup.private_runtime_path(file)
            with patch.object(setup.grp, 'getgrgid', return_value=SimpleNamespace(gr_mem=['other'])), self.assertRaises(ValueError):
                setup.private_runtime_path(file)
            with patch.object(setup.pwd, 'getpwall', return_value=[SimpleNamespace(pw_name='other', pw_gid=1000)]), self.assertRaises(ValueError):
                setup.private_runtime_path(file)
            with patch.object(Path, 'is_symlink', return_value=True), self.assertRaises(ValueError):
                setup.private_runtime_path(file)
            # Approval/configuration files retain the original stricter rule.
            with self.assertRaises(ValueError): setup.safe_path(file)


if __name__ == '__main__':
    unittest.main()
