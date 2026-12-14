import tempfile
import unittest
from pathlib import Path
from datetime import datetime,timezone,timedelta
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.evidence import assess
from privacy_guardian.backup_set import check_db

class EvidenceTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);self.c=DesktopCore(self.root);self.v=Vault(self.root/'identity.vault',generate_key())
        self.attrs={'legal_name':'Synthetic Person','emails':'synthetic@example.invalid','phones':'5555550100'}
        self.profile=self.v.put(self.attrs,'self')
        self.url='https://apollo.io/fictional'
        self.b=self.c.broker('apollo');self.l=self.c.exposure_ledger(self.v)
        self.now=datetime(2026,12,13,tzinfo=timezone.utc)
        self.i=self.l.add(self.v,self.profile,self.b,self.url,self.attrs,attested=True,now=self.now)
        self.text='Synthetic Person\nsynthetic@example.invalid\n(555) 555-0100'
    def record(self,text=None,**kwargs):
        opts={'attested':True,'now':self.now+timedelta(days=1)}|kwargs
        return self.l.record_excerpt(self.v,self.i,self.b,self.url,self.text if text is None else text,**opts)
    def test_corroboration_and_provenance(self):
        r=self.record()
        self.assertEqual(r['classification'],'corroborated_presence')
        self.assertFalse(r['source_authenticated'])
        self.assertFalse(r['removal_verified'])
        event=self.l.history(self.v,self.i)[-1]
        self.assertEqual(event['evidence']['method'],'operator_supplied_plain_text')
        self.assertEqual(len(event['evidence']['keyed_digest']),64)
        self.assertNotIn(self.text,str(event))
        self.assertNotIn(b'synthetic@example.invalid',(self.root/'exposures.vault').read_bytes())
        check_db(self.root/'exposures.vault',self.v.key,True)
    def test_missing_or_conflicting_is_inconclusive(self):
        for excerpt in ('No record found',self.text+'\nother@example.invalid',self.text.replace('Synthetic Person','Synthetic Personette')):
            r=self.record(excerpt)
            self.assertEqual(r['state'],'review_required')
            self.assertFalse(r['absence_established'])
        self.assertEqual(self.l.get(self.i)['confidence'],'high_confidence')
    def test_recurrence(self):
        self.l.record(self.v,self.i,'explicit_absence',attested=True,now=self.now)
        self.assertEqual(self.record()['state'],'observed_recurrence')
    def test_readd_after_absence(self):
        self.l.record(self.v,self.i,'explicit_absence',attested=True,now=self.now)
        self.assertEqual(self.l.add(self.v,self.profile,self.b,self.url,self.attrs,attested=True,now=self.now),self.i)
        self.assertEqual(self.l.get(self.i)['state'],'observed_recurrence')
    def test_validation(self):
        with self.assertRaises(ValueError):self.record(attested=False)
        with self.assertRaises(ValueError):self.record(now=self.now-timedelta(days=1))
        with self.assertRaises(ValueError):self.record('x'*65537)
        with self.assertRaises(ValueError):self.l.record_excerpt(self.v,self.i,self.b,'https://apollo.io/other',self.text,attested=True,now=self.now)
        self.v.revoke(self.profile)
        with self.assertRaises(ValueError):self.record()

    def test_recurrence_survives_inconclusive_excerpt(self):
        self.l.record(self.v,self.i,'explicit_absence',attested=True,now=self.now)
        self.assertEqual(self.record()['state'],'observed_recurrence')
        self.assertEqual(self.record('No record found')['state'],'review_required')
        self.assertEqual(self.record()['state'],'observed_recurrence')
        self.record('No record found')
        r=self.l.add_excerpt(self.v,self.profile,self.b,self.url,self.text,attested=True,now=self.now+timedelta(days=2))
        self.assertEqual(r['state'],'observed_recurrence')

    def test_recurrence_next_day_for_both_excerpt_paths(self):
        self.l.record(self.v,self.i,'explicit_absence',attested=True,now=self.now)
        later=self.now+timedelta(days=1)
        self.record(now=later)
        self.assertEqual(self.l.get(self.i)['next_review'],(later+timedelta(days=1)).isoformat(timespec='microseconds'))
        later+=timedelta(days=2)
        self.l.add_excerpt(self.v,self.profile,self.b,self.url,self.text,attested=True,now=later)
        self.assertEqual(self.l.get(self.i)['next_review'],(later+timedelta(days=1)).isoformat(timespec='microseconds'))
