"""Add a listing window and empty-state guidance. Fictional profile, no network."""
import gc
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from tkinter import ttk
from unittest import mock
from privacy_guardian import desktop
from privacy_guardian.batch_review import READY
from privacy_guardian.desktop import App
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.first_listing import HELD,count,find_broker,held_reason,new_alias,next_step,problem
from privacy_guardian.privacy_home import snapshot

PASS='synthetic-listing-passphrase'
PERSON={'legal_name':'Fictional Listing Person','emails':'listing@example.invalid','phones':'5555550100'}
TITLE='Add a listing — local only'

def walk(w):
    for c in w.winfo_children():
        yield c
        yield from walk(c)

class Rules(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.core=DesktopCore(Path(t.name)/'active');self.brokers=self.core.registry.list()

    def test_next_steps(self):
        self.assertEqual(next_step('nothing_planned')[2],'listing')
        self.assertEqual(next_step('external_actions_paused')[2],'planning')
        self.assertEqual(next_step('inspection_recovery')[2],'maintenance')
        self.assertEqual(next_step('ready'),('','',''))
        text=next_step('nothing_ready',[{'reason':'research_procedure'}]*2+[{'reason':'identity_or_listing_review'}])[0]
        self.assertIn('2 have no reviewed removal route yet',text);self.assertIn('1 need more matching details',text)
        self.assertFalse(set(READY)&set(HELD))

    def test_reason_is_empty_only_for_a_confirmed_match(self):
        from itertools import product
        from privacy_guardian.discovery import Listing,Match,match
        p={'authorization':'self','attributes':PERSON|{'addresses':'10 Example Street, Sampletown, PA 19000'}}
        choices=[(None,x,other) for x,other in ((PERSON['emails'],'other@example.invalid'),('(555) 555-0100','5555550199'),
                 ('10 Example Street, Sampletown, PA 19000','9 Other Road, Otherville, OH 43000'),('1970-01-01','1971-01-01'))]
        for combo in product(*choices):
            shown={'legal_name':PERSON['legal_name']}|{k:x for k,x in zip(('emails','phones','addresses','birth_date'),combo) if x}
            self.assertEqual(held_reason(p,shown)=='',match(p,Listing('x','y','https://x.invalid/a',shown))==Match.HIGH,shown)
        self.assertIn('differs from your profile',held_reason(p,{'phones':'5555550199'}))
        self.assertIn('no birth date',held_reason(p,{'birth_date':'1970-01-01'}))

    def test_only_related_unknown_names_can_become_aliases(self):
        p={'authorization':'self','attributes':dict(PERSON)}
        self.assertEqual(new_alias(p,' Fictional  Person '),'Fictional Person')
        for name in (PERSON['legal_name'].upper(),'Someone Else','F L','','Person 7','<b>Person</b>',None):self.assertIsNone(new_alias(p,name),name)
        p['attributes']['aliases']=['Alias '+c for c in 'abcdefg'];self.assertIsNone(new_alias(p,'Fictional Person'))

    def test_site_is_found_from_the_address(self):
        find=lambda url:find_broker(self.brokers,url)
        self.assertEqual(find('https://www.whitepages.com/name/fictional').domain,'whitepages.com')
        self.assertIsNone(find('https://whitepages.com.example.invalid/x'));self.assertIsNone(find('nonsense'));self.assertIsNone(find('https://[bad'))
        for url,word in (('whitepages.com/x','https://'),('https://unknown.example.invalid/x','Broker directory'),('https://[bad','complete'),
                         ('https://www.whitepages.com/','home page'),('https://www.whitepages.com/x?id=1','?')):
            self.assertIn(word,problem(url,find(url)),url)
        page='https://www.mylife.com/site/ob/init/ps-bgc.pubview'
        self.assertIsNone(problem(page+'?epid=FICTIONAL1',find(page)));self.assertIn('epid=',problem(page,find(page)))
        good='https://www.whitepages.com/name/fictional';self.assertIsNone(problem(good,find(good)))

    def test_home_suggests_first_listing_until_one_exists(self):
        self.assertEqual(count(self.core.root),0)
        v=self.core.initialize_vault(PASS);pid=v.put(PERSON,'self')
        self.core.exposure_ledger(v)
        self.assertEqual(snapshot(self.core,[],[])[-1],'listing')
        b=self.core.broker('intelius');self.core.add_listing(v,pid,b.id,'https://'+b.domain+'/fictional',PERSON,confirmed=True)
        self.assertEqual(count(self.core.root),1);self.assertEqual(snapshot(self.core,[],[])[-1],'profiles')

class Window(unittest.TestCase):
    def setUp(self):
        try:self.window=tk.Tk()
        except tk.TclError as e:raise unittest.SkipTest('No Tk display: '+str(e))
        self.addCleanup(gc.collect);self.addCleanup(self.window.destroy)
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.core=DesktopCore(Path(t.name)/'active');self.v=self.core.initialize_vault(PASS)
        self.app=App(self.window,self.core);self.info=[]
        for p in (mock.patch.object(desktop.messagebox,'showinfo',side_effect=lambda *a,**k:self.info.append(a[1])),
                  mock.patch.object(desktop.messagebox,'showerror',side_effect=AssertionError),
                  mock.patch.object(self.app,'open_desktop_vault',side_effect=lambda *a:self.v)):
            p.start();self.addCleanup(p.stop)

    def top(self,title):
        found=[w for w in self.window.winfo_children() if isinstance(w,tk.Toplevel) and w.title()==title]
        return found[0] if found else None
    def press(self,parent,label):
        b=[w for w in walk(parent) if isinstance(w,ttk.Button) and w.cget('text')==label];self.assertEqual(len(b),1,label);b[0].invoke()
    def fill(self,d,*values,attest=True):
        entries=[w for w in walk(d) if type(w) is ttk.Entry];self.assertEqual(len(entries),6)
        for e,value in zip(entries,values):e.delete(0,'end');e.insert(0,value)
        if attest:[w for w in walk(d) if isinstance(w,ttk.Checkbutton) and 'about me' in w.cget('text')][0].invoke()

    def test_no_profile_and_several_profiles_lead_home(self):
        self.app.navigate('planning');self.app.add_listing()
        self.assertIsNone(self.top(TITLE));self.assertEqual(self.app.active_page,'profiles');self.assertIn('Add your own profile',self.info[-1])
        self.v.put(PERSON,'self');self.v.put(PERSON,'self');self.app.add_listing()
        self.assertIsNone(self.top(TITLE));self.assertIn('Choose your own profile',self.info[-1])
        self.app.render_profiles(self.v);self.app.pt.selection_set(self.app.pt.get_children()[0]);self.app.add_listing()
        self.assertIsNotNone(self.top(TITLE))

    def test_empty_queue_leads_to_a_ready_listing(self):
        self.v.put(PERSON,'self')
        self.press(self.app.planning,'Refresh plan');self.assertIn('No listings are saved yet',self.app.plan_hint.get())
        self.press(self.app.planning,'Batch review queue')
        self.press(self.top('Batch review queue — local only'),'Add a listing')
        self.assertIsNone(self.top('Batch review queue — local only'))
        d=self.top(TITLE);url='https://www.intelius.com/fictional'
        self.fill(d,url,'Fictional Listing Person','listing@example.invalid','555-555-0100',attest=False);self.press(d,'Save listing')
        self.assertEqual(count(self.core.root),0)
        self.fill(d,url,'Someone Else');self.press(d,'Save listing')
        self.assertEqual(count(self.core.root),0);self.assertIsNotNone(self.top(TITLE))
        self.fill(d,url,'Fictional Listing Person',attest=False);self.press(d,'Save listing')
        self.assertIsNone(self.top(TITLE));self.assertEqual(self.app.active_page,'planning');self.assertIn('confirmed match',self.info[-1])
        self.assertEqual(self.core.removal_plan(self.v)[0]['recommended_action'],'review_official_form')
        self.assertIn('1 saved listing.',self.app.plan_hint.get())

    def test_name_only_is_saved_but_held_and_can_be_completed(self):
        self.v.put(PERSON,'self');url='https://www.intelius.com/fictional'
        self.app.add_listing();d=self.top(TITLE);self.fill(d,url,'Fictional Listing Person');self.press(d,'Save listing')
        self.assertIn('not yet a confirmed match',self.info[-1])
        self.assertEqual(self.core.removal_plan(self.v)[0]['recommended_action'],'identity_or_listing_review')
        self.app.add_listing();d=self.top(TITLE);self.fill(d,url,'Fictional Listing Person','listing@example.invalid','5555550100');self.press(d,'Save listing')
        self.assertEqual([r['recommended_action'] for r in self.core.removal_plan(self.v)],['review_official_form'])

    def test_paused_queue_points_to_plan_without_resuming(self):
        self.core.set_paused(True,confirmed=True);self.press(self.app.planning,'Batch review queue')
        self.press(self.top('Batch review queue — local only'),'Go to Removal plan')
        self.assertEqual(self.app.active_page,'planning');self.assertTrue(self.core.is_paused())

if __name__=='__main__':unittest.main()
