"""One search, then next steps. Fictional people, made-up pages, no browser, network, clipboard or mailbox."""
import base64
import sys
import unittest
from datetime import date,timedelta
from unittest import mock
from tkinter import ttk
from privacy_guardian import auto_send,search_browser as browser,search_flow,self_search
from privacy_guardian.oauth_store import OAuthStore
from tests import test_self_search as base

NAME=base.PERSON['legal_name']

def copied(url,*links,text=''):
    body=''.join(f'<a href="{u}"><h3>{t}</h3></a><div>{x}</div>' for u,t,x in links)
    return (f'Version:0.9\r\nStartHTML:0000000100\r\nSourceURL:{url}\r\n<html><body><!--StartFragment-->{body}{text}<!--EndFragment--></body></html>').encode()

def duck(query,*results,none=False):
    """The layout DuckDuckGo showed on December 22, 2026, with made-up results: (address, site name, title, preview)."""
    rows=''.join(f'<li><article><div>{site}<a href="{u}"><div>{u} › x</div></a></div><h2><a href="{u}">{t}</a></h2><div>{x}</div></article></li>' for u,site,t,x in results)
    related=f'<li><div><h2>Related Searches</h2><li><a href="https://duckduckgo.com/?q=r&amp;origin=related"><div>{NAME} (555) 555-0100</div></a></li></div></li><button>More Results</button>'
    foot='<li>Downloads</li><li><a href="https://apps.apple.com/app/x/id1?mt=8">iOS Browser</a></li><li><a href="https://www.reddit.com/r/duckduckgo/">Community</a></li><h3>Introducing something</h3>'
    body=f'<button>More</button><h2>No results found for {query}</h2>' if none else rows+related
    return copied(browser.link(query,'DuckDuckGo')+'&ia=web',text=body+foot)

