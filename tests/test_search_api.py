import json
import tempfile
import unittest
from pathlib import Path
from datetime import datetime,timezone,timedelta
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.search_api import SearchBudget,MAX_MONTHLY
class SearchTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);self.c=DesktopCore(self.root);self.v=Vault(self.root/'identity.vault',generate_key())
        self.i=self.v.put({'legal_name':'Fictional Subject','emails':'private@example.invalid','phones':'5555550100'},'self')
        self.now=datetime(2026,12,13,tzinfo=timezone.utc)
    def query(self,transport,**kw):
        args={'confirmed':True,'billing_confirmed':True,'now':self.now}|kw
        return self.c.search_candidates(self.v,self.i,'apollo','fake-key',transport=transport,**args)
    def test_transient_filtered_results(self):
        def transport(payload,key):
            self.assertEqual(payload['q'],'site:apollo.io "Fictional Subject"')
            self.assertNotIn('private@example.invalid',str(payload))
            self.assertNotIn('5555550100',str(payload))
            return json.dumps({'web':{'results':[{'url':u,'description':'private snippet'} for u in (
                'https://apollo.io/fictional','https://apollo.io/fictional','https://evil.invalid/record',
                'https://apollo.io/?query=private','https://apollo.io/','http://apollo.io/record')]}}).encode()
        r=self.query(transport)
        self.assertEqual(r['urls'],['https://apollo.io/fictional'])
        self.assertFalse(r['exposure_verified'])
        self.assertFalse((self.root/'exposures.vault').exists())
        raw=(self.root/'search-budget.db').read_bytes()
        for value in (b'Fictional Subject',b'fake-key',b'apollo.io',b'private snippet'):
            self.assertNotIn(value,raw)
    def test_explicit_consent(self):
        with self.assertRaises(ValueError):self.query(lambda *a:self.fail(),billing_confirmed=False)
        with self.assertRaises(ValueError):self.query(lambda *a:self.fail(),confirmed=False)
        self.v.revoke(self.i)
        with self.assertRaises(ValueError):self.query(lambda *a:self.fail())
        self.assertFalse((self.root/'search-budget.db').exists())
    def test_attempts_and_cooldown(self):
        with self.assertRaises(ValueError):self.query(lambda *a:b'invalid')
        with self.assertRaises(ValueError):self.query(lambda *a:self.fail())
        r=self.query(lambda *a:b'{"web":{"results":[]}}',now=self.now+timedelta(minutes=1))
        self.assertEqual(r['monthly_attempts'],2)
    def test_monthly_limit(self):
        b=SearchBudget(self.root)
        for i in range(MAX_MONTHLY):self.assertEqual(b.reserve(self.now+timedelta(minutes=i)),i+1)
        with self.assertRaises(ValueError):b.reserve(self.now+timedelta(minutes=MAX_MONTHLY))
        self.assertEqual(b.reserve(datetime(2027,1,1,tzinfo=timezone.utc)),1)
    def test_pause_and_size_limit(self):
        self.c.set_paused(True,confirmed=True)
        with self.assertRaises(ValueError):self.query(lambda *a:self.fail())
        self.c.set_paused(False,confirmed=True)
        with self.assertRaises(ValueError):self.query(lambda *a:b'x'*(512*1024+1))

    def test_literal_consent_and_revocation_after_budget(self):
        from unittest.mock import patch
        for key in ('confirmed','billing_confirmed'):
            with self.assertRaises(ValueError):self.query(lambda *a:self.fail(),**{key:1})
        self.assertFalse((self.root/'search-budget.db').exists())
        original=SearchBudget.reserve
        def revoke(budget,now):
            used=original(budget,now)
            self.v.revoke(self.i)
            return used
        with patch.object(SearchBudget,'reserve',revoke):
            with self.assertRaises(ValueError):self.query(lambda *a:self.fail('Unexpected disclosure'))
