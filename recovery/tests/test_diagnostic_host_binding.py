"""Synthetic host/profile snapshots; no credentials, model calls or host changes."""
import copy
import hashlib
import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from recovery import diagnostic_binding as binding
from recovery.diagnostic_hosts import host_profile, require_actual_account
from recovery.diagnostic_registration import proposed_config
from test_diagnostic_binding import fixture


def argus_fixture():
    b, entry, stores, raw = fixture()
    host = host_profile('argus-ser5')
    old = b['profile_id']
    b.update(system=host['system'], profile_id=host['profile_id'])
    entry['authProfileOverride'] = b['profile_id']
    stores[0]['profiles'][b['profile_id']] = stores[0]['profiles'].pop(old)
    stores[0]['order']['anthropic'] = [b['profile_id']]
    cfg = json.loads(raw)
    agent = cfg['agents']['entries'][binding.AGENT]
    agent['agentDir'] = host['openclaw_home']+'/agents/bmes-diagnostic/agent'
    agent['workspace'] = host['openclaw_home']+'/workspace-bmes-diagnostic'
    raw = json.dumps(cfg).encode()
    b['gateway_config_sha256'] = hashlib.sha256(raw).hexdigest()
    return b, entry, stores, raw


class HostBindingTests(unittest.TestCase):
    def test_argus_is_bound_to_own_paths_profile_and_user(self):
        b, entry, stores, raw = argus_fixture()
        result = binding.verify_snapshot(b, entry, stores, raw)
        self.assertEqual(result['system'], 'argus-ser5')
        self.assertEqual(result['user'], 'bmesecurity')
        self.assertEqual(result['home'], '/home/bmesecurity')
        self.assertEqual(result['profile_id'], 'anthropic:bmes-argus-diagnostic')
        self.assertNotIn('credential_sha256', result)

    def test_argus_cannot_inherit_sentry_or_ambiguous_system(self):
        b, entry, stores, raw = argus_fixture()
        for value in (None, '', 'ranger-ser5', 'sentry-ser5'):
            with self.subTest(system=value), self.assertRaises(ValueError):
                binding.verify_snapshot({**b, 'system': value}, entry, stores, raw)
        del b['system']
        with self.assertRaises(ValueError):
            binding.verify_snapshot(b, entry, stores, raw)

    def test_sentry_snapshot_cannot_be_relabelled_argus(self):
        b, entry, stores, raw = fixture()
        with self.assertRaises(ValueError):
            binding.verify_snapshot({**b, 'system':'argus-ser5'}, entry, stores, raw)

    def test_argus_cannot_use_sentry_agent_directory_even_with_updated_digest(self):
        b, entry, stores, raw = argus_fixture()
        cfg = json.loads(raw)
        cfg['agents']['entries'][binding.AGENT]['agentDir'] = str(binding.HOME/'agents/bmes-diagnostic/agent')
        raw = json.dumps(cfg).encode(); b['gateway_config_sha256'] = hashlib.sha256(raw).hexdigest()
        with self.assertRaises(ValueError):
            binding.verify_snapshot(b, entry, stores, raw)

    def test_argus_rejects_other_provider_model_or_shared_profile(self):
        b, entry, stores, raw = argus_fixture()
        for key, value in [('provider','xai'), ('model','different'),
                           ('profile_id','anthropic:manual'), ('profile_id','anthropic:bmes-sentry-diagnostic')]:
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                binding.verify_snapshot({**b,key:value}, entry, stores, raw)

    def test_registry_returns_independent_values_and_unknown_host_rejected(self):
        host = host_profile('argus-ser5'); host['home'] = '/tmp/incorrect'
        self.assertEqual(host_profile('argus-ser5')['home'], '/home/bmesecurity')
        with self.assertRaises(ValueError): host_profile('ranger-ser5')

    def test_actual_account_checks_hostname_uid_user_and_home(self):
        good = SimpleNamespace(pw_name='bmesecurity', pw_dir='/home/bmesecurity')
        with patch('recovery.diagnostic_hosts.os.getuid', return_value=1000), \
             patch('recovery.diagnostic_hosts.pwd.getpwuid', return_value=good), \
             patch('recovery.diagnostic_hosts.os.uname', return_value=SimpleNamespace(nodename='bmesecurity-SER')):
            self.assertEqual(require_actual_account('argus-ser5')['system'], 'argus-ser5')
            with self.assertRaises(ValueError): require_actual_account('sentry-ser5')
            for field, value in [('pw_name','ddropkick'), ('pw_dir','/home/bmess-ii')]:
                bad = copy.copy(good); setattr(bad,field,value)
                with patch('recovery.diagnostic_hosts.pwd.getpwuid', return_value=bad), self.assertRaises(ValueError):
                    require_actual_account('argus-ser5')
            with patch('recovery.diagnostic_hosts.os.getuid', return_value=0), self.assertRaises(ValueError):
                require_actual_account('argus-ser5')
            with patch('recovery.diagnostic_hosts.os.uname', return_value=SimpleNamespace(nodename='bmess2')), self.assertRaises(ValueError):
                require_actual_account('argus-ser5')

    def test_registration_preserves_existing_argus_defaults_and_main(self):
        current={'agents':{'defaults':{'model':{'primary':'anthropic/claude-sonnet-5-5','fallbacks':[]},
                    'heartbeat':{'every':'6h','model':'anthropic/claude-haiku-5-5'}}, 'entries':{'main':{}}},
                 'unrelated':{'preserve':True}}
        original=copy.deepcopy(current)
        result=proposed_config(current,'argus-ser5')
        added=result['agents']['entries'].pop('bmes-diagnostic')
        self.assertEqual(added['agentDir'],'/home/bmesecurity/.openclaw/agents/bmes-diagnostic/agent')
        self.assertEqual(added['heartbeat'],{'every':'0m'})
        self.assertEqual(result['agents']['entries']['main'].pop('heartbeat'),{})
        self.assertEqual(result,original); self.assertEqual(current,original)


if __name__ == '__main__':
    unittest.main()
