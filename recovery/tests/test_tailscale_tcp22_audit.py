import contextlib
import io
import json
import unittest
from unittest.mock import patch

from recovery.deploy import tailscale_tcp22_audit as audit


def rule(source, destination='100.96.25.43/32', first=22, last=22, protocols=None):
    return {'SrcIPs': [source], 'DstPorts': [{'IP': destination, 'Ports': {'First': first, 'Last': last}}],
            'IPProto': protocols}


class DeliveredFilterTests(unittest.TestCase):
    def test_wildcards_match_source_and_destination_without_unknown(self):
        result = audit.project([rule('*', '*', 0, 65535, [6])])
        self.assertTrue(result['argus_tcp22_allowed'])
        self.assertTrue(result['sentry_tcp22_allowed'])
        self.assertFalse(result['unknown_selector_syntax'])

    def test_ranges_cidrs_and_different_families(self):
        for selector in ('100.69.40.117', '100.69.40.117/32', '100.64.0.0/10', '100.69.40.100-100.69.40.120'):
            self.assertTrue(audit.matches(selector, audit.SOURCES['argus']))
        self.assertFalse(audit.matches('::/0', audit.SOURCES['argus']))
        self.assertIsNone(audit.matches('100.69.40.120-100.69.40.100', audit.SOURCES['argus']))

    def test_unknown_is_retained_and_does_not_invent_allowance(self):
        result = audit.project([rule('unsupported:private-selector')])
        self.assertTrue(result['unknown_selector_syntax'])
        self.assertFalse(result['argus_tcp22_allowed'])
        self.assertNotIn('unsupported:private-selector', json.dumps(result))

    def test_old_except22_and_new_exact_rule_preserve_sentry(self):
        prior = [rule('*', first=1, last=21, protocols=[6]),
                 rule('*', first=23, last=65535, protocols=[6]), rule(audit.SOURCES['sentry'])]
        self.assertFalse(audit.project(prior)['argus_tcp22_allowed'])
        result = audit.project(prior + [rule(audit.SOURCES['argus'])])
        self.assertTrue(result['argus_tcp22_allowed'])
        self.assertTrue(result['sentry_tcp22_allowed'])

    def test_udp_and_other_destination_do_not_authorize_tcp(self):
        result = audit.project([rule('*', protocols=[17]), rule('*', '192.0.2.3')])
        self.assertFalse(result['argus_tcp22_allowed'])

    def test_empty_protocol_list_is_explicitly_unknown(self):
        result = audit.project([rule('*', protocols=[])])
        self.assertTrue(result['unknown_selector_syntax'])
        self.assertFalse(result['argus_tcp22_allowed'])

    def test_wrong_host_stops_before_network_map_read(self):
        with patch.object(audit.os, 'geteuid', return_value=0), \
             patch.object(audit.socket, 'gethostname', return_value='bmesecurity-SER'), \
             patch.object(audit.subprocess, 'run') as run, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(audit.main(), 1)
            run.assert_not_called()


if __name__ == '__main__':
    unittest.main()
