import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from datetime import date
from urllib.parse import urlsplit,parse_qs
from unittest.mock import patch
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.direct_discovery import identifiers,contact_search
from privacy_guardian import direct_discovery as direct

class UsernameDiscoveryTests(unittest.TestCase):
    def test_minimal_disclosure_and_revocation(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);c=DesktopCore(root);v=Vault(root/'identity.vault',generate_key())
            i=v.put({'legal_name':'Fictional Person','usernames':['synthetic.user','synthetic.user','bad@host','a b','a"b'],'emails':'secret@example.invalid','phones':'5555550100'},'self')
            self.assertEqual(identifiers(v.get(i),'usernames'),('synthetic.user',))
            args=(root,v,c.registry,i,['apollo'],'usernames','synthetic.user','bing')
            day=date(2026,12,15);seen=[]
            with self.assertRaises(ValueError):contact_search(*args,confirmed=True,today=day,opener=lambda _:self.fail())
            self.assertTrue(contact_search(*args,confirmed=True,contact_confirmed=True,today=day,opener=lambda u:seen.append(u) or True))
            q=parse_qs(urlsplit(seen[0]).query)['q'][0]
            self.assertEqual(q,'("synthetic.user") (site:apollo.io)')
            self.assertNotIn('Fictional',q)
            self.assertNotIn('secret@',q)
            self.assertNotIn('5555550100',q)
            wrong=(*args[:6],'not-saved','bing')
            with self.assertRaises(ValueError):contact_search(*wrong,confirmed=True,contact_confirmed=True,today=day,opener=lambda _:self.fail())
            c.set_paused(True,confirmed=True)
            with self.assertRaises(ValueError):contact_search(*args,confirmed=True,contact_confirmed=True,today=day,opener=lambda _:self.fail())
            c.set_paused(False,confirmed=True)
            original=direct.validate
            calls=[]
            def changed(*a,**kw):
                calls.append(1)
                result=original(*a,**kw)
                if len(calls)==1:v.revoke(i)
                return result
            with patch.object(direct,'validate',side_effect=changed):
                with self.assertRaises(ValueError):contact_search(*args,confirmed=True,contact_confirmed=True,today=day,opener=lambda _:self.fail())

    def test_local_username_edit(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);v=Vault(root/'identity.vault',generate_key())
            attrs={'legal_name':'Fictional Person','emails':'private@example.invalid'}
            i=v.put(attrs,'self')
            before=v.get(i)
            for value in ('synthetic.user',['bad@host'],['a'],['-bad'],['a b'],['x'*65],['a'+str(n) for n in range(9)]):
                with self.assertRaises(ValueError):v.set_usernames(i,value,confirmed=True,expected=before)
            with self.assertRaises(ValueError):v.set_usernames(i,['synthetic.user'],expected=before)
            self.assertEqual(v.get(i),before)
            v.set_usernames(i,['synthetic.user','synthetic.user','other_1'],confirmed=True,expected=before)
            current=v.get(i)
            self.assertEqual(identifiers(current,'usernames'),('synthetic.user','other_1'))
            self.assertEqual(current['attributes']['emails'],attrs['emails'])
            self.assertNotIn(b'synthetic.user',(root/'identity.vault').read_bytes())
            with self.assertRaises(ValueError):v.set_usernames(i,[],confirmed=True,expected=before)
            v.set_usernames(i,[],confirmed=True,expected=current)
            self.assertEqual(v.get(i),before)
            adult=v.put(attrs,'explicit_subject_consent')
            with self.assertRaises(ValueError):v.set_usernames(adult,['synthetic.user'],confirmed=True,expected=v.get(adult))
            v.revoke(i)
            with self.assertRaises(ValueError):v.set_usernames(i,['synthetic.user'],confirmed=True,expected=before)
