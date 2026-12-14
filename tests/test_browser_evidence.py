import tempfile
import unittest
from pathlib import Path
from datetime import date
from unittest.mock import MagicMock
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.browser_evidence import session,capture

class BrowserEvidenceTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);self.c=DesktopCore(self.root);self.v=Vault(self.root/'identity.vault',generate_key())
        attrs={'legal_name':'Synthetic Person','emails':'test@example.invalid','phones':'5555550100'}
        self.profile=self.v.put(attrs,'self')
        self.url='https://apollo.io/fictional'
        self.l=self.c.exposure_ledger(self.v)
        self.i=self.l.add(self.v,self.profile,self.c.broker('apollo'),self.url,attrs,attested=True)
        self.args=(self.root,self.v,self.c.registry,self.c.delivery,self.i)
        self.factory=MagicMock()
        browser=self.factory.return_value.__enter__.return_value.chromium.launch.return_value
        self.ctx=browser.new_context.return_value
        self.page=self.ctx.new_page.return_value
        self.page.url=self.url
        self.page.goto.return_value.status=200
        self.page.goto.return_value.request.redirected_from=None
        self.text='Synthetic Person test@example.invalid 555-555-0100'
        self.page.evaluate.return_value=self.text
    def run_session(self,**kw):
        return session(*self.args,**({'confirmed':True,'select':lambda:True,'approve':lambda _:True,'today':date(2026,12,13),'playwright_factory':self.factory}|kw))
    def test_corroborated_selection(self):
        r=self.run_session()
        self.assertTrue(r['state_changed'])
        self.assertEqual(r['state'],'observed_present')
        self.assertEqual(self.l.history(self.v,self.i)[-1]['evidence']['method'],'operator_selected_browser_text')
        self.assertNotIn(self.text.encode(),(self.root/'exposures.vault').read_bytes())
        self.ctx.close.assert_called_once()
    def test_inconclusive_and_cancel(self):
        before=self.l.history(self.v,self.i)
        self.page.evaluate.return_value='Synthetic Person'
        self.assertEqual(self.run_session()['state'],'not_recorded')
        self.page.evaluate.return_value=self.text
        self.assertEqual(self.run_session(approve=lambda _:False)['state'],'cancelled')
        self.assertEqual(self.l.history(self.v,self.i),before)
    def test_redirect_and_changed_selection(self):
        self.page.goto.return_value.request.redirected_from=object()
        with self.assertRaises(ValueError):self.run_session()
        self.page.goto.return_value.request.redirected_from=None
        self.page.evaluate.side_effect=[self.text,self.text+' changed']
        with self.assertRaises(ValueError):self.run_session()
        self.assertEqual(len(self.l.history(self.v,self.i)),1)
    def test_revocation_and_oversize(self):
        self.page.evaluate.return_value='x'*65537
        with self.assertRaises(ValueError):capture(self.page,self.url)
        self.page.evaluate.return_value=self.text
        def approve(_):self.v.revoke(self.profile);return True
        with self.assertRaises(ValueError):self.run_session(approve=approve)
    def test_stale_and_unapproved(self):
        with self.assertRaises(ValueError):self.run_session(confirmed=False)
        with self.assertRaises(ValueError):self.run_session(today=date(2027,4,1))
        self.factory.assert_not_called()

    def test_literal_selection_and_save_approval(self):
        before=self.l.history(self.v,self.i)
        self.assertEqual(self.run_session(select=lambda:1)['state'],'cancelled')
        self.assertEqual(self.run_session(approve=lambda _:1)['state'],'cancelled')
        self.assertEqual(self.l.history(self.v,self.i),before)
