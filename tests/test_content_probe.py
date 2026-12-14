import tempfile
import unittest
from pathlib import Path
from datetime import date
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.content_probe import inspect,extract,MAX_HTML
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
