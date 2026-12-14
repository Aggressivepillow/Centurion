import unittest
from privacy_guardian.risk_triage import prioritize

class RiskTriageTests(unittest.TestCase):
    def test_prioritize_tracked_work(self):
        r=prioritize({'exposures':{'observed_recurrence':1,'observed_present':2,'due':1},'email_request_states':{'delivery_uncertain':1},'discovery':{'due':20}})
        self.assertEqual(r['coverage'],'unknown')
        self.assertFalse(r['verified_deletion_inferred'])
        self.assertEqual([x['priority'] for x in r['items']][:3],['High']*3)
        self.assertEqual(r['items'][0]['code'],'observed_present')
        self.assertEqual(next(x for x in r['items'] if x['code']=='discovery_reviews')['points'],10)
    def test_empty_not_safe_and_history_only(self):
        self.assertIn('unknown',prioritize({'exposures':{}})['headline'])
        self.assertEqual(prioritize({'exposures':{}})['items'],[])
        r=prioritize({'provider_reported_history':{'reported_removed':100,'reported_failed':1}})
        self.assertIn('Limited local history',r['headline'])
        self.assertEqual([x['code'] for x in r['items']],['prior_failed'])
        self.assertEqual(r['coverage'],'unknown')
    def test_invalid_counts(self):
        for v in (-1,True,'1'):
            with self.assertRaises(ValueError):prioritize({'exposures':{'observed_present':v}})
