import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import date,timedelta
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.provider_history import record_consent,history,import_history
from privacy_guardian import representative_cases as cases
from privacy_guardian import consent_overview as overview
from privacy_guardian.exposure import active_self

class ConsentOverviewTests(unittest.TestCase):
    def setUp(self):
        t=TemporaryDirectory();self.addCleanup(t.cleanup)
        self.v=Vault(Path(t.name)/'identity.vault',generate_key())
        self.owner=self.v.put({'legal_name':'Synthetic Owner'},'self')
        self.i=self.v.put({'legal_name':'Synthetic Adult'},'explicit_subject_consent')
        self.day=date(2026,12,14)
    def grant(self,day=None):
        return record_consent(self.v,self.i,adult_confirmed=True,subject_confirmed=True,local_only_confirmed=True,today=day or self.day)
    def child(self):
        return cases.grant(self.v,self.i,adult_confirmed=True,subject_confirmed=True,scope_confirmed=True,today=self.day)
    def status(self,day=None):
        return overview.status(self.v,self.i,today=day or self.day)
    def test_overview_expiration_and_redaction(self):
        self.assertEqual(self.status()['history'],'consent_required')
        self.grant();self.child()
        row=self.status(self.day+timedelta(days=80))
        self.assertEqual(row['history_days'],10);self.assertEqual(row['case_days'],10)
        self.assertFalse(row['external_representative_authorized'])
        self.assertEqual(overview.overview(self.v,today=self.day)[0]['id'],self.i)
        self.assertNotIn('Synthetic',str(overview.overview(self.v,today=self.day)))
        self.assertEqual(self.status(self.day+timedelta(days=90))['history'],'consent_expired')
    def test_withdraw_and_renew_do_not_restore_case_permission(self):
        self.grant();self.child()
        cases.record(self.v,self.i,'apollo.io','planned',attested=True,today=self.day)
        import_history(self.v,self.i,'provider,broker_domain,reported_date,status\nincogni,example.com,2026-12-14,reported_removed\n',confirmed=True,today=self.day)
        prior=self.status()
        overview.withdraw(self.v,self.i,'history_and_cases',expected=prior,confirmed=True,today=self.day)
        with self.assertRaises(ValueError):history(self.v,self.i,today=self.day)
        with self.assertRaises(ValueError):cases.cases(self.v,self.i,today=self.day)
        with self.assertRaises(ValueError):overview.withdraw(self.v,self.i,'history_and_cases',expected=prior,confirmed=True,today=self.day)
        self.grant()
        self.assertEqual(len(history(self.v,self.i,today=self.day)),1)
        with self.assertRaises(ValueError):cases.cases(self.v,self.i,today=self.day)
        self.child()
        self.assertEqual(len(cases.cases(self.v,self.i,today=self.day)),1)
        with self.assertRaises(ValueError):active_self(self.v,self.i)
    def test_case_only_withdraw_and_revoked(self):
        self.grant();self.child()
        overview.withdraw(self.v,self.i,'cases_only',expected=self.status(),confirmed=True,today=self.day)
        self.assertEqual(self.status()['history'],'local_only')
        self.assertEqual(self.status()['cases'],'consent_required')
        self.v.revoke(self.i)
        self.assertEqual(self.status()['history'],'unavailable')
        with self.assertRaises(ValueError):self.grant()
    def test_expired_parent_renewal_clears_old_child(self):
        self.grant();self.child()
        self.grant(self.day+timedelta(days=91))
        self.assertIsNone(self.v.get(self.i).get('case_consent'))
        self.assertEqual(self.status(self.day+timedelta(days=91))['cases'],'consent_required')

    def test_same_day_consent_generation_and_stale_actions(self):
        self.grant();self.child()
        prior=self.status();old=self.v.get(self.i)
        self.grant()
        self.assertNotEqual(prior['history_generation'],self.status()['history_generation'])
        self.assertEqual(self.status()['cases'],'consent_required')
        self.child()
        self.assertNotEqual(prior['case_generation'],self.status()['case_generation'])
        with self.assertRaises(ValueError):overview.withdraw(self.v,self.i,'cases_only',expected=prior,confirmed=True,today=self.day)
        with self.assertRaises(ValueError):cases.record(self.v,self.i,'apollo.io','planned',attested=True,today=self.day,expected=old)
        with self.assertRaises(ValueError):import_history(self.v,self.i,'provider,broker_domain,reported_date,status\nincogni,example.com,2026-12-14,reported_removed\n',confirmed=True,today=self.day,expected=old)
        self.assertEqual(cases.cases(self.v,self.i,today=self.day),[])
        with self.assertRaises(ValueError):active_self(self.v,self.i)
    def test_parent_generation_mismatch_cannot_authorize_child(self):
        self.grant();self.child()
        old=self.v.get(self.i)['case_consent']
        self.grant()
        self.v._update_local_profile(self.i,lambda p:p.update(case_consent=old))
        self.assertFalse(cases.status(self.v,self.i,today=self.day)['current'])
        with self.assertRaises(ValueError):cases.cases(self.v,self.i,today=self.day)
