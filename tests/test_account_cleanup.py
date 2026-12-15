import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from datetime import datetime,timezone,timedelta
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.account_cleanup import add,snapshot,record,host_target
from privacy_guardian.service_cases import ServiceCases
from privacy_guardian.profile_report import report

class AccountCleanupTests(unittest.TestCase):
    def setUp(self):
        t=TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);self.core=DesktopCore(self.root)
        self.v=Vault(self.root/'identity.vault',generate_key())
        self.i=self.v.put({'legal_name':'Synthetic Owner'},'self')
        self.j=self.v.put({'legal_name':'Other Synthetic'},'self')
        self.now=datetime(2026,12,15,tzinfo=timezone.utc)
    def add(self,host,**kw):
        return add(self.root,self.v,self.i,host,now=self.now,**kw)
    def view(self,i=None,now=None):
        return snapshot(self.root,self.v,i or self.i,now=now or self.now)
    def test_intake_and_consequences(self):
        self.core.set_paused(True,confirmed=True)
        with self.assertRaises(ValueError):self.add('example.invalid',confirmed=True)
        r=self.add('EXAMPLE.invalid',confirmed=True,consequences_reviewed=True)
        self.assertEqual(r['status'],'planned')
        self.assertEqual(self.add('example.invalid',confirmed=True,consequences_reviewed=True)['id'],r['id'])
        self.assertEqual(self.view()['due_rows'],1)
        self.assertEqual(self.view(self.j)['rows'],[])
        self.assertNotIn(b'example.invalid',(self.root/'exposures.vault').read_bytes())
        row=self.view()['rows'][0]
        with self.assertRaises(ValueError):
            record(self.root,self.v,self.j,row,'submitted',attested=True,consequences_reviewed=True,now=self.now)
        with self.assertRaises(ValueError):
            record(self.root,self.v,self.i,row,'submitted',attested=True,now=self.now)
        self.assertEqual(record(self.root,self.v,self.i,row,'submitted',attested=True,consequences_reviewed=True,now=self.now),'submitted')
        with self.assertRaises(ValueError):
            record(self.root,self.v,self.i,row,'account_closure_claimed',attested=True,consequences_reviewed=True,now=self.now)
        new=self.view()['rows'][0]
        record(self.root,self.v,self.i,new,'account_closure_claimed',attested=True,consequences_reviewed=True,now=self.now)
        self.assertFalse(self.view()['backend_deletion_verified'])
        self.assertEqual(report(self.root,self.v,self.i,self.core.delivery,now=self.now)['account_cleanup']['closure_claimed'],1)
        self.v.revoke(self.i)
        with self.assertRaises(ValueError):self.view()
    def test_existing_multiple_cases_are_not_merged(self):
        s=ServiceCases(self.root,self.v)
        for path in ('first','second'):
            s.add(self.i,'account','https://example.invalid/'+path,confirmed=True,consequences_reviewed=True,now=self.now)
        result=self.add('example.invalid',confirmed=True,consequences_reviewed=True)
        self.assertEqual(result['status'],'multiple_cases_review_required')
        self.assertIsNone(result['id'])
        rows=self.view()['rows']
        self.assertEqual(len(rows),2)
        self.assertTrue(all(r['same_host_cases']==2 for r in rows))
        self.assertNotIn('/first',str(rows))
    def test_invalid_host(self):
        for host in ('https://example.invalid','user@example.invalid','example.invalid/path','example.invalid?x=1','example.invalid:443','127.0.0.1','host.local','example.invalid#secret'):
            with self.subTest(host=host),self.assertRaises(ValueError):host_target(host)
