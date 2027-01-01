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

class FormFillTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        core=DesktopCore(Path(t.name).resolve());self.core=core;self.v=core.initialize_vault('synthetic-form-fill-passphrase')
        self.p=self.v.put({'legal_name':'Fictional Person','emails':'form@example.invalid'},'self');self.url=reviewed_url(PID)
        patch=mock.patch.dict(form_fill.READY,{PID:CODES});patch.start();self.addCleanup(patch.stop)
        self.problem='not called';self.seen=None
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
        def finish(problem):test.problem=problem;test.seen=pages[0].evaluate(READ)
        return form_fill.session(self.v,self.p,PID,values,approved=True,finish=finish,choose=choose and (lambda what:choose(pages[0],what)),playwright_factory=Watching)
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
            self.assertEqual(self.go(hidden,choose=pick),sorted(VALUES));self.assertEqual(asked,['pick Remove']);self.assertEqual(hidden.sent,[])
            self.assertEqual(self.go(hidden,choose=lambda *a:None),[]);self.assertTrue(self.problem)
            with self.assertRaises(ValueError):self.go(hidden)
    def test_pausing_during_the_choice_enters_nothing(self):
        from privacy_guardian.controls import set_paused
        self.problem='not called';site=Site(self.url)
        with mock.patch.dict(form_fill.CHOICE,{PID:'pick Remove'}):
            with self.assertRaises(Exception):self.go(site,choose=lambda *a:set_paused(self.core.root,True,confirmed=True))
        self.assertEqual(self.problem,'not called');self.assertEqual(site.sent,[])
    def test_pause_and_approval(self):
        from privacy_guardian.controls import set_paused
        with self.assertRaises(ValueError):form_fill.session(self.v,self.p,PID,VALUES,finish=print)
        with self.assertRaises(ValueError):form_fill.session(self.v,self.p,'spokeo-optout',VALUES,approved=True,finish=print)
        set_paused(self.core.root,True,confirmed=True);s=Site(self.url)
        with self.assertRaises(Exception):self.go(s)
        self.assertEqual(self.problem,'not called')

if __name__=='__main__':unittest.main()
