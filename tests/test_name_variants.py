import tempfile
import unittest
from pathlib import Path
from datetime import date
from urllib.parse import urlsplit,parse_qs
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.name_variants import suggestions
from privacy_guardian import discovery_workbench as w

class NameVariantTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name);self.c=DesktopCore(self.root)
        self.v=Vault(self.root/'identity.vault',generate_key())
        self.i=self.v.put({'legal_name':'Synthetic Middle Subject','emails':'private@example.invalid','phones':'2025550147'},'self')
    def test_suggestions_and_encrypted_alias_edit(self):
        self.assertEqual(suggestions(self.v.get(self.i)),('Synthetic Middle Subject','Synthetic Subject','Synthetic M. Subject','Synthetic M Subject'))
        self.v.set_aliases(self.i,['Syn Subject'],confirmed=True)
        self.assertIn('Syn Subject',suggestions(self.v.get(self.i)))
        self.assertNotIn(b'Syn Subject',self.v.path.read_bytes())
        self.assertEqual(self.v.get(self.i)['attributes']['legal_name'],'Synthetic Middle Subject')
        self.assertEqual(self.v.list_profiles(),[self.i])
        with self.assertRaises(ValueError):self.v.set_aliases(self.i,['Bad" OR site:example.com'],confirmed=True)
        self.v.set_aliases(self.i,[],confirmed=True)
        self.assertNotIn('aliases',self.v.get(self.i)['attributes'])
    def test_single_group_and_watch(self):
        urls=[]
        open_url=lambda u:urls.append(u) or True
        names=suggestions(self.v.get(self.i))[:2]
        self.c.search_listing(self.v,self.i,'apollo','google',approved_names=names,confirmed=True,opener=open_url)
        w.group_search(self.root,self.v,self.c.registry,self.i,['apollo','zoominfo'],approved_names=names,confirmed=True,opener=open_url,today=date(2026,12,14))
        watch=self.c.discovery_watch(self.v)
        wid=watch.add(self.i,self.c.broker('apollo'),confirmed=True)
        watch.launch(wid,self.c.registry,'bing',approved_names=names,confirmed=True,opener=open_url)
        for url in urls:
            q=parse_qs(urlsplit(url).query)['q'][0]
            self.assertIn('("Synthetic Middle Subject" OR "Synthetic Subject")',q)
            self.assertIn('site:apollo.io',q)
            self.assertNotIn('private@example.invalid',q)
            self.assertNotIn('2025550147',q)
            self.assertNotIn('Synthetic M.',q)
    def test_reject_unapproved_changed_revoked_and_paused(self):
        args=(self.v,self.i,'apollo')
        self.v.set_aliases(self.i,['Syn Subject'],confirmed=True)
        self.v.set_aliases(self.i,[],confirmed=True)
        for names,confirmed in [(('Syn Subject',),True),(('Other Person',),True),(('Synthetic Subject',),False)]:
            with self.assertRaises(ValueError):self.c.search_listing(*args,approved_names=names,confirmed=confirmed,opener=lambda u:self.fail())
        self.c.set_paused(True,confirmed=True)
        with self.assertRaises(ValueError):self.c.search_listing(*args,approved_names=('Synthetic Subject',),confirmed=True,opener=lambda u:self.fail())
        self.c.set_paused(False,confirmed=True);self.v.revoke(self.i)
        with self.assertRaises(ValueError):self.c.search_listing(*args,approved_names=('Synthetic Subject',),confirmed=True,opener=lambda u:self.fail())
        with self.assertRaises(ValueError):self.v.set_aliases(self.i,['Syn Subject'],confirmed=True)
    def test_two_part_and_suffix(self):
        for name in ('Synthetic Subject','Synthetic Subject Jr.','Synthetic Middle Compound Subject'):
            i=self.v.put({'legal_name':name},'self')
            self.assertEqual(suggestions(self.v.get(i)),(name,))
