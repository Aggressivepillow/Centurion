import tempfile
import unittest
from pathlib import Path
from datetime import date
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.content_probe import inspect,extract,get_html,MAX_HTML
from email.message import Message
from http.client import IncompleteRead
from unittest.mock import MagicMock,patch
class ContentTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);self.c=DesktopCore(self.root);self.v=Vault(self.root/'identity.vault',generate_key())
        attrs={'legal_name':'Synthetic Person','emails':'test@example.invalid','phones':'5555550100'}
        self.p=self.v.put(attrs,'self');self.l=self.c.exposure_ledger(self.v)
        self.i=self.l.add(self.v,self.p,self.c.broker('apollo'),'https://apollo.io/fictional',attrs,attested=True)
        self.args=(self.root,self.v,self.c.registry,self.c.delivery,self.i)
        self.html=b'<html><body><main>Synthetic Person test@example.invalid 555-555-0100</main></body></html>'
    def check(self,transport,**kw):
        return inspect(*self.args,transport=transport,**({'confirmed':True,'terms_permit':True,'single_record':True,'today':date(2026,12,14)}|kw))
    def test_match_is_transient_only(self):
        before=self.l.history(self.v,self.i)
        r=self.check(lambda u:(200,self.html))
        self.assertEqual(r['classification'],'matching_text_hint')
        self.assertFalse(r['state_changed']);self.assertFalse(r['absence_established'])
        self.assertEqual(before,self.l.history(self.v,self.i))
    def test_inconclusive(self):
        for code,raw in ((404,None),(410,None),(302,None),(403,None),(200,b'<html><script>Synthetic Person test@example.invalid 555-555-0100</script></html>'),(200,b'x'*(MAX_HTML+1)),(200,self.html+b'<p>other@example.invalid</p>')):
            self.assertEqual(self.check(lambda u:(code,raw))['classification'],'inconclusive')
    def test_approval_and_changed_authorization(self):
        for field in ('confirmed','terms_permit','single_record'):
            with self.assertRaises(ValueError):self.check(lambda u:self.fail(),**{field:False})
        def revoke(u):self.v.revoke(self.p);return 200,self.html
        with self.assertRaises(ValueError):self.check(revoke)
    def test_hidden_text_not_used(self):
        self.assertEqual(extract(b'<html><body><div hidden>private</div><p>visible</p><div style="display:none">secret</div></body></html>'),'visible')

    def test_invalid_transport_status(self):
        for status in (True, '200', 99, 600):
            with self.assertRaises(ValueError):
                self.check(lambda u:(status,self.html))

    def test_get_transport_and_framing(self):
        url='https://apollo.io/fictional'
        opener=MagicMock()
        response=opener.open.return_value.__enter__.return_value
        response.status=200
        response.geturl.return_value=url
        response.read.return_value=self.html
        def headers(*pairs):
            h=Message()
            for name,value in pairs:h[name]=value
            return h
        media=('Content-Type','text/html; charset=utf-8')
        with patch('privacy_guardian.content_probe.build_opener',return_value=opener):
            response.headers=headers(media,('Content-Length',str(len(self.html))))
            self.assertEqual(get_html(url),(200,self.html))
            self.assertEqual(opener.open.call_args.args[0].get_method(),'GET')
            self.assertEqual(opener.open.call_args.args[0].get_header('Accept-encoding'),'identity')
            response.read.assert_called_once_with(MAX_HTML+1)
            for pairs in (
                (),
                (media,media),
                (media,('Content-Encoding','gzip')),
                (media,('Content-Length','1'),('Content-Length','1')),
                (media,('Content-Length','9'*100)),
                (media,('Content-Length','１２')),
                (media,('Content-Length','1'),('Transfer-Encoding','chunked')),
                (media,('Transfer-Encoding','gzip')),
                (media,('Transfer-Encoding','chunked'),('Transfer-Encoding','chunked')),
            ):
                response.read.reset_mock()
                response.headers=headers(*pairs)
                self.assertEqual(get_html(url),(200,None))
                response.read.assert_not_called()
            response.headers=headers(media,('Content-Length',str(len(self.html)+1)))
            self.assertEqual(get_html(url),(200,None))
            response.headers=headers(media)
            response.read.return_value=b'x'*(MAX_HTML+1)
            self.assertEqual(get_html(url),(200,None))
            response.read.side_effect=IncompleteRead(b'partial',10)
            self.assertEqual(get_html(url),(None,None))

    def test_unexpected_response_url_not_read(self):
        opener=MagicMock()
        response=opener.open.return_value.__enter__.return_value
        response.status=200
        response.geturl.return_value='https://other.invalid/'
        with patch('privacy_guardian.content_probe.build_opener',return_value=opener):
            self.assertEqual(get_html('https://apollo.io/fictional'),(200,None))
        response.read.assert_not_called()
