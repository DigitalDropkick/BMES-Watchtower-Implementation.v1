import unittest

from recovery import argus_startup_runtime as rt
from recovery.tests.test_argus_startup_runtime import config, FakeLocal
from recovery.tests.test_boot_inventory import BOOT

from recovery.deploy import argus_runtime_fixture as fixture


class FixtureTests(unittest.TestCase):
    def setup(self, mutation=None):
        self.config = config()
        self.production = {self.config['disable_file']:{'permanent_disabled':True},
                           str(rt.REPORT_ROOT/'OBSERVATION_DISABLED'):{'permanent_disabled':True}}
        self.files = dict(self.production)
        outer = self
        class SharedLocal(FakeLocal):
            def __init__(self):
                super().__init__(outer.config)
                self.files = outer.files
                if mutation:
                    mutation(self)
        return SharedLocal

    def test_actual_runtime_success_and_rejections_use_only_fixture_markers(self):
        local = self.setup()
        result = fixture.exercise(rt,self.config,local_class=local,clock=lambda:BOOT+50)
        self.assertEqual(result['cases_passed'],5)
        self.assertEqual(result['installed_disabled_guard']['expected_rejection'],'startup_disabled')
        self.assertEqual(result['synthetic_bad_cap']['expected_rejection'],'startup_unit_caps_unverified')
        self.assertEqual(result['synthetic_expired_clock']['expected_rejection'],'startup_lease_expired')
        self.assertEqual(result['duplicate_arm']['expected_rejection'],'startup_runtime_already_used')
        self.assertTrue(result['actual_finish']['accounting_complete'])
        for key,value in self.production.items():self.assertEqual(self.files[key],value)
        _,run=rt.checked_config(self.config)
        self.assertIn(str(run/'ownership.json'),self.files)
        self.assertIn(str(run/'fixture-control-disabled.json'),self.files)
        self.assertIn(str(run/'OBSERVATION_DISABLED'),self.files)
        self.assertNotIn(str(run/'fixture-sender-disabled.json'),self.files)

    def test_missing_actual_accounting_is_retained_failure(self):
        local=self.setup(lambda host:host.props.update(MemoryPeak='[not set]'))
        with self.assertRaisesRegex(ValueError,'actual_accounting_or_disable_incomplete'):
            fixture.exercise(rt,self.config,local_class=local,clock=lambda:BOOT+50)
        for key,value in self.production.items():self.assertEqual(self.files[key],value)

    def test_actual_unit_cap_failure_is_not_relabeled_expected_injection(self):
        local=self.setup(lambda host:host.props.update(MemoryMax='infinity'))
        with self.assertRaisesRegex(ValueError,'unexpected_fixture_rejection'):
            fixture.exercise(rt,self.config,local_class=local,clock=lambda:BOOT+50)
        self.assertEqual(self.files,self.production)

    def test_missing_disabled_marker_fails_before_arm(self):
        local=self.setup();self.files.clear()
        with self.assertRaisesRegex(ValueError,'expected_rejection_not_observed'):
            fixture.exercise(rt,self.config,local_class=local,clock=lambda:BOOT+50)
        self.assertEqual(self.files,{})


if __name__=='__main__':unittest.main()
