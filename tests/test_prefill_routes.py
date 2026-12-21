import unittest
from datetime import date
from privacy_guardian.playwright_assist import target,prefill,SUPPORTED,session

class Field:
    def __init__(self):self.value=''
    def is_editable(self):return True
    def input_value(self):return self.value
    def fill(self,value,timeout):self.value=value
class Inputs:
    def __init__(self,n):self.n=n;self.first=Field()
    def count(self):return self.n
    def is_editable(self):return self.first.is_editable()
    def input_value(self):return self.first.input_value()
    def fill(self,value,timeout):
        if self.n!=1:raise ValueError('Strict locator is ambiguous')
        self.first.fill(value,timeout)
    def evaluate(self,script,timeout):
        if self.n!=1:raise ValueError('Strict locator is ambiguous')
        return self.form
class Page:
    def __init__(self,url,n=1):
        self.url=url;self.inputs=Inputs(n)
        self.inputs.form={'action':url,'method':'post','target':'','overrides':False}
    def locator(self,selector):
        assert selector=='input[type="email"]:visible'
        return self.inputs
class PrefillTests(unittest.TestCase):
    def setUp(self):self.today=date(2026,12,13)
    def test_reviewed_targets(self):
        self.assertEqual(target('pdl-sale-optout',self.today),'https://www.peopledatalabs.com/do-not-sell-or-share')
        self.assertEqual(target('peopleconnect-suppression',self.today),'https://suppression.peopleconnect.us/login')
        self.assertEqual(set(SUPPORTED),{'epsilon-dms','pdl-sale-optout','peopleconnect-suppression','atdata-optout'})
        with self.assertRaises(ValueError):target('pdl-privacy',self.today)
        for pid in SUPPORTED:
            with self.assertRaises(ValueError):target(pid,date(2027,4,1))
    def test_supervised_additions_never_auto_submit(self):
        from privacy_guardian.expanded_routes import ASSISTED
        from privacy_guardian.playwright_assist import PREFILL
        self.assertEqual(len(PREFILL),25)
        self.assertTrue(set(ASSISTED).isdisjoint(SUPPORTED))
        for pid,(_,url,_) in ASSISTED.items():
            with self.subTest(pid=pid):
                self.assertEqual(target(pid,date(2026,12,20)),url)
                with self.assertRaises(ValueError):target(pid,date(2027,4,1))
                with self.assertRaisesRegex(ValueError,'Supervised prefill only'):
                    session(None,None,approved=True,confirm=lambda _:True,procedure_id=pid,submit=True,handover=lambda _:None)
                p=Page(url);prefill(p,url,'self@example.invalid',confirmed=True)
                self.assertEqual(p.inputs.first.value,'self@example.invalid')
                with self.assertRaises(ValueError):prefill(Page(url,2),url,'self@example.invalid',confirmed=True)

    def test_exact_page_and_approval(self):
        for pid in SUPPORTED:
            url=target(pid,self.today);p=Page(url)
            with self.assertRaises(ValueError):prefill(p,url,'self@example.invalid')
            self.assertEqual(p.inputs.first.value,'')
            self.assertEqual(prefill(p,url,'self@example.invalid',confirmed=True),'prefilled_not_submitted')
            self.assertEqual(p.inputs.first.value,'self@example.invalid')
    def test_reject_changed_or_ambiguous(self):
        url=target('pdl-sale-optout',self.today)
        for page in (Page(url,2),Page(url,0),Page(url+'?changed=1'),Page('https://evil.invalid/form')):
            with self.assertRaises(ValueError):prefill(page,url,'self@example.invalid',confirmed=True)
            self.assertEqual(page.inputs.first.value,'')
    def test_session_refuses_unapproved(self):
        with self.assertRaises(ValueError):session(None,'fictional',procedure_id='pdl-sale-optout')

    def test_strict_locator_and_disclosure_validation(self):
        url=target('pdl-sale-optout',self.today)
        for email in ('@example.invalid','synthetic@','a b@example.invalid'):
            p=Page(url)
            with self.assertRaises(ValueError):prefill(p,url,email,confirmed=True)
            self.assertEqual(p.inputs.first.value,'')
        p=Page(url)
        with self.assertRaises(ValueError):prefill(p,url,'self@example.invalid',confirmed=1)
        self.assertEqual(p.inputs.first.value,'')
        def changing():
            p.inputs.n=2
            return ''
        p.inputs.input_value=changing
        with self.assertRaises(ValueError):prefill(p,url,'self@example.invalid',confirmed=True)
        self.assertEqual(p.inputs.first.value,'')

    def test_name_field_must_be_unique_empty_and_separately_approved(self):
        from privacy_guardian.playwright_assist import prefill_name
        url=target('pdl-sale-optout',self.today)
        p=Page(url)
        p.locator=lambda selector:p.inputs
        self.assertFalse(prefill_name(p,url,'Synthetic Person',confirm=lambda _:1))
        self.assertEqual(p.inputs.first.value,'')
        def changed(_):
            p.inputs.n=2
            return True
        self.assertFalse(prefill_name(p,url,'Synthetic Person',confirm=changed))
        self.assertEqual(p.inputs.first.value,'')
        p.inputs.n=1
        self.assertTrue(prefill_name(p,url,'Synthetic Person',confirm=lambda _:True))
        self.assertEqual(p.inputs.first.value,'Synthetic Person')
