import tempfile
import unittest
from pathlib import Path
from datetime import date
from unittest.mock import patch,MagicMock
from urllib.error import HTTPError
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.listing_probe import probe,classify,head,NoRedirect

class ProbeTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);self.c=DesktopCore(self.root);self.v=Vault(self.root/'identity.vault',generate_key())
        self.attrs={'legal_name':'Synthetic Person','emails':'test@example.invalid','phones':'5555550100'}
        self.profile=self.v.put(self.attrs,'self');self.today=date(2026,12,13)
        self.l=self.c.exposure_ledger(self.v)
        self.i=self.l.add(self.v,self.profile,self.c.broker('apollo'),'https://apollo.io/fictional',self.attrs,attested=True)
        self.args=(self.root,self.v,self.c.registry,self.c.delivery,self.i)
    def test_status_only(self):
        before=self.l.get(self.i);history=self.l.history(self.v,self.i);seen=[]
        for status,hint in ((404,'not_found_status_hint'),(410,'not_found_status_hint'),(302,'redirect_not_followed'),(403,'access_blocked_or_limited'),(429,'access_blocked_or_limited'),(405,'head_not_supported'),(200,'reachable_status_only'),(None,'network_unavailable')):
            r=probe(*self.args,confirmed=True,today=self.today,transport=lambda u:seen.append(u) or status)
            self.assertEqual(r['classification'],hint)
            self.assertFalse(r['absence_established']);self.assertFalse(r['state_changed'])
        self.assertEqual(seen,['https://apollo.io/fictional']*8)
        self.assertEqual(self.l.get(self.i),before);self.assertEqual(self.l.history(self.v,self.i),history)
    def test_approval_freshness_and_pause(self):
        def never(u):self.fail('Unexpected request')
        with self.assertRaises(ValueError):probe(*self.args,today=self.today,transport=never)
        with self.assertRaises(ValueError):probe(*self.args,confirmed=True,today=date(2027,4,1),transport=never)
        self.c.set_paused(True,confirmed=True)
        with self.assertRaises(ValueError):probe(*self.args,confirmed=True,today=self.today,transport=never)
    def test_unmapped_or_delegated_host(self):
        for broker,url in [('spokeo','https://spokeo.com/fictional'),('apollo','https://other.apollo.io/fictional')]:
            i=self.l.add(self.v,self.profile,self.c.broker(broker),url,self.attrs,attested=True)
            with self.assertRaises(ValueError):probe(*self.args[:-1],i,confirmed=True,today=self.today,transport=lambda u:self.fail())
    def test_revocation_during_request(self):
        def transport(u):self.v.revoke(self.profile);return 404
        with self.assertRaises(ValueError):probe(*self.args,confirmed=True,today=self.today,transport=transport)
    def test_malformed_http_response_is_inconclusive(self):
        from http.client import BadStatusLine, RemoteDisconnected, IncompleteRead
        for error in (BadStatusLine('invalid'), RemoteDisconnected(), IncompleteRead(b'')):
            with self.subTest(error=type(error).__name__):
                opener=MagicMock()
                opener.open.side_effect=error
                with patch('privacy_guardian.listing_probe.build_opener',return_value=opener):
                    result=probe(*self.args,confirmed=True,today=self.today)
                self.assertEqual(result['classification'],'network_unavailable')
                self.assertFalse(result['absence_established'])
                self.assertFalse(result['state_changed'])
                self.assertTrue(result['manual_inspection_required'])

    def test_head_transport(self):
        opener=MagicMock()
        response=opener.open.return_value.__enter__.return_value
        response.status=200
        with patch('privacy_guardian.listing_probe.build_opener',return_value=opener):
            self.assertEqual(head('https://example.invalid/listing'),200)
            req=opener.open.call_args.args[0]
            self.assertEqual(req.get_method(),'HEAD')
            response.read.assert_not_called()
            opener.open.side_effect=HTTPError(req.full_url,302,'redirect',{},None)
            self.assertEqual(head(req.full_url),302)
        self.assertIsNone(NoRedirect().redirect_request(None,None,302,None,{},'https://other.invalid/'))
