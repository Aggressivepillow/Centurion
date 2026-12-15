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