class Pages(base.Base):
    def brokers(self,*ids):return [self.core.broker(i) for i in ids]
    def test_groups_cover_every_site_once(self):
        rows=[b for b,_ in self_search.sites(self.core.registry)];p=self.v.get(self.pid)
        for term in ('Name: '+NAME,'Phone: (555) 555-0100'):
            parts=browser.groups(p,term,rows);self.assertEqual([b for g in parts for b in g],rows);self.assertLessEqual(max(map(len,parts)),browser.GROUP)
            self.assertLessEqual(max(len(browser.query(p,term,g)) for g in parts),browser.MAX_QUERY);self.assertGreater(len(parts[0]),8)
        with mock.patch.object(browser,'MAX_QUERY',10):self.assertEqual(browser.groups(p,'Name: '+NAME,rows[:3]),[[b] for b in rows[:3]])
    def test_query_and_link(self):
        p=self.v.get(self.pid);q=browser.query(p,'Name: '+NAME,self.brokers('spokeo','radaris'))
        self.assertEqual(q,f'"{NAME}" (site:spokeo.com OR site:radaris.com)')
        for engine in browser.ENGINES:self.assertEqual(browser.page(copied(browser.link(q,engine),text='x'))['query'],q)
        self.assertTrue(browser.query(p,'Phone: (555) 555-0100',self.brokers('spokeo')).startswith('("555-555-0100" OR '))
    def test_reads_links_and_takes_off_redirects(self):
        real='https://www.spokeo.com/fictional';bing=base64.urlsafe_b64encode(real.encode()).decode().rstrip('=')
        for href in (real,'https://www.google.com/url?q='+real,'https://duckduckgo.com/l/?uddg='+real,'https://www.bing.com/ck/a?u=a1'+bing):
            self.assertEqual(browser.page(copied('https://www.google.com/search?q=x',(href,NAME,'Preview')))['items'],[{'url':real,'title':NAME,'description':'Preview'}],href)
        for href in ('https://www.google.com/preferences','https://maps.google.com/x','javascript:alert(1)','http://www.spokeo.com/x','https://[bad','https://www.google.com/url?q=https://localhost/x','https://www.bing.com/ck/a?u=a1%%%'):
            self.assertEqual(browser.page(copied('https://www.google.com/search?q=x',(href,'T','')))['items'],[],href)
    def test_other_copied_things_are_ignored(self):
        for raw in (None,b'',b'plain',copied('https://mail.example.invalid/?q=x'),copied('http://www.google.com/search?q=x'),copied('https://www.google.com/sorry/index?q=x'),copied('https://google.com.example.invalid/search?q=x'),b'x'*(browser.MAX_HTML+1)):
            self.assertIsNone(browser.page(raw))
    def test_collect_never_calls_a_crowded_page_an_answer(self):
        p=self.v.get(self.pid);two=self.brokers('spokeo','radaris')
        page=lambda *l,text='':browser.page(copied('https://www.google.com/search?q=x',*l,text=text))
        hit=('https://www.spokeo.com/fictional',NAME+', Sampletown, PA','(555) 555-0100')
        rows=browser.collect(p,two,page(hit));self.assertEqual({k:r['result'] for k,r in rows.items()},{'spokeo':'likely'})
        self.assertEqual(rows['spokeo']['leads'][0]['shown'],{'legal_name':NAME,'phones':['5555550100']})
        rows=browser.collect(p,two,page(('https://www.spokeo.com/fictional','Someone Else','')));self.assertEqual(set(rows),{'spokeo'});self.assertEqual(rows['spokeo']['leads'][0]['shown'],{})
        self.assertEqual(browser.collect(p,two,page(text='Unusual traffic. Are you a robot?')),{})
        self.assertEqual({r['result'] for r in browser.collect(p,two,page(text='Your search did not match any documents')).values()},{'none'})
    def test_duckduckgo_layout(self):
        p=self.v.get(self.pid);two=self.brokers('spokeo','radaris');q=browser.query(p,'Name: '+NAME,two)
        found=browser.page(duck(q,('https://www.spokeo.com/fictional','Spokeo',NAME+', Sampletown, PA','See age. '),('https://www.spokeo.com/other','Spokeo','Someone Else','Other preview')))
        self.assertEqual(found['query'],q)
        # Footer links are not results, and no preview picks up the next site name or the related searches.
        self.assertEqual(found['items'],[{'url':'https://www.spokeo.com/fictional','title':NAME+', Sampletown, PA','description':'See age.'},{'url':'https://www.spokeo.com/other','title':'Someone Else','description':'Other preview'}])
        rows=browser.collect(p,two,found);self.assertEqual(set(rows),{'spokeo'});self.assertEqual([x['result'] for x in rows['spokeo']['leads']],['likely','possible'])
        none=browser.page(duck(q,none=True));self.assertEqual({k:r['result'] for k,r in browser.collect(p,two,none).items()},{'spokeo':'none','radaris':'none'})
        blocked=browser.page(duck(q));self.assertEqual((blocked['items'],browser.collect(p,two,blocked)),([],{}))
    def test_copies_without_the_full_address(self):
        # Firefox writes only the site, or about:internet in a private window. Without this every copy was ignored.
        p=self.v.get(self.pid);two=self.brokers('spokeo','radaris');q=browser.query(p,'Name: '+NAME,two);address=(browser.link(q,'DuckDuckGo')+'&ia=web').encode()
        hit=duck(q,('https://www.spokeo.com/fictional','Spokeo',NAME,'Preview'));none=duck(q,none=True).replace(b'<h3>Introducing',b'<a href="https://duckduckgo.com/about">About</a><h3>Introducing')
        for source in (b'SourceURL:https://duckduckgo.com',b'SourceURL:https://duckduckgo.com/',b'SourceURL:about:internet',b'SourceURL:about:blank',b''):
            cut=lambda raw:raw.replace(b'SourceURL:'+address,source)
            found=browser.page(cut(hit),q,two);self.assertEqual((found['engine'],found['query'],len(found['items'])),('DuckDuckGo',q,1),source)
            self.assertEqual({r['result'] for r in browser.collect(p,two,browser.page(cut(none),q,two)).values()},{'none'})
            self.assertIsNone(browser.page(cut(hit)))                                   # no search open
            self.assertIsNone(browser.page(cut(hit),q,self.brokers('nuwber')))          # results of another search
            self.assertIsNone(browser.page(cut(none),q,self.brokers('nuwber')))
            self.assertIsNone(browser.page(cut(hit).replace(b'duckduckgo.com/?',b'example.invalid/?'),q,two))  # not a results page
        self.assertIsNone(browser.page(hit.replace(address,b'https://mail.example.invalid/'),q,two))
        self.assertEqual(browser.page(copied('https://duckduckgo.com/?q=other'),q,two)['query'],'other')
    def test_pages_from_other_sites_settle_nothing(self):
        p=self.v.get(self.pid);two=self.brokers('spokeo','radaris');bing=lambda u:'https://www.bing.com/ck/a?u=a1'+base64.urlsafe_b64encode(u.encode()).decode().rstrip('=')
        found=browser.page(copied('https://www.bing.com/search?q=x',*((bing(f'https://encyclopedia.example/{n}'),NAME,'Preview') for n in range(3))))
        self.assertEqual(len(found['items']),3);self.assertTrue(browser.elsewhere(two,found));self.assertEqual(browser.collect(p,two,found),{})
        hidden=browser.page(copied('https://www.google.com/search?q=x',('/goto?url=CAESawHEfictional',NAME,'Preview')));self.assertEqual(hidden['items'],[])
        self.assertFalse(browser.elsewhere(two,hidden))
    def test_a_list_of_many_people_is_not_likely_you(self):
        p=self.v.get(self.pid);name='Fictional Searcher in Sampletown, PA'
        for text in ('495 people found','Public Records for Fictional Searcher (26201 Found)','(70,572 matches)','70,572 records for Fictional Searcher',"We found 80,365 Fictional Searcher's profiles"):
            result,why=self_search.judge(p,name,text);self.assertEqual(result,'possible',text);self.assertIn('list of people',why)
        for text in ('Age 69. 10 Example Street public records','1 people found','Fictional Searcher (1 Found)','495 people found (555) 555-0100'):self.assertEqual(self_search.judge(p,name,text)[0],'likely',text)
    @unittest.skipIf(sys.platform=='win32','Reads the real clipboard counter on Windows')
    def test_no_clipboard_elsewhere(self):self.assertIsNone(browser.clipboard_number());self.assertIsNone(browser.clipboard_html())

