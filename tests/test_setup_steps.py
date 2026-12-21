import unittest
from privacy_guardian.first_run import setup_step

class Steps(unittest.TestCase):
    def test_progress(self):
        for state in ('invalid','recovery_required'):
            self.assertEqual(setup_step(state,True,True)[0],0)
        self.assertEqual(setup_step('fresh')[0],1)
        self.assertEqual(setup_step('existing',False,True)[0],2)
        self.assertEqual(setup_step('existing',True,False)[0],3)
        self.assertEqual(setup_step('existing',True,True)[0],4)
