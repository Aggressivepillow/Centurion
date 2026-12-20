"""Roadmap Phase 3 unit tests without a browser (the real-Chromium flow is in tests_browser/test_one_click_forms.py)."""
import tempfile
import unittest
from pathlib import Path
from unittest import mock
from privacy_guardian import playwright_assist as pa
from privacy_guardian.desktop_core import DesktopCore

class Locator:
    def __init__(self,page,selector):self.page=page;self.selector=selector
    def count(self):
        if 'email' in self.selector and self.page.clicked:return 0
        if self.selector==pa.CHALLENGE:return self.page.challenge
        if self.selector==pa.SUBMIT_CONTROL:return self.page.buttons
        return 1
    def input_value(self):return 'click@example.invalid'
    def evaluate(self,script,timeout):
        if script==pa.FIELD_FORM:return {'action':self.page.url+'/submit','method':'post','target':'','overrides':False}
        return self.page.info
    def locator(self,selector):return Locator(self.page,selector)
    def click(self,timeout):
        p=self.page;p.clicked+=1
        if p.status is None:raise TimeoutError
        p.url+='/submit'
        request=mock.Mock(method='POST',frame=p.main_frame)
        request.is_navigation_request.return_value=True
        p.listener(mock.Mock(request=request,url=p.url,status=p.status))
    def inner_text(self,timeout):return self.page.after

class Page:
    url='https://instantdata.atdata.com/optout'
    main_frame=object()
    def on(self,event,listener):self.listener=listener
    def remove_listener(self,event,listener):self.listener=None
    def __init__(self,challenge=0,info=None,buttons=1,after='Thank you. Your request was received.',status=200):
        self.status=status
        self.challenge=challenge;self.info=info or {'valid':True,'submits':1,'shown':1};self.buttons=buttons;self.after=after;self.clicked=0
    def locator(self,selector):return Locator(self,selector)
    def wait_for_load_state(self,*a,**k):pass
    def wait_for_timeout(self,ms):pass

class SubmitFormTests(unittest.TestCase):
    def outcome(self,page):return pa.submit_form(page,Page.url),page.clicked
    def test_clean_form_clicks_once(self):
        self.assertEqual(self.outcome(Page()),('submitted',1))
        self.assertEqual(self.outcome(Page(after='Please check your email to confirm')),('submitted_check_email',1))
    def test_rejected_and_uncertain_posts_require_review(self):
        for page in (Page(after='Submission failed. Please try again.'),Page(after=''),Page(after='Thanks'),
                     Page(after='Error. Please check your email to confirm.'),Page(status=503),Page(status=None)):
            with self.subTest(body=page.after,status=page.status):
                self.assertEqual(self.outcome(page),('handed_over_unconfirmed',1))
                self.assertIsNone(page.listener)

    def test_stops_without_clicking(self):
        for page,expected in ((Page(challenge=1),'handed_over_challenge'),(Page(info={'valid':False,'submits':1,'shown':1}),'handed_over_incomplete'),
                              (Page(info={'valid':True,'submits':2,'shown':2}),'handed_over_no_single_submit'),(Page(buttons=0),'handed_over_no_single_submit')):
            with self.subTest(expected=expected):self.assertEqual(self.outcome(page),(expected,0))
    def test_pause_raised_by_guard_stops_before_click(self):
        page=Page()
        def guard():raise ValueError('External operations are paused')
        with self.assertRaises(ValueError):pa.submit_form(page,Page.url,guard=guard)
        self.assertEqual(page.clicked,0)
    def test_changed_url_hands_over(self):
        page=Page();page.url='https://instantdata.atdata.com.evil.invalid/optout'
        self.assertEqual(pa.submit_form(page,Page.url),'handed_over_changed_page')

class OneClickRecordingTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.core=DesktopCore(Path(t.name).resolve());self.v=self.core.initialize_vault('synthetic-one-click-passphrase')
        self.p=self.v.put({'legal_name':'Fictional Click Person','emails':'click@example.invalid'},'self')
    def click(self,outcome):
        with mock.patch.object(pa,'session',return_value=outcome) as s:
            r=self.core.one_click_form(self.v,self.p,'atdata-optout',approved=True,confirm=lambda _:True,handover=lambda _:None)
        self.assertTrue(s.call_args.kwargs['submit'])
        return r
    def state(self):return next(r['state'] for r in self.core.operations.status()['cases'] if r['procedure_id']=='atdata-optout')
    def test_hand_over_records_nothing(self):
        self.assertEqual(self.click('handed_over_unconfirmed'),'handed_over_unconfirmed');self.assertEqual(self.state(),'not_started')
        self.assertEqual(self.click('handed_over_challenge'),'handed_over_challenge');self.assertEqual(self.state(),'not_started')
    def test_submission_is_recorded_and_never_repeated(self):
        self.click('submitted_check_email');self.assertEqual(self.state(),'submitted')
        with self.assertRaises(ValueError):self.click('submitted')
        self.assertEqual([h['action'] for h in self.core.operations.history()],['start','record_submitted'])
    def test_session_requires_hand_over_callback(self):
        with self.assertRaises(ValueError):
            pa.session(self.v,self.p,approved=True,confirm=lambda _:True,procedure_id='atdata-optout',submit=True,playwright_factory=lambda:self.fail())

if __name__=='__main__':unittest.main()
