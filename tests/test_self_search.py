"""Search for me. Fictional people and fake provider answers only; no network."""
import gc
import json
import tempfile
import time
import tkinter as tk
import unittest
from datetime import datetime,timedelta,timezone
from pathlib import Path
from tkinter import ttk
from unittest import mock
from privacy_guardian import desktop,search_import,self_search
from privacy_guardian.desktop import App
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian import search_key
from privacy_guardian.search_api import MAX_MONTHLY,SearchBudget,SearchRefused
from privacy_guardian.self_search import judge,places,read,run,site_state,sites

PASS='synthetic-search-passphrase'
PERSON={'legal_name':'Fictional Q Searcher','emails':'search@example.invalid','phones':'5555550100',
        'addresses':'10 Example Street, Sampletown, PA 19000'}

def answer(*rows):
    return json.dumps({'web':{'results':[{'url':u,'title':t,'description':x} for u,t,x in rows]}}).encode()

class Base(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.core=DesktopCore(Path(t.name)/'active');self.v=self.core.initialize_vault(PASS)
        self.pid=self.v.put(PERSON,'self');self.now=datetime.now(timezone.utc)
    def clock(self):
        self.now+=timedelta(seconds=3);return self.now
    def go(self,transport,ids,**kw):
        out=[];args={'confirmed':True,'billing_confirmed':True,'clock':self.clock,'sleep':lambda s:None}|kw
        ended=run(self.core.root,self.v,self.core.registry,self.pid,'fake-key',ids,transport=transport,emit=out.append,**args)
        return ended,out

class Judging(Base):
    def test_ranking(self):
        p=self.v.get(self.pid)
        for text,expected in (('Fictional Q Searcher in Sampletown, PA','likely'),('Fictional Searcher, Sampletown Pennsylvania','likely'),
                              ('Searcher, Fictional - search@example.invalid','likely'),('Fictional R Searcher (555) 555-0100','likely'),
                              ('Fictional Searcher in Otherville, OH','possible'),('Fictional Searcher Sampletown, PA (555) 555-0199','possible'),
                              ('Fictional Searcher Sampletown, OH','possible'),('Someone Else, Sampletown, PA','possible'),('','possible')):
            self.assertEqual(judge(p,text,None)[0],expected,text)
        self.assertEqual(places(p),('Sampletown PA',))

    def test_only_this_sites_pages_are_kept(self):
        b=self.core.broker('whitepages');p=self.v.get(self.pid);name='Fictional Searcher'
        rows=read(p,b,[{'url':u,'title':name} for u in ('https://www.whitepages.com/name/x','https://www.whitepages.com/name/x','https://www.whitepages.com/',
            'http://www.whitepages.com/a','https://evil.invalid/a','https://whitepages.com.evil.invalid/a','https://u@whitepages.com/a','https://[bad','https://www.whitepages.com/find?n=1')]+['junk',{'url':7}])
        self.assertEqual([r['url'] for r in rows],['https://www.whitepages.com/name/x','https://www.whitepages.com/find?n=1'])
        self.assertEqual([r['save_url'] for r in rows],['https://www.whitepages.com/name/x',None])

    def test_site_list(self):
        rows=sites(self.core.registry);domains=[b.domain for b,_ in rows]
        self.assertEqual(len(domains),len(set(domains)));
        self.assertIn('whitepages.com',domains);self.assertNotIn('acxiom.com',domains)
        self.assertLess(domains.index('spokeo.com'),domains.index('zoominfo.com'))
        self.assertLess(domains.index('zoominfo.com'),domains.index('ohiocourtrecords.us'))
        mine=[b.domain for b,_ in sites(self.core.registry,states={'PA'})]
        self.assertIn('pennsylvaniacourtrecords.us',mine);self.assertNotIn('ohiocourtrecords.us',mine);self.assertIn('courtrecords.us',mine)
        self.assertLessEqual(len(mine),MAX_MONTHLY)
        for domain,state in (('njarrests.org','NJ'),('westvirginiacourtrecords.us','WV'),('virginiaarrests.org','VA'),('courtrecords.us',None),('uswarrants.org',None)):
            self.assertEqual(site_state(domain),state,domain)

class Running(Base):
    ids=['whitepages','spokeo','radaris','nuwber','mylife']
    def test_sorts_sites_and_sends_only_the_name(self):
        sent=[]
        def fake(payload,key):
            sent.append(payload['q'])
            if 'whitepages' in payload['q']:return answer(('https://www.whitepages.com/name/x','Fictional Searcher, Sampletown, PA','private preview'))
            if 'spokeo' in payload['q']:return answer(('https://www.spokeo.com/x','Fictional Searcher',''))
            if 'radaris' in payload['q']:raise ValueError('down')
            return answer()
        ended,out=self.go(fake,self.ids[:4])
        self.assertEqual((ended,[r['result'] for r in out]),('complete',['likely','possible','unchecked','none']))
        self.assertEqual(sent[0],'site:whitepages.com "Fictional Q Searcher"')
        self.assertFalse(any(x in str(sent) for x in ('example.invalid','5555550100','Sampletown','19000')))
        self.assertFalse((self.core.root/'exposures.vault').exists())
        for f in self.core.root.iterdir():
            if f.is_file():self.assertNotIn(b'private preview',f.read_bytes())
        self.assertEqual(SearchBudget(self.core.root).remaining(self.now),MAX_MONTHLY-5)  # the site without an answer was asked again without the middle name

    def test_place_is_sent_only_when_chosen_and_must_be_in_profile(self):
        sent=[]
        self.go(lambda p,k:sent.append(p['q']) or answer(),['spokeo'],place='Sampletown PA')
        self.assertEqual(sent,['site:spokeo.com "Fictional Q Searcher" Sampletown PA','site:spokeo.com "Fictional Searcher" Sampletown PA'])
        self.assertEqual(self.go(lambda p,k:self.fail(),['spokeo'],place='Otherville OH')[1][0]['result'],'unchecked')

    def test_consent_pause_and_unknown_sites(self):
        never=lambda p,k:self.fail()
        for kw in ({'confirmed':1},{'billing_confirmed':False}):
            with self.assertRaises(ValueError):self.go(never,['spokeo'],**kw)
        for ids in ([],['acxiom'],['spokeo','spokeo']):
            with self.assertRaises(ValueError):self.go(never,ids)
        self.core.set_paused(True,confirmed=True)
        with self.assertRaises(ValueError):self.go(never,['spokeo'])

    def test_stops_early_and_leaves_the_rest_unchecked(self):
        calls=[]
        def refused(p,k):calls.append(1);raise SearchRefused('no')
        def down(p,k):calls.append(1);raise ValueError('down')
        ended,out=self.go(refused,self.ids);self.assertEqual((ended,len(calls),len(out)),('refused',1,5))
        self.assertEqual({r['result'] for r in out},{'unchecked'})
        calls.clear();self.assertEqual((self.go(down,self.ids)[0],len(calls)),('unavailable',3))
        def pause(p,k):self.core.set_paused(True,confirmed=True);return answer()
        ended,out=self.go(pause,self.ids);self.assertEqual((ended,out[0]['result']),('changed','unchecked'))
        self.core.set_paused(False,confirmed=True)
        with mock.patch.object(SearchBudget,'remaining',side_effect=[1,0]):
            ended,out=self.go(lambda p,k:answer(),self.ids[:3])
        self.assertEqual((ended,[r['result'] for r in out]),('limit',['none','unchecked','unchecked']))

    def test_stop_just_before_a_search_sends_nothing(self):
        import threading
        stop=threading.Event();calls=[];out=[];real=SearchBudget.reserve
        def reserve(budget,now):
            used=real(budget,now);stop.set();return used
        with mock.patch.object(SearchBudget,'reserve',reserve):
            ended=self_search.run(self.core.root,self.v,self.core.registry,self.pid,'fake-key',self.ids[:1],confirmed=True,billing_confirmed=True,
                                  transport=lambda p,k:calls.append(1) or answer(),clock=lambda:self.now,sleep=lambda _:None,stop=stop,emit=out.append)
        self.assertEqual((ended,calls,[r['result'] for r in out]),('stopped',[],['unchecked']))

    def test_single_searches_keep_the_one_minute_gap(self):
        b=SearchBudget(self.core.root);b.reserve(self.now)
        with self.assertRaises(ValueError):b.reserve(self.now+timedelta(seconds=30))
        with self.assertRaises(ValueError):SearchBudget(self.core.root,0)

class Window(Base):
    def setUp(self):
        gc.collect()  # Free earlier tests' closed windows here, not on a search thread.
        try:self.window=tk.Tk()
        except tk.TclError as e:raise unittest.SkipTest('No Tk display: '+str(e))
        self.addCleanup(gc.collect);self.addCleanup(self.window.destroy)
        super().setUp();self.app=App(self.window,self.core);self.info=[]
        for p in (mock.patch.object(desktop.messagebox,'showinfo',side_effect=lambda *a,**k:self.info.append(a[1])),
                  mock.patch.object(desktop.messagebox,'showerror',side_effect=AssertionError),
                  mock.patch.object(self.app,'open_desktop_vault',side_effect=lambda *a:self.v),
                  mock.patch.object(self_search,'RUN_GAP',0),mock.patch('privacy_guardian.search_api.RUN_GAP',0)):
            p.start();self.addCleanup(p.stop)
    def walk(self,w):
        for c in w.winfo_children():
            yield c
            yield from self.walk(c)
    def top(self,title):
        return next((w for w in self.window.winfo_children() if isinstance(w,tk.Toplevel) and w.title()==title),None)
    def button(self,parent,label):
        return next(w for w in self.walk(parent) if isinstance(w,(ttk.Button,ttk.Checkbutton)) and label in w.cget('text'))
    def pump(self,until):
        # Wait in the real event loop, as the app does. Tk answers the search thread only there: outside it, every
        # leftover variable that Python frees on that thread holds the thread up for a second.
        end=time.time()+30;problem=[]
        def check():
            try:
                if until():return self.window.quit()
                self.assertLess(time.time(),end,'timed out')
            except BaseException as e:problem.append(e);return self.window.quit()
            self.window.after(10,check)
        if until():return
        self.window.after(0,check);self.window.mainloop()
        if problem:raise problem[0]

    def test_search_then_add_a_result(self):
        def fake(payload,key):
            self.assertEqual(key,'fake-key')
            return answer(('https://www.spokeo.com/fictional','Fictional Searcher, Sampletown, PA','')) if 'spokeo' in payload['q'] else answer()
        rows=[r for r in sites(self.core.registry) if r[0].id in ('spokeo','radaris')]
        with mock.patch.object(self_search,'sites',return_value=rows):
            self_search.dialog(self.app,transport=fake);d=self.top(self_search.TITLE);start=self.button(d,'Start search')
            self.assertFalse(start.winfo_ismapped());self.button(d,'Search by itself').invoke()
            tree=next(w for w in self.walk(d) if isinstance(w,ttk.Treeview));entry=next(w for w in self.walk(d) if type(w) is ttk.Entry)
            start.invoke();entry.insert(0,'fake-key');start.invoke()
            self.assertEqual({tree.item(x,'values')[1] for x in tree.get_children()},{'Not checked'})
            self.button(d,'Send my name').invoke();start.invoke()
            self.pump(lambda:tree.item(tree.get_children()[1],'values')[1]=='Nothing found' and str(start.cget('state'))=='normal')
        first=tree.get_children()[0];self.assertEqual(tree.item(first,'values')[1:3],('Likely you','Spokeo'))
        tree.selection_set(first);self.window.update()
        self.assertEqual(str(self.button(d,'Tick as mine').cget('state')),'normal')  # the preview shows the owner's name, as on a copied page
        self.button(d,'Add a listing').invoke()
        child=self.top('Add a listing — local only');entries=[w for w in self.walk(child) if type(w) is ttk.Entry]
        self.assertEqual(entries[0].get(),'https://www.spokeo.com/fictional')
        for e,k in zip(entries[1:4],('legal_name','emails','phones')):
            if not e.get():e.insert(0,PERSON[k])
        self.button(child,'Save listing').invoke();self.assertTrue(child.winfo_exists())  # still needs the owner's own look
        self.button(child,'about me').invoke();self.button(child,'Save listing').invoke();self.window.update()
        self.assertIn('Saved as a confirmed match',self.info[-1]);self.assertEqual(tree.item(first,'values')[1],'Already saved')

    def only(self,*ids):
        p=mock.patch.object(self_search,'sites',return_value=[r for r in sites(self.core.registry) if r[0].id in ids]);p.start();self.addCleanup(p.stop)
    def test_an_accepted_key_is_kept_and_then_one_click_searches(self):
        self.only('spokeo','radaris');used=[]
        def fake(payload,key):used.append((key,payload['q']));return answer()
        self_search.dialog(self.app,transport=fake);d=self.top(self_search.TITLE);every=self.button(d,'Search all sites')
        d.update();self.assertFalse(self.button(d,'Copy pages myself').winfo_ismapped())
        self.button(d,'Search by itself').invoke();next(w for w in self.walk(d) if type(w) is ttk.Entry).insert(0,'fake-key')
        self.button(d,'Send my name').invoke();self.button(d,'Start search').invoke();self.pump(lambda:str(every.cget('state'))=='normal' and len(used)==4)  # two sites, each with and without the middle name
        self.assertEqual(search_key.load(self.core.root,self.v),'fake-key');d.update();self.assertTrue(self.button(d,'Copy pages myself').winfo_ismapped());self.assertFalse(self.button(d,'Start search').winfo_ismapped())
        for f in self.core.root.iterdir():
            if f.is_file():self.assertNotIn(b'fake-key',f.read_bytes(),f.name)
        d.destroy();self_search.dialog(self.app,transport=fake);d=self.top(self_search.TITLE);every=self.button(d,'Search all sites')
        with mock.patch.object(self_search.messagebox,'askyesno',return_value=False) as ask:every.invoke()
        self.assertIn('$0',ask.call_args[0][1]);self.assertEqual(len(used),4)  # nothing is sent without a yes
        with mock.patch.object(self_search.messagebox,'askyesno',return_value=True),mock.patch('webbrowser.open',side_effect=AssertionError):
            every.invoke();self.pump(lambda:str(every.cget('state'))=='normal' and len(used)==8)
        self.assertEqual({k for k,_ in used},{'fake-key'})
        with mock.patch.object(self_search.messagebox,'askyesno',return_value=True):self.button(d,'Forget my key').invoke()
        self.assertIsNone(search_key.load(self.core.root,self.v));self.assertFalse((self.core.root/search_key.NAME).exists())
        d.update();self.assertTrue(self.button(d,'Start search').winfo_ismapped());self.assertFalse(self.button(d,'Copy pages myself').winfo_ismapped())
    def test_a_refused_or_unwanted_key_is_not_kept(self):
        self.only('spokeo')
        def refuse(p,k):raise SearchRefused('no')
        for transport,untick in ((refuse,False),(lambda p,k:answer(),True)):
            self_search.dialog(self.app,transport=transport);d=self.top(self_search.TITLE);every=self.button(d,'Search all sites');seen=[]
            self.button(d,'Search by itself').invoke();next(w for w in self.walk(d) if type(w) is ttk.Entry).insert(0,'fake-key');self.button(d,'Send my name').invoke()
            if untick:self.button(d,'Keep my key').invoke()
            self.button(d,'Start search').invoke();self.assertEqual(str(every.cget('state')),'disabled');self.pump(lambda:str(every.cget('state'))=='normal')
            self.assertFalse((self.core.root/search_key.NAME).exists());d.destroy()
    def test_saved_key_searches_nothing_when_paused_or_used_up(self):
        search_key.save(self.core.root,self.v,'fake-key',confirmed=True);self.only('spokeo')
        self_search.dialog(self.app,transport=lambda p,k:self.fail());d=self.top(self_search.TITLE);every=self.button(d,'Search all sites')
        with mock.patch.object(self_search.messagebox,'askyesno',side_effect=AssertionError):
            with mock.patch.object(SearchBudget,'remaining',return_value=0):every.invoke()
            self.core.set_paused(True,confirmed=True);every.invoke()
        self.assertEqual(str(every.cget('state')),'normal')
    def test_closing_the_window_stops_the_search(self):
        # The first search is held until the window is closed, so the count does not depend on how busy the PC is.
        import threading
        calls=[];closed=threading.Event();self.addCleanup(closed.set)
        def held(p,k):calls.append(1);closed.wait(30);return answer()
        self_search.dialog(self.app,transport=held);d=self.top(self_search.TITLE)
        next(w for w in self.walk(d) if type(w) is ttk.Entry).insert(0,'fake-key')
        self.button(d,'Send my name').invoke();self.button(d,'Start search').invoke()
        self.pump(lambda:calls);d.destroy();closed.set()
        self.pump(lambda:not any(t.daemon and t.name.endswith('(work)') for t in threading.enumerate()));self.assertEqual(len(calls),1)

    def test_paused_and_no_profile(self):
        self.core.set_paused(True,confirmed=True);self.app.search_for_me()
        d=self.top(self_search.TITLE)
        with mock.patch('webbrowser.open',side_effect=AssertionError):
            self.button(d,'Search whole web').invoke();self.button(d,'Start search').invoke()
        d.destroy();self.v.revoke(self.pid);self.app.search_for_me();self.assertIn('Search for me',self.info[-1])

    def test_open_file_tick_and_save_together(self):
        path=self.core.root.parent/'results.json'
        page=lambda site,**kw:{'url':f'https://www.{site}.com/fictional','result':'likely','title':'Fictional','name':PERSON['legal_name']}|kw
        path.write_text(json.dumps({'results':[page('spokeo',phone=PERSON['phones'],email=PERSON['emails']),page('whitepages',phone=PERSON['phones']),
            page('radaris',name='Someone Else'),page('nuwber',name=''),{'site':'mylife.com','result':'nothing found'},{'url':'https://unknown.example.invalid/x'}]}),encoding='utf-8')
        self.app.search_for_me();d=self.top(self_search.TITLE);tree=next(w for w in self.walk(d) if isinstance(w,ttk.Treeview))
        with mock.patch('tkinter.filedialog.askopenfilename',return_value=str(path)):self.button(d,'Open results file').invoke()
        pages={tree.item(x,'values')[2]:x for x in tree.get_children() if '/' in x};self.assertEqual(set(pages),{'Spokeo','Whitepages','Radaris','Nuwber'})
        mark=self.button(d,'Tick as mine');save=self.button(d,'Save ticked')
        self.assertEqual(self.core.exposure_ledger(self.v).list(self.v),[])
        for name in ('Spokeo','Whitepages','Radaris','Nuwber'):
            tree.selection_set(pages[name]);self.window.update();mark.invoke()
        self.assertEqual(save.cget('text'),'Save ticked (3)')
        with mock.patch.object(self_search.messagebox,'askyesno',return_value=False):save.invoke()
        self.assertEqual(self.core.exposure_ledger(self.v).list(self.v),[])
        with mock.patch.object(self_search.messagebox,'askyesno',return_value=True) as ask:save.invoke()
        self.assertIn('you looked at each one',ask.call_args[0][1])
        self.assertEqual(sorted(r['confidence'] for r in self.core.exposure_ledger(self.v).list(self.v)),['high_confidence','manual_review'])
        self.assertEqual(tree.item(pages['Spokeo'],'values')[1],'Already saved')

    def open_results(self,*rows):
        path=self.core.root.parent/'results.json';path.write_text(json.dumps(list(rows)),encoding='utf-8')
        self.app.search_for_me();d=self.top(self_search.TITLE);tree=next(w for w in self.walk(d) if isinstance(w,ttk.Treeview))
        with mock.patch('tkinter.filedialog.askopenfilename',return_value=str(path)):self.button(d,'Open results file').invoke()
        return d,tree

    def test_name_not_in_profile_is_offered_as_an_alias_and_still_held(self):
        url='https://www.mylife.com/site/ob/init/ps-bgc.pubview?epid=abc123'
        d,tree=self.open_results({'url':url,'result':'likely','name':'Fictional Searcher'});row='mylife/0'
        def save():
            tree.selection_set(row);self.window.update();self.button(d,'Tick as mine').invoke();self.button(d,'Save ticked').invoke();self.window.update()
        with mock.patch.object(self_search.messagebox,'askyesno',side_effect=[True,False]) as ask:save()
        self.assertIn('Fictional Searcher',ask.call_args[0][1])
        self.assertEqual(self.core.exposure_ledger(self.v).list(self.v),[]);self.assertNotIn('aliases',self.v.get(self.pid)['attributes'])
        self.button(d,'Untick').invoke()
        with mock.patch.object(self_search.messagebox,'askyesno',return_value=True):save()
        self.assertEqual(self.v.get(self.pid)['attributes']['aliases'],['Fictional Searcher'])
        self.assertEqual([r['confidence'] for r in self.core.exposure_ledger(self.v).list(self.v)],['manual_review'])
        self.assertEqual(tree.item(row,'values')[1],'Saved, held')
        shown=' '.join(str(self.window.globalgetvar(str(w.cget('textvariable')))) for w in self.walk(d) if isinstance(w,ttk.Label) and str(w.cget('textvariable')))
        self.assertIn('a matching phone or email and one more matching detail',shown)
        # Finish it from here: the name is already filled in.
        self.button(d,'Add details').invoke();child=self.top('Add a listing — local only');entries=[w for w in self.walk(child) if type(w) is ttk.Entry]
        self.assertEqual([e.get() for e in entries[:2]],[url,'Fictional Searcher'])
        entries[2].insert(0,PERSON['emails']);entries[3].insert(0,'555-555-0100; ');self.button(child,'about me').invoke();self.button(child,'Save listing').invoke();self.window.update()
        self.assertEqual(tree.item(row,'values')[1],'Already saved')

    def test_opt_out_form_button_only_selects_the_reviewed_form(self):
        d,tree=self.open_results({'url':'https://www.idcrawl.com/fictional-searcher','result':'likely','name':PERSON['legal_name']})
        tree.selection_set(next(x for x in tree.get_children() if '/' in x));self.window.update()
        with mock.patch('webbrowser.open',side_effect=AssertionError):self.button(d,'Opt-out form').invoke()
        self.assertIsNone(self.top(self_search.TITLE));self.assertEqual((self.app.active_page,self.app.rt.selection()),('requests',('idcrawl-assisted',)))

    def test_ready_made_link_asks_once_per_search(self):
        self.app.search_for_me();d=self.top(self_search.TITLE);tree=next(w for w in self.walk(d) if isinstance(w,ttk.Treeview))
        with mock.patch('webbrowser.open') as web,mock.patch.object(self_search.messagebox,'askyesno',return_value=True) as ask:
            self.button(d,'Search selected site').invoke();web.assert_not_called()
            tree.selection_set('spokeo');self.button(d,'Search selected site').invoke();tree.selection_set('radaris');self.button(d,'Search selected site').invoke()
        self.assertEqual((web.call_count,ask.call_count),(2,1));self.assertIn('site%3Aradaris.com',web.call_args[0][0])

class SavedKey(Base):
    def test_only_this_vault_opens_it(self):
        from privacy_guardian.vault import generate_key
        root=self.core.root;self.assertIsNone(search_key.load(root,self.v))
        with self.assertRaises(ValueError):search_key.save(root,self.v,'fake-key')
        for bad in ('','two words','é','x'*513,None):
            with self.assertRaises(ValueError):search_key.save(root,self.v,bad,confirmed=True)
        search_key.save(root,self.v,'fake-key',confirmed=True);search_key.save(root,self.v,'newer-key',confirmed=True);self.assertEqual(search_key.load(root,self.v),'newer-key')
        class Other:key=generate_key()
        self.assertIsNone(search_key.load(root,Other))
        path=root/search_key.NAME;raw=path.read_bytes();path.write_bytes(raw[:-1]+bytes([raw[-1]^1]));self.assertIsNone(search_key.load(root,self.v))
        path.write_bytes(b'x'*5000);self.assertIsNone(search_key.load(root,self.v));search_key.forget(root);search_key.forget(root)

class Files(Base):
    def load(self,name,text):
        path=self.core.root.parent/name;path.write_text(text,encoding='utf-8')
        return search_import.load(path,self.core.registry.list())
    def test_formats(self):
        r=self.load('a.csv','URL,Result,Name,Phone\nhttps://www.spokeo.com/x,likely you,Fictional Searcher,555-555-0100;555-555-0101\n,none,,\n')
        lead=r['sites']['spokeo']['leads'][0]
        self.assertEqual((lead['result'],lead['shown'],r['skipped']),('likely',{'legal_name':'Fictional Searcher','phones':['555-555-0100','555-555-0101']},1))
        r=self.load('a.txt','https://www.spokeo.com/x\nhttps://www.spokeo.com/x\n\nnonsense\n')
        self.assertEqual((r['sites']['spokeo']['result'],len(r['sites']['spokeo']['leads']),r['skipped']),('possible',1,1))
        r=self.load('a.json',json.dumps([{'site':'spokeo.com','result':'blocked'},{'site':'www.radaris.com','result':'nothing found'}]))
        self.assertEqual({k:v['result'] for k,v in r['sites'].items()},{'spokeo':'unchecked','radaris':'none'})

    def test_untrusted_rows_and_files(self):
        bad=[{'url':u} for u in ('http://www.spokeo.com/x','https://www.spokeo.com/','https://spokeo.com.evil.invalid/x','https://a@www.spokeo.com/x','https://www.spokeo.com:444/x','javascript:alert(1)','file:///c:/x','https://[bad')]
        bad+=['text',7,None,{},{'site':'spokeo.com','result':'likely'},{'url':'https://www.spokeo.com/x','name':'a\x00b'},{'url':'https://www.spokeo.com/x','name':'n'*301}]
        r=self.load('a.json',json.dumps(bad));self.assertEqual((r['sites'],r['skipped']),({},len(bad)))
        r=self.load('a.json',json.dumps([{'url':'https://www.spokeo.com/x?id=1'}]));self.assertIsNone(r['sites']['spokeo']['leads'][0]['save_url'])
        for name,text in (('a.exe','x'),('a.json','{}'),('a.json','nope'),('a.txt','x\n'*1001),('a.txt','x'*(1024*1024+1))):
            with self.assertRaises(ValueError):self.load(name,text)

    def test_links_use_only_profile_details(self):
        p=self.v.get(self.pid);terms=search_import.terms(p)
        self.assertEqual(terms['Name and city: Fictional Q Searcher, Sampletown PA'],'"Fictional Q Searcher" "Sampletown" PA')
        self.assertIn('Phone: (555) 555-0100',terms);self.assertIn('Address: 10 Example Street, Sampletown, PA 19000',terms)
        self.assertEqual(search_import.link(p,'Phone: (555) 555-0100','DuckDuckGo','spokeo.com'),
            'https://duckduckgo.com/?q=site%3Aspokeo.com+%28%22555-555-0100%22+OR+%22%28555%29+555-0100%22%29')
        with self.assertRaises(KeyError):search_import.link(p,'Name: Someone Else','Google')

if __name__=='__main__':unittest.main()
