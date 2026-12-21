import unittest
from privacy_guardian.broker_outcomes import rank

class Outcomes(unittest.TestCase):
    def test_small_sample_and_unknown(self):
        def r(b,s='repeated_operator_observed_absence'):return dict(broker=b,status=s)
        rows=[r('A')]+[r('B')]*8+[r('B','single_operator_observed_absence'),r('B','presence_observed_after_claim'),
            r('C','absence_recheck_due'),r('D','correlation_unavailable')]
        self.assertEqual(rank(rows),[('B',10,8,1,1,0,'80%'),('A',1,1,0,0,0,'100%'),('C',1,0,0,0,1,'0%')])
        self.assertEqual(rank([]),[])
