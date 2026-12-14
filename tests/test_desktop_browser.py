import tempfile
import unittest
from pathlib import Path
from datetime import date
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.playwright_assist import session,target

class Field:
    def __init__(self):self.value=''
    def count(self):return 1
    @property
    def first(self):return self
    def is_editable(self):return True
    def input_value(self):return self.value
    def fill(self,value,timeout):self.value=value
    def evaluate(self,script,timeout):return self.form
class Fake:
    def __init__(self):
        self.field=Field();self.name_field=Field();self.chromium=self;self.closed=0
    def __enter__(self):return self
    def __exit__(self,*args):pass
    def launch(self,**kwargs):self.options=kwargs;return self
    def new_context(self,**kwargs):self.context_options=kwargs;return self
    def new_page(self):return self
    def goto(self,url,**kwargs):
        self.url=url
        self.field.form=self.name_field.form={'action':url,'method':'post','target':'','overrides':False}
    def locator(self,selector):return self.name_field if 'autocomplete' in selector else self.field
    def close(self):self.closed+=1
class DesktopBrowserTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);self.c=DesktopCore(self.root)
        self.v=Vault(self.root/'identity.vault',generate_key())
        self.i=self.v.put({'legal_name':'Synthetic','emails':'synthetic@example.invalid'},'self')
        self.fake=Fake()
    def run_session(self,**kwargs):
        options={'approved':True,'confirm':lambda _:True,'finish':lambda:None,'channel':'msedge','today':date(2026,12,13),'playwright_factory':lambda:self.fake}|kwargs
        return self.c.browser_prefill(self.v,self.i,'pdl-sale-optout',**options)
    def test_approved_and_closed(self):
        events=[]
        self.assertEqual(self.run_session(finish=lambda:events.append('finished')),'prefilled_not_submitted')
        self.assertEqual(self.fake.field.value,'synthetic@example.invalid')
        self.assertEqual(events,['finished'])
        self.assertEqual(self.fake.options['channel'],'msedge')
        self.assertTrue(self.fake.options['chromium_sandbox'])
        self.assertEqual(self.fake.closed,2)
        self.assertFalse(self.fake.context_options['accept_downloads'])
    def test_cancel(self):
        self.assertEqual(self.run_session(confirm=lambda _:False),'cancelled')
        self.assertEqual(self.fake.field.value,'')
        self.assertEqual(self.fake.closed,2)
    def test_pause_during_confirmation(self):
        def confirm(_):
            self.c.set_paused(True,confirmed=True)
            return True
        with self.assertRaises(ValueError):self.run_session(confirm=confirm)
        self.assertEqual(self.fake.field.value,'')
        self.assertEqual(self.fake.closed,2)
    def test_revoked_profile(self):
        self.v.revoke(self.i)
        with self.assertRaises(ValueError):self.run_session()
        self.assertEqual(self.fake.closed,0)

    def test_atdata_email_only(self):
        self.assertEqual(target('atdata-optout',date(2026,12,14)),'https://instantdata.atdata.com/optout')
        self.assertEqual(self.c.browser_prefill(self.v,self.i,'atdata-optout',approved=True,confirm=lambda _:True,finish=lambda:None,today=date(2026,12,14),playwright_factory=lambda:self.fake),'prefilled_not_submitted')
        self.assertEqual(self.fake.url,'https://instantdata.atdata.com/optout')
        self.assertEqual(self.fake.field.value,'synthetic@example.invalid')
        self.assertEqual(self.c.delivery.list(),[])
        self.assertEqual(self.c.operations.status()['cases'],[])
    def test_atdata_stale_and_cancel(self):
        with self.assertRaises(ValueError):target('atdata-optout',date(2027,4,1))
        self.assertEqual(self.c.browser_prefill(self.v,self.i,'atdata-optout',approved=True,confirm=lambda _:False,finish=lambda:None,today=date(2026,12,14),playwright_factory=lambda:self.fake),'cancelled')
        self.assertEqual(self.fake.field.value,'')

    def test_requires_literal_consent(self):
        with self.assertRaises(ValueError):self.run_session(approved=1)
        self.assertEqual(self.fake.closed,0)
        self.assertEqual(self.run_session(confirm=lambda _:1),'cancelled')
        self.assertEqual(self.fake.field.value,'')
        self.assertEqual(self.fake.closed,2)

    def test_profile_revoked_during_confirmation(self):
        def confirm(_):
            self.v.revoke(self.i)
            return True
        with self.assertRaises(ValueError):self.run_session(confirm=confirm)
        self.assertEqual(self.fake.field.value,'')
        self.assertEqual(self.fake.closed,2)

    def test_optional_pdl_name_separate_approval(self):
        seen=[]
        self.assertEqual(self.run_session(confirm_name=lambda name:seen.append(name) or True),'prefilled_email_and_name_not_submitted')
        self.assertEqual(seen,['Synthetic'])
        self.assertEqual(self.fake.name_field.value,'Synthetic')
        self.assertEqual(self.fake.field.value,'synthetic@example.invalid')
        self.assertEqual(self.c.delivery.list(),[])
    def test_optional_name_cancel_and_unmatched(self):
        self.assertEqual(self.run_session(confirm_name=lambda _:False),'prefilled_not_submitted')
        self.assertEqual(self.fake.name_field.value,'')
        self.fake=Fake()
        self.fake.name_field.count=lambda:0
        self.assertEqual(self.run_session(confirm_name=lambda _:self.fail('no unique name field')),'prefilled_not_submitted')
    def test_pause_during_field_inspection(self):
        def pause():
            self.c.set_paused(True,confirmed=True)
            return ''
        self.fake.field.input_value=pause
        with self.assertRaises(ValueError):self.run_session()
        self.assertEqual(self.fake.field.value,'')
    def test_revocation_during_name_confirmation(self):
        def revoke(_):
            self.v.revoke(self.i)
            return True
        with self.assertRaises(ValueError):self.run_session(confirm_name=revoke)
        self.assertEqual(self.fake.name_field.value,'')
        self.assertEqual(self.fake.field.value,'synthetic@example.invalid')
        self.assertEqual(self.fake.closed,2)

    def test_unsafe_form_destinations_never_prefill(self):
        for change in ({'action':'https://evil.invalid/collect'},{'method':'get'},
                       {'target':'_blank'},{'overrides':True},
                       {'action':'https://www.peopledatalabs.com/optout?redirect=other'},
                       {'action':'https://www.peopledatalabs.com@evil.invalid/collect'}):
            with self.subTest(change=change):
                self.fake=Fake()
                def confirm(_):
                    self.fake.field.form=dict(self.fake.field.form,**change)
                    return True
                with self.assertRaises(ValueError):self.run_session(confirm=confirm)
                self.assertEqual(self.fake.field.value,'')
                self.assertEqual(self.fake.closed,2)
    def test_form_changes_after_initial_validation(self):
        original=self.fake.field.evaluate
        calls=[]
        def evaluate(*args,**kw):
            calls.append(1)
            info=dict(original(*args,**kw))
            if len(calls)>1:info['method']='get'
            return info
        self.fake.field.evaluate=evaluate
        with self.assertRaises(ValueError):self.run_session()
        self.assertEqual(self.fake.field.value,'')
