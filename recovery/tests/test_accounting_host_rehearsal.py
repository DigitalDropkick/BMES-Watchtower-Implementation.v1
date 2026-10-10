"""Outcome classification for the approved synthetic host rehearsal; no host I/O."""
import unittest
from recovery.tests.rehearse_sentry_accounting import expected_result


def receipt(case):
    code={'normal':'0','failed_child':'7','missing_ack':'124','retained_cleanup':'0','hung_child':'15'}[case]
    return dict(stopped=True,caps_verified=True,sandbox_probe_pass=True,
                unrelated_critical_units_unchanged=True,accounting_complete=case!='hung_child',
                terminal_resources={'ExecMainStatus':code,'Result':'timeout' if case=='hung_child' else 'success' if code=='0' else 'exit-code'},
                returncode=0 if code=='0' else 1,errors=['collection_ValueError'] if case=='hung_child' else [],
                elapsed_seconds=92 if case=='hung_child' else 5.5 if case=='missing_ack' else .5,
                command_completed=None if case=='hung_child' else {'returncode':int(code)},ack_present=case!='missing_ack',
                durable_handoff_observed=True,retained_before_cleanup=True,cleanup_exact=True)


class HostRehearsalClassification(unittest.TestCase):
    def test_each_defined_expected_result(self):
        for case in ['normal','failed_child','missing_ack','hung_child','retained_cleanup']:
            with self.subTest(case=case):self.assertTrue(expected_result(case,receipt(case)))

    def test_unexpected_failure_is_not_relabelled_expected(self):
        for case in ['normal','failed_child','missing_ack','hung_child','retained_cleanup']:
            for field in ['stopped','caps_verified','sandbox_probe_pass','unrelated_critical_units_unchanged']:
                r=receipt(case);r[field]=False
                with self.subTest(case=case,field=field):self.assertFalse(expected_result(case,r))

    def test_expected_child_failure_requires_exact_exit(self):
        r=receipt('failed_child');r['terminal_resources']['ExecMainStatus']='1'
        self.assertFalse(expected_result('failed_child',r))

    def test_missing_ack_must_remain_missing_and_wait_bounded_time(self):
        for field,value in [('ack_present',True),('elapsed_seconds',1),('elapsed_seconds',30)]:
            r=receipt('missing_ack');r[field]=value;self.assertFalse(expected_result('missing_ack',r))

    def test_hung_case_requires_timeout_and_unknown_completion(self):
        for field,value in [('elapsed_seconds',5),('elapsed_seconds',110),('command_completed',{'returncode':0}),('accounting_complete',True),('errors',[])]:
            r=receipt('hung_child');r[field]=value;self.assertFalse(expected_result('hung_child',r))
        r=receipt('hung_child');r['terminal_resources']['Result']='exit-code'
        self.assertFalse(expected_result('hung_child',r))

    def test_retained_case_requires_actual_retention_and_exact_cleanup(self):
        for field in ['retained_before_cleanup','cleanup_exact']:
            r=receipt('retained_cleanup');r[field]=False;self.assertFalse(expected_result('retained_cleanup',r))

    def test_normal_cannot_pass_without_durable_handoff(self):
        r=receipt('normal');r['durable_handoff_observed']=False
        self.assertFalse(expected_result('normal',r))


if __name__=='__main__':unittest.main()
