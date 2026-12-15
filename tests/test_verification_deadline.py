import unittest
import time
from unittest.mock import patch
from privacy_guardian.verification_deadline import run_fixture

class DeadlineTests(unittest.TestCase):
    def test_completed_and_failed(self):
        for scenario,expected in [('success','fixture_completed'),('failure','fixture_failed')]:
            r=run_fixture(scenario,guard=lambda:None,timeout=5)
            self.assertEqual(r['reason'],expected)
            self.assertFalse(r['external_authorized'])

    def test_hung_child_terminated(self):
        start=time.monotonic()
        r=run_fixture('hang',guard=lambda:None,timeout=0.3)
        self.assertEqual(r['reason'],'deadline_exceeded')
        self.assertLess(time.monotonic()-start,5)

    def test_cancellation_and_preflight(self):
        calls=0
        def guard():
            nonlocal calls
            calls+=1
            if calls>=2:raise ValueError('withdrawn')
        self.assertEqual(run_fixture('hang',guard=guard,timeout=5)['reason'],'cancelled')
        with patch('privacy_guardian.verification_deadline.subprocess.Popen') as spawn:
            with self.assertRaises(ValueError):run_fixture('hang',guard=guard,timeout=5)
            spawn.assert_not_called()

    def test_invalid_inputs(self):
        for timeout in (0,-1,31,float('nan'),True):
            with self.assertRaises(ValueError):run_fixture('success',guard=lambda:None,timeout=timeout)
        with self.assertRaises(ValueError):run_fixture('arbitrary',guard=lambda:None)
