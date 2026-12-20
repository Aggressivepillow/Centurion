"""Roadmap Phase 3 end-to-end: real Chromium against local fixture pages served by request interception.
No request leaves the machine: every URL is fulfilled or aborted by the route handler. Fictional profile only."""
import os
import tempfile
import unittest
from pathlib import Path
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.playwright_assist import target
from playwright.sync_api import sync_playwright

PAGE='''<!doctype html><html><body><h1>Opt out</h1>
<form method="post" action="{action}">{extra}
<label>Email <input type="email" name="email"></label>
{buttons}</form></body></html>'''

class Server:
    """Route handler standing in for the broker site."""
    def __init__(self,url,extra='',buttons='<button>Submit</button>',after='<p>Thank you. Your request was received.</p>'):
        self.url=url;self.extra=extra;self.buttons=buttons;self.after=after;self.posts=[];self.aborted=[]
    def __call__(self,route):
        r=route.request
        if r.url==self.url and r.method=='GET':
            return route.fulfill(status=200,content_type='text/html',body=PAGE.format(action=self.url+'/submit',extra=self.extra,buttons=self.buttons))
        if r.url==self.url+'/submit' and r.method=='POST':
            self.posts.append(r.post_data or '')
            return route.fulfill(status=200,content_type='text/html',body='<!doctype html><html><body>'+self.after+'</body></html>')
        self.aborted.append(r.url);return route.abort()

def factory(server):
    """Wrap sync_playwright so every new context routes all traffic to the fixture server."""
    exe=os.environ.get('PG_TEST_CHROMIUM')
    class Browser:
        def __init__(self,b):self.b=b
        def new_context(self,**kw):
            c=self.b.new_context(**kw);c.route('**/*',server);return c
        def close(self):self.b.close()
    class Chromium:
        def __init__(self,c):self.c=c
        def launch(self,**kw):
            if exe:kw['executable_path']=exe
            # Route interception answers every request, but Chromium may still preconnect to the real host.
            # Resolve nothing and use a dead local proxy so no connection can leave the machine.
            kw['args']=['--host-resolver-rules=MAP * ~NOTFOUND','--proxy-server=http://127.0.0.1:9','--proxy-bypass-list=<-loopback>']
            if os.environ.get('PG_TEST_NO_SANDBOX')=='1':kw['chromium_sandbox']=False  # root-only local containers
            return Browser(self.c.launch(**kw))
    class P:
        def __enter__(self):
            self.cm=sync_playwright();p=self.cm.__enter__();self.chromium=Chromium(p.chromium);return self
        def __exit__(self,*a):return self.cm.__exit__(*a)
    return P

class OneClickFormTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.core=DesktopCore(Path(t.name).resolve());self.v=self.core.initialize_vault('synthetic-one-click-passphrase')
        self.p=self.v.put({'legal_name':'Fictional Click Person','emails':'click@example.invalid'},'self')
        self.handed=[]
    def click(self,server,procedure='atdata-optout'):
        return self.core.one_click_form(self.v,self.p,procedure,approved=True,confirm=lambda _:True,handover=self.handed.append,playwright_factory=factory(server))
    def state(self,procedure='atdata-optout'):
        return next(r['state'] for r in self.core.operations.status()['cases'] if r['procedure_id']==procedure)

    def test_clean_form_is_submitted_once_and_recorded(self):
        s=Server(target('atdata-optout'))
        self.assertEqual(self.click(s),'submitted')
        self.assertEqual(len(s.posts),1);self.assertIn('click%40example.invalid',s.posts[0])
        self.assertEqual(self.state(),'submitted');self.assertEqual(self.handed,[])
        with self.assertRaises(ValueError):self.click(Server(target('atdata-optout')))  # never resubmits by itself

    def test_rejection_after_post_is_never_recorded(self):
        s=Server(target('atdata-optout'),after='<p>Submission failed. Please try again.</p>')
        self.assertEqual(self.click(s),'handed_over_unconfirmed')
        self.assertEqual(len(s.posts),1);self.assertEqual(self.state(),'not_started')
        self.assertEqual(self.handed,['handed_over_unconfirmed'])

    def test_check_email_page_is_reported(self):
        s=Server(target('atdata-optout'),after='<p>We have sent you an email. Please verify your email to finish.</p>')
        self.assertEqual(self.click(s),'submitted_check_email');self.assertEqual(self.state(),'submitted')

    def test_captcha_before_submit_hands_over_without_clicking(self):
        for extra in ('<div class="g-recaptcha" data-sitekey="fixture"></div>','<div class="cf-turnstile"></div>','<input type="password" name="pw">'):
            with self.subTest(extra=extra):
                self.setUp();s=Server(target('atdata-optout'),extra=extra)
                self.assertEqual(self.click(s),'handed_over_challenge')
                self.assertEqual(s.posts,[]);self.assertEqual(self.state(),'not_started');self.assertEqual(self.handed,['handed_over_challenge'])

    def test_required_choices_stay_with_the_owner(self):
        for extra in ('<input type="checkbox" name="agree" required>','<select name="state" required><option value="">Choose</option><option>X</option></select>'):
            with self.subTest(extra=extra):
                self.setUp();s=Server(target('atdata-optout'),extra=extra)
                self.assertEqual(self.click(s),'handed_over_incomplete');self.assertEqual(s.posts,[])

    def test_ambiguous_submit_controls_hand_over(self):
        for buttons in ('<button>Opt out</button><button>Delete</button>','','<button type="button">Next</button>'):
            with self.subTest(buttons=buttons):
                self.setUp();s=Server(target('atdata-optout'),buttons=buttons)
                self.assertEqual(self.click(s),'handed_over_no_single_submit');self.assertEqual(s.posts,[])

    def test_challenge_after_click_is_not_recorded(self):
        s=Server(target('atdata-optout'),after='<div class="h-captcha" data-sitekey="fixture"></div>')
        self.assertEqual(self.click(s),'handed_over_challenge_after_click')
        self.assertEqual(self.state(),'not_started');self.assertEqual(self.handed,['handed_over_challenge_after_click'])

    def test_pause_stops_before_anything_happens(self):
        from privacy_guardian.controls import set_paused
        set_paused(self.core.root,True,confirmed=True)
        s=Server(target('atdata-optout'))
        with self.assertRaises(Exception):self.click(s)
        self.assertEqual(s.posts,[])

if __name__=='__main__':unittest.main()
