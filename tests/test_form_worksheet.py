import tempfile
import unittest
from pathlib import Path
from datetime import date
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.form_worksheet import prepare,FIELDS

class WorksheetTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);self.core=DesktopCore(self.root)
        self.v=Vault(self.root/'identity.vault',generate_key())
        self.i=self.v.put({'legal_name':'Synthetic Two Names','emails':['one@example.invalid','two@example.invalid'],'addresses':'Synthetic private address','phones':'5555550100','birth_date':'2000-01-01'},'self')
        self.today=date(2026,12,20)
    def prepare(self,pid,**kwargs):
        return prepare(self.root,self.v,self.i,pid,**({'confirmed':True,'today':self.today}|kwargs))
    def test_minimal_fields_and_no_requests(self):
        for pid in FIELDS:
            row=self.prepare(pid,email_index=1)
            values=[f['value'] for f in row['fields']]
            expected=['Synthetic Two Names','two@example.invalid'] if pid=='pdl-sale-optout' else ['two@example.invalid']
            self.assertEqual(values,expected)
            self.assertFalse(row['submitted'])
            self.assertFalse(row['removal_verified'])
            self.assertEqual(row['external_requests'],0)
            for private in ('Synthetic private address','5555550100','2000-01-01','one@example.invalid'):
                self.assertNotIn(private,str(row))
        self.assertEqual(self.core.delivery.list(),[])
        self.assertEqual(self.core.operations.status()['cases'],[])
        self.assertFalse((self.root/'exposures.vault').exists())
    def test_refusals(self):
        for pid,kw in [('pdl-sale-optout',{'confirmed':1}),('pdl-sale-optout',{'email_index':2}),('pdl-sale-optout',{'today':date(2027,4,1)}),('experian-consumer-privacy',{})]:
            with self.assertRaises(ValueError):self.prepare(pid,**kw)
        with self.assertRaises(ValueError):prepare(self.root/'other',self.v,self.i,'pdl-sale-optout',confirmed=True,today=self.today)
        self.core.set_paused(True,confirmed=True)
        with self.assertRaises(ValueError):self.prepare('pdl-sale-optout')
        self.core.set_paused(False,confirmed=True)
        self.v.revoke(self.i)
        with self.assertRaises(ValueError):self.prepare('pdl-sale-optout')
    def test_no_name_inference(self):
        i=self.v.put({'legal_name':['Synthetic One','Synthetic Two'],'emails':'one@example.invalid'},'self')
        with self.assertRaises(ValueError):prepare(self.root,self.v,i,'pdl-sale-optout',confirmed=True,today=self.today)
