"""Local coordinator timing only; no production calls or observation claims."""
import unittest
from unittest.mock import patch
from recovery.deploy import observation_trial as trial


class GuardCadenceTests(unittest.TestCase):
    def test_guard_on_existing_two_minute_cadence_is_observed(self):
        now=[0.0]
        def checked(*args):
            return {'checks':[{'check_key':'recording_1_growing','status':'PASS' if now[0]>=125 else 'PENDING'}]}
        def wait(deadline,claim):now[0]=deadline
        with patch.object(trial,'checked',side_effect=checked),patch.object(trial,'wait_until',side_effect=wait),patch.object(trial.time,'time',side_effect=lambda:now[0]):
            value=trial.wait_checks('test',{'recording_1_growing':'PASS'},{},{'deadline_epoch':1800})
        self.assertEqual(trial.camera_status(value),{'recording_1_growing':'PASS'})
        self.assertEqual(now[0],125)

    def test_longer_polling_never_extends_absolute_cleanup_reserve(self):
        now=[200.0];claim={'deadline_epoch':300}
        with patch.object(trial,'checked',return_value={'checks':[]}),patch.object(trial.time,'time',side_effect=lambda:now[0]),patch.object(trial.time,'sleep') as sleep:
            with self.assertRaisesRegex(RuntimeError,'cleanup reserve'):
                trial.wait_checks('test',{'recording_1_growing':'PASS'},{},claim)
        sleep.assert_not_called();self.assertEqual(claim['deadline_epoch'],300)
