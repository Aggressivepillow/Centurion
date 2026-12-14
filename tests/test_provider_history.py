import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import date,timedelta
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.provider_history import *
from privacy_guardian.exposure import active_self

class HistoryTests(unittest.TestCase):
    def setUp(self):
        t=TemporaryDirectory();self.addCleanup(t.cleanup)
        self.v=Vault(Path(t.name)/'identity.vault',generate_key())
        self.a=self.v.put({'legal_name':'Synthetic Adult A'},'self')
        self.b=self.v.put({'legal_name':'Synthetic Adult B'},'explicit_subject_consent')
        self.day=date(2026,12,14)
        self.csv=','.join(HEADER)+'\nincogni,example.com,2026-12-13,reported_removed\npentester,example.org,2026-12-13,reported_pending\n'
    def consent(self):
        return record_consent(self.v,self.b,adult_confirmed=True,subject_confirmed=True,local_only_confirmed=True,today=self.day)
    def test_self_dedup_isolation_and_no_verification(self):
        r=import_history(self.v,self.a,self.csv,confirmed=True,today=self.day)
        self.assertEqual((r['added'],r['verified_removals']),(2,0))
        self.assertEqual(import_history(self.v,self.a,self.csv,confirmed=True,today=self.day)['duplicates'],2)
        self.consent();self.assertEqual(history(self.v,self.b,today=self.day),[])
        self.assertNotIn(b'example.com',self.v.path.read_bytes())
        self.assertEqual(len(history(self.v,self.a,today=self.day)),2)
    def test_consent_expiry_revocation_and_external_guard(self):
        with self.assertRaises(ValueError):import_history(self.v,self.b,self.csv,confirmed=True,today=self.day)
        with self.assertRaises(ValueError):record_consent(self.v,self.b,adult_confirmed=True,today=self.day)
        self.consent()
        import_history(self.v,self.b,self.csv,confirmed=True,today=self.day)
        with self.assertRaises(ValueError):active_self(self.v,self.b)
        with self.assertRaises(ValueError):history(self.v,self.b,today=self.day+timedelta(days=90))
        self.v.revoke(self.b)
        with self.assertRaises(ValueError):history(self.v,self.b,today=self.day)
        with self.assertRaises(ValueError):self.consent()
        self.assertEqual(clear_history(self.v,self.b,confirmed=True),2)
    def test_invalid_csv_is_atomic(self):
        for bad in (self.csv+'incogni,https://example.com,2026-12-13,reported_removed\n',self.csv.replace('2026-12-13','2026-12-15'),self.csv.replace('reported_removed','verified_removed'),self.csv.replace('example.com','=bad.com')):
            with self.assertRaises(ValueError):import_history(self.v,self.a,bad,confirmed=True,today=self.day)
        self.assertEqual(history(self.v,self.a,today=self.day),[])
    def test_local_metadata_cannot_escalate(self):
        def escalate(p):p['authorization']='self'
        with self.assertRaises(ValueError):self.v._update_local_profile(self.b,escalate)
        self.assertEqual(self.v.get(self.b)['authorization'],'explicit_subject_consent')