class Flow(base.Window):
    def save(self,site,url,**shown):
        broker=next(b.id for b in self.core.registry.list() if b.domain==site+'.com')
        self.core.add_listing(self.v,self.pid,broker,url,{'legal_name':NAME,**shown},confirmed=True)
    def gmail(self):
        saved=('fake',{'mailbox':'sender@example.invalid'})
        p=mock.patch.object(OAuthStore,'read',lambda s,provider:saved);p.start();self.addCleanup(p.stop)
    def tree(self,d,n):return [w for w in self.walk(d) if isinstance(w,ttk.Treeview)][n]

    def test_copied_pages_move_the_search_on(self):
        rows=[r for r in self_search.sites(self.core.registry) if r[0].id in ('spokeo','radaris','mylife')];clip={'n':1,'raw':b''};opened=[]
        with mock.patch.object(self_search,'sites',return_value=rows),mock.patch.object(browser,'GROUP',2),\
             mock.patch.object(browser,'clipboard_number',side_effect=lambda:clip['n']),mock.patch.object(browser,'clipboard_html',side_effect=lambda:clip['raw']) as reads,\
             mock.patch('webbrowser.open',side_effect=opened.append),mock.patch.object(self_search.messagebox,'askyesno',return_value=True) as ask:
            self_search.dialog(self.app);d=self.top(self_search.TITLE);tree=self.tree(d,0);start=self.button(d,'Search all sites');start.invoke()
            self.assertEqual(len(opened),1);self.assertIn('only after you copy it',ask.call_args[0][1]);reads.assert_not_called()
            def copy(raw):
                clip.update(n=clip['n']+1,raw=raw);count=reads.call_count
                self.pump(lambda:reads.call_count>count);self.window.update()
            self.assertTrue(opened[0].startswith('https://duckduckgo.com/?'));copy(copied('https://duckduckgo.com/?q=something+else'));self.assertEqual(len(opened),1)
            copy(copied(opened[0],text='Are you a robot?'));self.assertEqual(len(opened),1)
            first=[b.id for b,_ in rows][:2];home=next(b for b,_ in rows if b.id==first[0]).domain
            copy(copied(opened[0],(f'https://www.{home}/fictional',NAME,'(555) 555-0100 search@example.invalid')))
            self.assertEqual(len(opened),2);self.button(d,'Skip this page').invoke()
            # The site the first page left out is asked for again by itself. The skipped one is not.
            self.assertEqual(len(opened),3);missing=next(b for b,_ in rows if b.id==first[1]).domain;skipped=rows[2][0].domain
            self.assertIn(missing,opened[2]);self.assertNotIn(home,opened[2]);self.assertNotIn(skipped,opened[2])
            copy(copied(opened[2],text='No results found for this'));self.assertEqual(len(opened),3)
            self.assertEqual(start.cget('text'),'Search 1 more sites');after=reads.call_count;clip['n']+=1
            for _ in range(60):self.window.update();base.time.sleep(.01)
            self.assertEqual(reads.call_count,after)  # the clipboard is left alone once the search ends
            row=next(x for x in tree.get_children() if '/' in x);tree.selection_set(row);self.window.update()
            self.button(d,'Tick as mine').invoke();self.button(d,'Save ticked').invoke()
            self.assertEqual([r['confidence'] for r in self.core.exposure_ledger(self.v).list(self.v)],['high_confidence'])
            self.button(d,'Next steps').invoke()
        self.assertIsNone(self.top(self_search.TITLE));self.assertIsNotNone(self.top(search_flow.TITLE))
    def test_every_copy_is_answered_above_the_browser(self):
        clip={'n':1,'raw':b''};opened=[]
        with mock.patch.object(browser,'clipboard_number',side_effect=lambda:clip['n']),mock.patch.object(browser,'clipboard_html',side_effect=lambda:clip['raw']) as reads,\
             mock.patch('webbrowser.open',side_effect=opened.append),mock.patch.object(self_search.messagebox,'askyesno',return_value=True):
            self_search.dialog(self.app);d=self.top(self_search.TITLE);start=self.button(d,'Search all sites')
            helper=next(w for w in d.winfo_children() if w.winfo_class()=='Toplevel');self.assertEqual(helper.state(),'withdrawn')
            start.invoke();self.window.update();self.assertEqual(helper.state(),'normal');self.assertTrue(helper.attributes('-topmost'))
            self.assertGreater(helper.winfo_rootx()+helper.winfo_width(),helper.winfo_screenwidth()*.9);self.assertLess(helper.winfo_rooty()+helper.winfo_height(),helper.winfo_screenheight())
            def says(text):return any(text in str(w.cget('text')) for w in self.walk(helper) if isinstance(w,ttk.Label))
            def copy(raw,text):
                clip.update(n=clip['n']+1,raw=raw);self.pump(lambda:says(text));self.assertTrue(says(text))
            copy(None,'Only plain text');copy(copied('https://duckduckgo.com/?q=else'),'not the search page');copy(copied(opened[0],text='Are you a robot?'),'no results Centurion can read')
            with mock.patch.object(browser,'collect',side_effect=KeyError):copy(copied(opened[0],text='x'),'KeyError')
            clip['raw']=None;reads.side_effect=OSError;clip['n']+=1;self.pump(lambda:says('Another program'));reads.side_effect=lambda:clip['raw']
            self.pump(lambda:says('Only plain text'));self.assertEqual(len(opened),1)
            copy(copied(opened[0],text='No results found for this'),'Got it');self.assertEqual(len(opened),2)
            self.button(helper,'Open it again').invoke();self.assertEqual(opened[1],opened[2])
            self.button(helper,'End search').invoke();self.window.update();self.assertEqual(helper.state(),'withdrawn');self.assertEqual(str(start.cget('state')),'normal')
    def test_pausing_ends_the_search_before_another_copy_is_read(self):
        clip={'n':1};opened=[]
        with mock.patch.object(browser,'clipboard_number',side_effect=lambda:clip['n']),mock.patch.object(browser,'clipboard_html',side_effect=AssertionError) as reads,\
             mock.patch('webbrowser.open',side_effect=opened.append),mock.patch.object(self_search.messagebox,'askyesno',return_value=True):
            self_search.dialog(self.app);d=self.top(self_search.TITLE);start=self.button(d,'Search all sites');start.invoke();self.assertEqual(len(opened),1)
            self.core.set_paused(True,confirmed=True);clip['n']+=1
            self.pump(lambda:str(start.cget('state'))=='normal');reads.assert_not_called();self.assertEqual(len(opened),1)
    def test_a_round_that_settles_nothing_is_not_repeated(self):
        opened=[]
        with mock.patch.object(browser,'clipboard_number',return_value=1),mock.patch('webbrowser.open',side_effect=opened.append),mock.patch.object(self_search.messagebox,'askyesno',return_value=True):
            self_search.dialog(self.app);d=self.top(self_search.TITLE);start=self.button(d,'Search all sites');start.invoke()
            for _ in range(40):
                if str(start.cget('state'))=='normal':break
                self.button(d,'Skip this page').invoke()
            self.assertEqual(str(start.cget('state')),'normal');self.assertEqual(len(opened),len(set(opened)))
    def test_search_stops_when_the_engine_ignores_the_sites(self):
        clip={'n':1,'raw':b''};opened=[]
        with mock.patch.object(browser,'clipboard_number',side_effect=lambda:clip['n']),mock.patch.object(browser,'clipboard_html',side_effect=lambda:clip['raw']) as reads,\
             mock.patch('webbrowser.open',side_effect=opened.append),mock.patch.object(self_search.messagebox,'askyesno',return_value=True):
            self_search.dialog(self.app);d=self.top(self_search.TITLE);start=self.button(d,'Search all sites');start.invoke()
            clip.update(n=2,raw=copied(opened[0],('https://encyclopedia.example/x',NAME,'Preview')))
            self.pump(lambda:reads.call_count>0);self.window.update()
            self.assertEqual(len(opened),1);self.assertEqual(str(start.cget('state')),'normal')
            self.assertFalse([i for i in self.tree(d,0).get_children() if '/' in i])
    def test_paused_search_opens_nothing(self):
        self.core.set_paused(True,confirmed=True);self_search.dialog(self.app);d=self.top(self_search.TITLE)
        with mock.patch('webbrowser.open',side_effect=AssertionError),mock.patch.object(browser,'clipboard_number',return_value=1):self.button(d,'Search all sites').invoke()

    def test_requests_are_split_and_grouped(self):
        self.save('infotracer','https://infotracer.com/fictional');self.save('nuwber','https://nuwber.com/fictional')
        self.save('intelius','https://www.intelius.com/fictional');self.save('truthfinder','https://www.truthfinder.com/fictional')
        emails,manual=search_flow.steps(self.app,self.v,self.pid)
        self.assertEqual(list(emails),['privacy-infotracer-com']);self.assertEqual(sorted(manual['peopleconnect-suppression']['sites']),['Intelius','TruthFinder'])
        self.assertEqual(len(manual),2);self.assertIn('not confirmed',manual['https://nuwber.com/fictional']['what'])
        with mock.patch.dict(auto_send.DESTINATIONS):
            del auto_send.DESTINATIONS['privacy-infotracer-com']
            emails,manual=search_flow.steps(self.app,self.v,self.pid)
            self.assertEqual(emails,{});self.assertIn('privacy@infotracer.com yourself',manual['https://infotracer.com/fictional']['what'])
        late=search_flow.steps(self.app,self.v,self.pid,today=date.today()+timedelta(days=200))
        self.assertEqual(late[0],{});self.assertFalse(late[1]['peopleconnect-suppression']['ready'])
    def test_marking_as_sent_is_recorded_once(self):
        self.save('spokeo','https://www.spokeo.com/fictional');self.save('intelius','https://www.intelius.com/fictional')
        rows=search_flow.steps(self.app,self.v,self.pid)[1];self.assertIn('0 of 2',search_flow.progress({},rows))
        for key,row in rows.items():search_flow.mark_sent(self.app,self.v,self.pid,key,row)
        rows=search_flow.steps(self.app,self.v,self.pid)[1];self.assertEqual({r['status'] for r in rows.values()},{search_flow.SENT});self.assertTrue(all(r['due'] for r in rows.values()))
        with self.assertRaises(ValueError):search_flow.mark_sent(self.app,self.v,self.pid,*next(iter(rows.items())))
    def test_only_read_and_included_emails_are_approved(self):
        self.gmail();self.save('infotracer','https://infotracer.com/fictional');self.save('beenverified','https://www.beenverified.com/fictional')
        d=search_flow.dialog(self.app,self.v,self.pid);mails=self.tree(d,0);approve=self.button(d,'Approve included')
        self.assertEqual(str(approve.cget('state')),'disabled');mails.selection_set('privacy-infotracer-com');self.window.update()
        with mock.patch.object(search_flow.messagebox,'askyesno',return_value=True) as ask:
            self.button(d,'Read and include').invoke();self.assertIn(NAME,ask.call_args[0][1]);self.assertIn('To: privacy@infotracer.com',ask.call_args[0][1])
            approve.invoke();self.assertNotIn('beenverified',ask.call_args[0][1])
        self.assertEqual([a['procedure_id'] for a in auto_send.pending(self.core.root,self.v)],['privacy-infotracer-com'])
        self.assertEqual(mails.set('privacy-infotracer-com','Status'),'Approved, not sent yet');self.assertEqual(self.core.delivery.list(),[])
    def test_profile_change_after_reading_cancels(self):
        self.gmail();self.save('infotracer','https://infotracer.com/fictional')
        d=search_flow.dialog(self.app,self.v,self.pid);self.tree(d,0).selection_set('privacy-infotracer-com');self.window.update()
        with mock.patch.object(search_flow.messagebox,'askyesno',return_value=True):
            self.button(d,'Read and include').invoke();attrs=dict(base.PERSON,emails='changed@example.invalid')
            real=self.v.get
            with mock.patch.object(self.v,'get',side_effect=lambda i:dict(real(i),attributes=attrs)):self.button(d,'Approve included').invoke()
        self.assertEqual(auto_send.pending(self.core.root,self.v),[])
    def test_link_needs_a_yes_and_no_pause(self):
        self.save('spokeo','https://www.spokeo.com/fictional');d=search_flow.dialog(self.app,self.v,self.pid);hand=self.tree(d,1)
        hand.selection_set(hand.get_children()[0]);self.window.update()
        with mock.patch('webbrowser.open') as web,mock.patch.object(search_flow.messagebox,'askyesno',side_effect=[False,True]):
            self.button(d,'Open link').invoke();web.assert_not_called();self.button(d,'Open link').invoke();web.assert_called_once_with('https://www.spokeo.com/optout')
            self.core.set_paused(True,confirmed=True);self.button(d,'Open link').invoke();self.assertEqual(web.call_count,1)

for _name in [n for n in dir(base.Window) if n.startswith('test_')]:setattr(Flow,_name,None)  # already run by their own module

if __name__=='__main__':unittest.main()
