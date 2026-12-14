import tempfile
import unittest
from pathlib import Path
from datetime import date
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.backup_set import create_backup,verify_backup,recover_inspection
from privacy_guardian.exposure import ExposureLedger,search_url
from privacy_guardian.local_keys import unlock
from privacy_guardian.vault import Vault
from privacy_guardian.outbound import build_request

class BackupExposureTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.base=Path(t.name);self.root=self.base/'active'
        self.c=DesktopCore(self.root)
        self.secret='synthetic-test-passphrase'
        self.v=self.c.initialize_vault(self.secret)
        self.attrs={'legal_name':'Synthetic Person','emails':'a@example.invalid','phones':'5555550100'}
        self.i=self.v.put(self.attrs,'self')
        self.url='https://spokeo.com/fictional-record'
    def add(self,attrs=None):
        return self.c.add_listing(self.v,self.i,'spokeo',self.url,attrs or self.attrs,confirmed=True)
    def test_ambiguity_resolution(self):
        i=self.add({'legal_name':'Synthetic Person'})
        l=self.c.exposure_ledger(self.v)
        self.assertEqual(l.get(i)['state'],'identity_review_required')
        self.assertEqual(self.add(),i)
        self.assertEqual(l.get(i)['state'],'observed_present')
        self.assertEqual(l.history(self.v,i)[-1]['outcome'],'identity_corroborated')
        self.add({'legal_name':'Synthetic Person','emails':'other@example.invalid'})
        self.assertEqual(l.get(i)['state'],'identity_review_required')
    def test_backup_and_recovery(self):
        i=self.add();dest=self.base/'backup'
        r=create_backup(self.root,dest,self.secret)
        self.assertTrue(r['verified'])
        self.assertEqual(len(r['files']),3)
        with self.assertRaises(FileExistsError):create_backup(self.root,dest,self.secret)
        restored=self.base/'restored'
        recover_inspection(dest,restored,self.secret)
        key=unlock(restored/'identity.key',self.secret)
        v=Vault(restored/'identity.vault',key)
        l=ExposureLedger(restored/'exposures.vault',key)
        self.assertEqual(v.get(self.i)['attributes'],self.attrs)
        self.assertEqual(l.get(i)['url'],self.url)
        self.assertEqual(len(l.history(v,i)),1)
        with self.assertRaises(ValueError):l.target(v,i)
        with self.assertRaises(ValueError):search_url(v,self.i,self.c.broker('spokeo'))
        with self.assertRaises(ValueError):build_request(v,self.i,'apollo-privacy','a@example.invalid',today=date(2026,12,13))
    def test_tamper_rejected(self):
        dest=self.base/'backup';create_backup(self.root,dest,self.secret)
        with (dest/'identity.vault').open('ab') as f:f.write(b'corrupt')
        with self.assertRaises(ValueError):verify_backup(dest,self.secret)
        with self.assertRaises(ValueError):recover_inspection(dest,self.base/'restored',self.secret)
        self.assertFalse((self.base/'restored').exists())
