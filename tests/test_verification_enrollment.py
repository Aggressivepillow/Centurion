import tempfile
import unittest
from datetime import datetime,timezone,timedelta
from pathlib import Path
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian import verification_enrollment as e

class EnrollmentTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);self.c=DesktopCore(self.root)
        self.v=Vault(self.root/'identity.vault',generate_key())
        attrs={'legal_name':'Synthetic Person','emails':'test@example.invalid','phones':'5555550100'}
        self.p=self.v.put(attrs,'self')
        self.now=datetime(2026,12,14,tzinfo=timezone.utc)
        self.l=self.c.exposure_ledger(self.v)
        self.i=self.l.add(self.v,self.p,self.c.broker('apollo'),'https://apollo.io/fictional',attrs,attested=True,now=self.now)
        self.args=(self.root,self.v,self.c.registry,self.c.delivery,self.i)
    def grant(self,**kw):
        return e.grant(*self.args,**({'confirmed':True,'terms_permit':True,'now':self.now}|kw))
    def status(self,days=0):
        return e.status(*self.args,now=self.now+timedelta(days=days))
    def test_expiry_restart_and_withdrawal(self):
        self.assertFalse(self.status()['current'])
        self.assertFalse(self.grant()['external_authorized'])
        self.assertTrue(self.status(29)['current'])
        self.assertFalse(self.status(30)['current'])
        reopened=Vault(self.v.path,self.v.key)
        self.assertTrue(e.status(self.root,reopened,*self.args[2:],now=self.now)['current'])
        self.assertTrue(e.withdraw(reopened,self.p,self.i,confirmed=True))
        self.assertFalse(self.status()['current'])
    def test_approval_pause_and_revocation(self):
        with self.assertRaises(ValueError):self.grant(confirmed=False)
        with self.assertRaises(ValueError):self.grant(terms_permit=False)
        self.grant()
        self.c.set_paused(True,confirmed=True)
        self.assertTrue(self.status()['paused'])
        self.assertFalse(self.status()['external_authorized'])
        with self.assertRaises(ValueError):self.grant()
        self.v.revoke(self.p)
        with self.assertRaises(ValueError):self.status()
    def test_exact_listing_isolation(self):
        self.grant()
        attrs=self.v.get(self.p)['attributes']
        other=self.l.add(self.v,self.p,self.c.broker('apollo'),'https://apollo.io/other',attrs,attested=True,now=self.now)
        self.assertFalse(e.status(*self.args[:-1],other,now=self.now)['current'])
        self.assertFalse(e.status(*self.args[:-1],other,now=self.now)['external_authorized'])
