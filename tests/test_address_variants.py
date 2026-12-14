import tempfile
import unittest
from pathlib import Path
from urllib.parse import urlsplit,parse_qs
from datetime import date
from privacy_guardian.address_variants import canonical,variants,suggestions
from privacy_guardian.discovery import match,Match,Listing
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian import discovery_workbench as work

BASE='123 Example Dr Apt 42, Sample City, PA 00000'
ALT='123 Example Drive #42 Sample City PA 00000'
class AddressVariantTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name)
        self.c=DesktopCore(self.root);self.v=Vault(self.root/'identity.vault',generate_key())
        self.i=self.v.put({'legal_name':'Synthetic Subject','addresses':BASE,'emails':'test@example.invalid'},'self')
    def test_variants_and_conservative_equivalence(self):
        self.assertEqual(canonical(BASE),canonical(ALT))
        self.assertEqual(canonical(BASE),canonical('123 Example Dr Apartment 42 Sample City PA 00000'))
        self.assertEqual(canonical(BASE),canonical('123 Example Dr Unit 42 Sample City PA 00000'))
        for a in ('123 Example Dr Apt 43 Sample City PA 00000','123 Example Dr Sample City PA 00000','124 Example Dr Apt 42 Sample City PA 00000','123 Example Dr Apt 42 Sample City PA 00001','123 Example Dr Suite 42 Sample City PA 00000'):
            self.assertNotEqual(canonical(BASE),canonical(a))
        self.assertTrue(any('Drive' in a for a in variants(BASE)))
        self.assertTrue(any('#42' in a for a in variants(BASE)))
        self.assertTrue(all('42' in a for a in variants(BASE)))
        self.assertNotEqual(canonical(BASE),canonical(BASE+'-0001'))
        self.assertIn(BASE,variants(BASE+'-0001'))
    def test_matching_preserves_other_requirements(self):
        p=self.v.get(self.i)
        def record(a):return Listing('apollo','record','https://apollo.io/record',{'legal_name':'Synthetic Subject','addresses':a,'emails':'test@example.invalid'})
        self.assertEqual(match(p,record(ALT)),Match.HIGH)
        self.assertEqual(match(p,record(ALT.replace('#42','#43'))),Match.REVIEW)
    def test_edit_and_opt_in(self):
        self.v.set_addresses(self.i,[BASE,'456 Fictional Rd Sample City PA 00000'],confirmed=True)
        self.assertNotIn(b'456 Fictional',self.v.path.read_bytes())
        self.assertEqual(self.v.list_profiles(),[self.i])
        chosen=suggestions(self.v.get(self.i))[:2];urls=[]
        opener=lambda u:urls.append(u) or True
        self.c.search_listing(self.v,self.i,'apollo',confirmed=True,opener=opener)
        self.assertNotIn('Example',parse_qs(urlsplit(urls[-1]).query)['q'][0])
        with self.assertRaises(ValueError):self.c.search_listing(self.v,self.i,'apollo',confirmed=True,approved_addresses=chosen,opener=opener)
        self.c.search_listing(self.v,self.i,'apollo',confirmed=True,approved_addresses=chosen,address_confirmed=True,opener=opener)
        work.group_search(self.root,self.v,self.c.registry,self.i,['apollo'],confirmed=True,approved_addresses=chosen,address_confirmed=True,opener=opener,today=date(2026,12,14))
        watch=self.c.discovery_watch(self.v);wid=watch.add(self.i,self.c.broker('apollo'),confirmed=True)
        watch.launch(wid,self.c.registry,confirmed=True,approved_addresses=chosen,address_confirmed=True,opener=opener)
        for url in urls[1:]:
            q=parse_qs(urlsplit(url).query)['q'][0]
            self.assertTrue(all(a in q for a in chosen))
            self.assertNotIn('test@example.invalid',q)
        self.v.set_addresses(self.i,[],confirmed=True)
        with self.assertRaises(ValueError):self.c.search_listing(self.v,self.i,'apollo',confirmed=True,approved_addresses=chosen,address_confirmed=True,opener=lambda u:self.fail())
        self.v.revoke(self.i)
        with self.assertRaises(ValueError):self.v.set_addresses(self.i,[BASE],confirmed=True)
