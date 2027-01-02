"""Filling several boxes of a reviewed form: real Chromium against local fixture pages. Nothing leaves the machine. Fictional profile only."""
import tempfile
import unittest
from pathlib import Path
from unittest import mock
from privacy_guardian import form_fill
from privacy_guardian.browser_assist import reviewed_url
from privacy_guardian.desktop_core import DesktopCore
from tests_browser.test_one_click_forms import factory

PID='focus-usa-optout'
CODES=tuple('name email street city state zip'.split())
VALUES={'first':'Fictional','last':'Person','email':'form@example.invalid','street':'10 Example St','city':'Sampletown','state':'PA','zip':'19000'}
STATE='<label>State <select name="st"><option value="">Choose</option><option value="38">Pennsylvania</option><option value="39">Ohio</option></select></label>'
BOXES={'first':'<label>First Name * <input name="a"></label>','last':'<label for="l">Last Name (Required)</label><input id="l" name="b">',
       'email':'<input type="email" name="c" placeholder="Email Address">','again':'<label>Confirm Email <input type="email" name="g"></label>','street':'<input name="d" aria-label="Street Address">',
       'city':'<label>City: <input name="e"></label>','state':STATE,'zip':'<label>ZIP Code <input name="f" autocomplete="postal-code"></label>'}
EXTRA='<label>Reason <input name="reason"></label><label><input type="checkbox" name="agree" required> I agree</label><button>Send</button>'
NEWSLETTER='<form method="post" action="/news"><input type="email" placeholder="Email"><button>Join</button></form>'
READ='''() => Object.fromEntries(Array.from(document.querySelectorAll('input,select')).filter(e => e.name).map(e => [e.name, e.type === 'checkbox' ? e.checked : e.value]))'''

class Site:
    def __init__(self,url,boxes=BOXES,extra=EXTRA,after='',action='/send#gf_2',method='post',target=''):
        self.url=url;self.sent=[]
        self.body=f'<!doctype html><html><body>{NEWSLETTER}<form method="{method}" action="{action}" target="{target}">{"".join(boxes.values())}{extra}</form>{after}</body></html>'
    def __call__(self,route):
        r=route.request
        if r.url.rstrip('/')==self.url.rstrip('/') and r.method=='GET':return route.fulfill(status=200,content_type='text/html',body=self.body)
        self.sent.append((r.method,r.url));return route.abort()

class Answering(Site):
    """Takes the form and shows one answer page."""
    def __init__(self,url,answer,**kw):super().__init__(url,**kw);self.answer=answer;self.posts=[]
    def __call__(self,route):
        r=route.request
        if r.method=='POST' and r.url.split('#')[0].endswith('/send'):
            self.posts.append(r.post_data or '');return route.fulfill(status=200,content_type='text/html',body='<!doctype html><html><body>'+self.answer+'</body></html>')
        return super().__call__(route)

class FormFillTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        core=DesktopCore(Path(t.name).resolve());self.core=core;self.v=core.initialize_vault('synthetic-form-fill-passphrase')
        self.p=self.v.put({'legal_name':'Fictional Person','emails':'form@example.invalid'},'self');self.url=reviewed_url(PID)
        patch=mock.patch.dict(form_fill.READY,{PID:CODES});patch.start();self.addCleanup(patch.stop)
        self.problem='not called';self.seen=None;self.shows=[]
    def go(self,site,values=VALUES,choose=None):
        make=factory(site);pages=[];test=self
        class Watching(make):
            def __enter__(self):
                p=super().__enter__();launch=p.chromium.launch
                def wrapped(**kw):
                    b=launch(**kw);new=b.new_context
                    def context(**k):
                        c=new(**k);c.on('page',pages.append);return c
                    b.new_context=context;return b
                p.chromium.launch=wrapped;return p
        def finish(problem,accepted):test.problem=problem;test.seen=pages[0].evaluate(READ)
        return form_fill.session(self.v,self.p,PID,values,approved=True,finish=finish,choose=choose and (lambda what,ready:(choose(pages[0],what),test.shows.append(ready()))),playwright_factory=Watching)
    def nothing(self,site,values=VALUES):
        self.assertEqual(self.go(site,values),[]);self.assertTrue(self.problem)
        self.assertFalse([v for k,v in self.seen.items() if v and k!='kept'],self.seen);self.assertEqual(site.sent,[])

    def test_every_box_goes_in_its_own_place_and_nothing_is_sent(self):
        s=Site(self.url);self.assertEqual(self.go(s),sorted(VALUES));self.assertIsNone(self.problem)
        self.assertEqual(self.seen,{'a':'Fictional','b':'Person','c':'form@example.invalid','d':'10 Example St','e':'Sampletown','st':'38','f':'19000','g':'form@example.invalid','reason':'','agree':False})
        self.assertEqual(s.sent,[])
    def test_order_on_the_page_does_not_matter(self):
        s=Site(self.url,dict(reversed(BOXES.items())));self.go(s);self.assertEqual((self.seen['a'],self.seen['b'],self.seen['f']),('Fictional','Person','19000'))
    def test_a_changed_form_gets_nothing(self):
        for name,boxes in {'missing box':{k:v for k,v in BOXES.items() if k!='zip'},'two alike':{**BOXES,'x':'<label>City <input name="e2"></label>'},
                'renamed':{**BOXES,'city':'<label>Place of birth <input name="e"></label>'},'state gone':{**BOXES,'state':STATE.replace('Pennsylvania','Quebec')},
                'label and hint disagree':{**BOXES,'last':'<label>Last name <input name="b" autocomplete="given-name"></label>'},
                'trap':{**BOXES,'city':'<div style="position:absolute;left:-9999px"><label>City <input name="e"></label></div>'}}.items():
            with self.subTest(name):self.nothing(Site(self.url,boxes))
    def test_unsafe_or_guarded_pages_get_nothing(self):
        self.nothing(Site(self.url,action='https://elsewhere.invalid/send'));self.nothing(Site(self.url,method='get'))
        self.nothing(Site(self.url,extra=EXTRA+'<input type="password">'))
        self.nothing(Site(self.url,{**BOXES,'city':'<label>City <input name="kept" value="Already"></label>'}))
    def test_only_the_known_form_plugin_may_answer_into_a_frame(self):
        self.assertEqual(self.go(Site(self.url,target='gform_ajax_frame_2')),sorted(VALUES));self.nothing(Site(self.url,target='_blank'))
        self.nothing(Site(self.url,target='gform_ajax_frame_2',action='https://elsewhere.invalid/send'))
    def test_human_check_is_left_alone(self):
        s=Site(self.url,extra=EXTRA+'<div class="g-recaptcha" data-sitekey="fixture"></div>')
        self.assertEqual(self.go(s),sorted(VALUES));self.assertEqual(s.sent,[]);self.assertFalse(self.seen['agree'])
    def test_boxes_swapped_while_filling_stop_it(self):
        swap="<script>document.querySelector('[name=a]').addEventListener('input',()=>{document.querySelector('[for=l]').textContent='Password hint'})</script>"
        s=Site(self.url,after=swap);self.assertEqual(self.go(s),[]);self.assertIn('changed',self.problem);self.assertEqual(self.seen['b'],'')
    def test_boxes_behind_a_choice_wait_for_the_owner(self):
        hidden=Site(self.url,after='''<script>const f=document.forms[1];f.style.display='none';document.body.insertAdjacentHTML('beforeend','<button id="pick">Remove</button>');
            document.getElementById('pick').onclick=()=>{f.style.display=''}</script>''');asked=[]
        def pick(page,what):
            asked.append(what);self.assertFalse(any(v for k,v in page.evaluate(READ).items()));page.click('#pick')
        with mock.patch.dict(form_fill.CHOICE,{PID:'pick Remove'}):
            self.assertEqual(self.go(hidden,choose=pick),sorted(VALUES));self.assertEqual((asked,self.shows),(['pick Remove'],[True]));self.assertEqual(hidden.sent,[])
            self.assertEqual(self.go(hidden,choose=lambda *a:None),[]);self.assertTrue(self.problem);self.assertEqual(self.shows,[True,False])
            with self.assertRaises(ValueError):self.go(hidden)
    def test_pausing_during_the_choice_enters_nothing(self):
        from privacy_guardian.controls import set_paused
        self.problem='not called';site=Site(self.url)
        with mock.patch.dict(form_fill.CHOICE,{PID:'pick Remove'}):
            with self.assertRaises(Exception):self.go(site,choose=lambda *a:set_paused(self.core.root,True,confirmed=True))
        self.assertEqual(self.problem,'not called');self.assertEqual(site.sent,[])
    def send(self,site,unattended=True):
        heard=[];self.problem='not called'
        done=form_fill.session(self.v,self.p,PID,VALUES,approved=True,finish=lambda p,_:setattr(self,'problem',p),sending=heard.append,unattended=unattended,playwright_factory=factory(site))
        return heard,done
    def test_sends_once_when_nothing_else_is_asked(self):
        plain='<button>Send</button>'
        for after,outcome in {'<p>Thank you. Your request was received.</p>':'submitted','<p>Check your email to confirm your request</p>':'submitted_check_email','<p>Error, try again. Your request was received.</p>':'handed_over_unconfirmed',
                '<p>Thanks for contacting us! We will be in touch with you shortly.</p>':'submitted','<p>Hello</p>':'handed_over_unconfirmed','<p>Once your request has been received, we look for your record.</p>':'handed_over_unconfirmed','<div class="g-recaptcha"></div>':'handed_over_challenge_after_click'}.items():
            with self.subTest(after),mock.patch.object(form_fill,'WAIT_MS',2000):
                s=Answering(self.url,after,extra=plain);heard,_=self.send(s);self.assertEqual(heard,['sending',outcome]);self.assertEqual(len(s.posts),1)
                self.assertIn('Sampletown',s.posts[0]);self.assertEqual(self.problem,'not called' if outcome.startswith('submitted') else form_fill.UNCLEAR)
    def test_answer_shown_without_leaving_the_page(self):
        script="<script>document.forms[1].onsubmit=e=>{e.preventDefault();e.target.outerHTML='<div>Your form has been submitted</div>'}</script>"
        heard,_=self.send(Site(self.url,extra='<button>Send</button>',after=script));self.assertEqual(heard,['sending','submitted'])
    def test_words_already_on_the_page_are_not_an_answer(self):
        script="<p>Your request was received</p><script>document.forms[1].onsubmit=e=>{e.preventDefault();e.target.remove()}</script>"
        with mock.patch.object(form_fill,'WAIT_MS',2000):heard,_=self.send(Site(self.url,extra='<button>Send</button>',after=script))
        self.assertEqual(heard,['sending','handed_over_unconfirmed'])
    def test_anything_else_to_answer_enters_nothing(self):
        seen=[]
        for extra in (EXTRA,'<div class="h-captcha"></div><button>Send</button>','<label><input type="checkbox" name="n"> News</label><button>Send</button>','<select name="t"><option>Delete</option></select><button>Send</button>',
                      '<label>Reason (required) <input name="r"></label><button>Send</button>','<button>Send</button><button>Other</button>','<input type="hidden" name="h"><label>Birth date * <input name="dob"></label><button>Send</button>'):
            with self.subTest(extra):
                watch="<script>document.addEventListener('input',()=>fetch('/typed'))</script>"
                s=Site(self.url,extra=extra,after=watch);heard,done=self.send(s);self.assertEqual((len(heard),done,s.sent),(1,[],[]));self.assertTrue(heard[0].startswith('handed_over'))
    def test_reviewed_answers_are_given_and_the_form_goes(self):
        tick=lambda n,t:f'<label><input type="checkbox" name="{n}" value="1"> {t}</label>'
        ok=tick('del','Delete  my information *')+tick('agent','I am an agent')+'<label>Country <select name="land"><option value="">Choose</option><option value="7">United States</option></select></label>'
        known={'delete my information':True,'i am an agent':False,'country':'United States'}
        with mock.patch.dict(form_fill.ANSWERS,{PID:known}):
            s=Answering(self.url,'Your request has been received.',extra=ok+'<button>Send</button>');self.assertEqual(self.send(s)[0],['sending','submitted'])
            self.assertIn('del=1',s.posts[0]);self.assertIn('land=7',s.posts[0]);self.assertNotIn('agent',s.posts[0])
            for extra in (ok+tick('cert','I certify this under penalty of perjury'),ok+'<label>14 + 3 = <input name="sum"></label>',
                          ok+'<label>Custom Captcha <input name="sum"></label>',ok+tick('two','Delete my information'),
                          ok.replace('I am an agent','I am not an agent'),ok.replace('United States','Canada')):
                with self.subTest(extra[-60:]):
                    s=Answering(self.url,'ok',extra=extra+'<button>Send</button>');self.assertEqual(self.send(s),(['handed_over_incomplete'],[]));self.assertEqual(s.posts,[])
    def test_an_invisible_human_check_stops_it_before_anything_is_entered(self):
        for check in ('<script src="https://www.google.com/recaptcha/api.js?render=fixture"></script>','<input type="hidden" name="_wpcf7_recaptcha_response">'):
            with self.subTest(check):
                s=Site(self.url,extra='<button>Send</button>'+check);self.assertEqual(self.send(s),(['handed_over_challenge'],[]));self.assertFalse([x for x in s.sent if x[0]=='POST'])
    def test_centurion_notices_when_the_site_accepts_what_the_owner_sent(self):
        for answer,want in {'Your request has been received.':True,'Something went wrong. Your request has been received.':False,'Hello':False}.items():
            with self.subTest(answer):
                heard=[];site=Answering(self.url,answer,extra='<button>Send</button>');pages=[];make=factory(site)
                real=form_fill.watcher
                def finish(problem,accepted):
                    heard.append(accepted());pages[0].click('text=Send');heard.append(any(accepted() for _ in range(4)))
                with mock.patch.object(form_fill,'watcher',lambda page,url,box:(pages.append(page),real(page,url,box))[1]):
                    form_fill.session(self.v,self.p,PID,VALUES,approved=True,finish=finish,playwright_factory=make)
                self.assertEqual(heard,[False,want])
    def test_an_unmarked_box_on_a_form_that_marks_nothing_stops_it(self):
        boxes={**BOXES,'first':'<label>First Name <input name="a"></label>','last':'<label for="l">Last Name</label><input id="l" name="b">'}
        s=Site(self.url,boxes,extra='<label>Reason <input name="r"></label><button>Send</button>');self.assertEqual(self.send(s),(['handed_over_incomplete'],[]))
    def test_optional_box_and_trap_do_not_stop_it(self):
        boxes={**BOXES,'email':'<input type="email" name="c" placeholder="Email Address" required>'}
        extra='<label>Middle name <input name="m"></label><div style="position:absolute;left:-9999px"><label>Website <input name="w"></label></div><button>Send</button>'
        s=Answering(self.url,'<p>Your request has been submitted</p>',boxes=boxes,extra=extra);self.assertEqual(self.send(s)[0],['sending','submitted'])
    def test_with_the_owner_there_a_form_that_asks_more_is_filled_and_handed_over(self):
        s=Site(self.url);heard,done=self.send(s,unattended=False);self.assertEqual(heard,['handed_over_incomplete']);self.assertEqual(done,sorted(VALUES));self.assertIsNone(self.problem);self.assertEqual(s.sent,[])
    def test_pause_and_approval(self):
        from privacy_guardian.controls import set_paused
        with self.assertRaises(ValueError):form_fill.session(self.v,self.p,PID,VALUES,finish=print)
        with self.assertRaises(ValueError):form_fill.session(self.v,self.p,'spokeo-optout',VALUES,approved=True,finish=print)
        set_paused(self.core.root,True,confirmed=True);s=Site(self.url)
        with self.assertRaises(Exception):self.go(s)
        self.assertEqual(self.problem,'not called')

if __name__=='__main__':unittest.main()
