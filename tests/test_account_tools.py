"""Username search in the separate Linux environment. Fake runner and made-up names; no WSL, network or browser."""
import gc
import importlib.util
import io
import json
import re
import tempfile
import threading
import tkinter as tk
import unittest
from pathlib import Path
from tkinter import ttk
from unittest import mock
from urllib.parse import urlsplit
from privacy_guardian import account_import,account_links,account_tools
from privacy_guardian.account_cleanup import snapshot
from privacy_guardian.desktop import App
from privacy_guardian.desktop_core import DesktopCore

ROOT=Path(__file__).resolve().parents[1]

def script(name):
    spec=importlib.util.spec_from_file_location('account_tools_'+name,ROOT/'deploy'/'account-tools'/(name+'.py'))
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m

class Pipe(io.BytesIO):
    def close(self):self.sent=self.getvalue() if not self.closed else self.sent;super().close()

class Fake:
    def __init__(self,*lines):self.stdin=Pipe();self.stdout=io.BytesIO(b''.join((x if isinstance(x,bytes) else json.dumps(x).encode())+b'\n' for x in lines));self.killed=False
    def wait(self,timeout=None):return 0
    def kill(self):self.killed=True

RESULT={'event':'result','accounts':[{'url':'https://github.com/fictional','tools':['Sherlock','Maigret','Other']},{'url':'https://www.github.com/fictional','tools':['SpiderFoot']},{'url':5,'tools':[]}]}

class Scan(unittest.TestCase):
    def test_usernames_travel_only_over_standard_input(self):
        p=Fake({'event':'tool','tool':'Sherlock'},{'event':'finished','tool':'Sherlock','found':2},{'event':'failed','tool':'Maigret'},{'event':'tool','tool':'x'},RESULT);seen=[]
        r=account_tools.scan(['fictional'],stop=threading.Event(),emit=seen.append,start=lambda:p)
        self.assertEqual(json.loads(p.stdin.sent),{'usernames':['fictional'],'name':None});self.assertEqual(r['failed'],['Maigret'])
        self.assertEqual(r['accounts'],[{'url':'https://github.com/fictional','tools':['Sherlock','Maigret'],'for':None,'shown':[]},{'url':'https://www.github.com/fictional','tools':['SpiderFoot'],'for':None,'shown':[]}])
        self.assertEqual([e['event'] for e in seen],['tool','finished','failed'])
        with mock.patch.object(account_tools.subprocess,'Popen') as popen:account_tools._start()
        self.assertEqual(popen.call_args[0][0][1:],['-d','Centurion-Tools','-u','root','--exec','/opt/centurion/run.sh'])
    def test_bad_output_and_stop(self):
        go=lambda *lines,stop=None:account_tools.scan(['fictional'],stop=stop or threading.Event(),start=lambda:Fake(*lines))
        for lines in ((b'not json',),([1],),(),({'event':'result','accounts':'x'},)):
            with self.assertRaises(ValueError):go(*lines)
        with mock.patch.object(account_tools,'MAX_OUTPUT',5),self.assertRaises(ValueError):go(RESULT)
        stop=threading.Event();stop.set();self.assertIsNone(go(RESULT,stop=stop))
    def test_username_entry_and_installation_check(self):
        self.assertEqual(account_tools.usernames(' a.b; c_d, a.b '),['a.b','c_d'])
        self.assertEqual(account_tools.usernames(' '),[])
        for bad in ('me@example.invalid','-flag','x','a'*65,'{?}ab',' '.join('ab'+str(n) for n in range(9))):
            with self.assertRaises(ValueError):account_tools.usernames(bad)
        name=lambda x:account_tools.search_name({'attributes':{'legal_name':x}})
        self.assertEqual([name(x) for x in ('Fictional Q. Person Jr.','Zoë O’Example','Single','',None)],['Fictional Person','Zoe OExample',None,None,None])
        with self.assertRaises(ValueError):account_tools.scan([],stop=threading.Event(),start=lambda:Fake(RESULT))
        self.assertTrue(account_tools.installed(platform='win32',names=lambda:['Ubuntu','Centurion-Tools'],current=lambda:True))
        self.assertFalse(account_tools.installed(platform='win32',names=lambda:['Centurion-Tools'],current=lambda:False))
        self.assertFalse(account_tools.installed(platform='win32',names=lambda:['Ubuntu']));self.assertFalse(account_tools.installed(platform='linux'))
        def broken():raise OSError
        self.assertFalse(account_tools.installed(platform='win32',names=broken))

    def test_one_endless_line_is_not_read_whole(self):
        p=Fake(b'x'*500);asked=[]
        class Out(io.BytesIO):
            def readline(self,size=-1):asked.append(size);return super().readline(size)
        p.stdout=Out(p.stdout.getvalue())
        with mock.patch.object(account_tools,'MAX_OUTPUT',50),self.assertRaises(ValueError):account_tools.scan(['fictional'],stop=threading.Event(),start=lambda:p)
        self.assertEqual(asked,[51])

class LinuxSide(unittest.TestCase):
    def test_desktop_sharing_is_hidden_before_root_is_dropped(self):
        folder=ROOT/'deploy'/'account-tools';text=(folder/'run.sh').read_text(encoding='utf-8')
        for shared in ('/mnt/wslg','/mnt/wsl','/run/WSL','/tmp/.X11-unix'):self.assertIn(shared,text)
        order=[text.index(x) for x in ('unshare --mount','mount -t tmpfs','setpriv --reuid=centurion','/opt/centurion/scan.py')];self.assertEqual(order,sorted(order))
        self.assertIn('--no-new-privs --bounding-set=-all',text);self.assertLess(text.index('cat /etc/resolv.conf'),text.index('mount -t tmpfs'));self.assertIn("'run.sh'",(folder/'setup.ps1').read_text(encoding='utf-8'))
        setup=(folder/'setup.sh').read_text(encoding='utf-8');self.assertLess(setup.index('/etc/wsl.conf'),setup.index('install -m 755 "$SRC/run.sh"'))
    def test_runner_refuses_root(self):
        m=script('scan')
        with mock.patch.object(m.os,'geteuid',return_value=0,create=True),mock.patch.object(m.os,'umask'),mock.patch('sys.stdin',io.StringIO('{"usernames":["fictional"]}\n')),mock.patch('sys.stdout',io.StringIO()) as out:
            self.assertEqual(m.main(),2);self.assertEqual(json.loads(out.getvalue()),{'event':'refused'})
    def test_account_form_checks_and_adult_sites_are_removed(self):
        m=script('prepare');bad=['https://a.example/signup/check?u={}','https://a.example/api/auth/username','https://a.example/api/check_username/{}','https://a.example/username-available/{}',
            'https://a.example/?do=usernameExists&input={}','https://a.example/v3/register/validate?username={}','https://auth.a.example/v1/{}','https://archive.org/search.php?query={}','https://twitchtracker.com/{}','https://a.example/users/filter?search={}']
        good=['https://a.example/author/{}','https://a.example/u/{}','https://a.example/api/v1/accounts/lookup?acct={}']
        self.assertEqual([m.allowed(x) for x in bad],[False]*len(bad));self.assertEqual([m.allowed(x) for x in good],[True]*3);self.assertTrue(m.allowed(good[1],'https://api.a.example/search?q={}'))
        self.assertEqual(list(m.sherlock({'$schema':'s','A':{'url':good[0]},'B':{'url':good[0],'urlProbe':bad[0]},'C':{'url':good[0],'isNSFW':True}})),['$schema','A'])
        self.assertEqual(list(m.maigret({'engines':{},'sites':{'A':{'urlMain':'https://a.example'},'B':{'url':good[0],'activation':{'marks':[]}},'C':{'url':good[0],'tags':['porn']}}})['sites']),['A'])
        w=lambda **x:{'name':'n','uri_check':good[0],'cat':'social',**x}
        self.assertEqual(len(m.whatsmyname({'sites':[w(),w(post_body='x'),w(cat='xx NSFW xx'),w(valid=False),w(uri_check=bad[1])]})['sites']),1)
    def test_only_account_finder_stays_in_spiderfoot(self):
        m=script('prepare')
        with tempfile.TemporaryDirectory() as t:
            modules=Path(t)/'modules';modules.mkdir()
            for n in ('sfp_portscan_tcp.py','sfp_email.py','sfp__stor_db.py','sfp_accounts.py'):(modules/n).write_text('\n'.join(a for a,_ in m.SPIDERFOOT_OPTIONS))
            m.spiderfoot(t);self.assertEqual(sorted(p.name for p in modules.iterdir()),['sfp__stor_db.py','sfp_accounts.py'])
            self.assertNotIn(': True',(modules/'sfp_accounts.py').read_text())
            with self.assertRaises(SystemExit):m.spiderfoot(t)
    def test_tools_run_side_by_side_and_one_failure_does_not_stop_the_rest(self):
        m=script('scan');keep=tempfile.TemporaryDirectory();self.addCleanup(keep.cleanup);out=io.StringIO();calls=[]
        def sherlock(name,folder):calls.append(name);return [('Git','https://git.example/'+name,()),('Bad','https://bad.example/'+name,())] if name=='fictional' else [('Bad','https://bad.example/x',())]
        def maigret(name,folder):return [('Git','https://git.example/fictional',('Jane Doe','Jane Doe'))] if name=='fictional' else []
        def spiderfoot(name,folder):
            if name=='fictional':raise RuntimeError
            return [('Git','https://git.example/janedoe',())]
        done=mock.Mock(side_effect=SystemExit)
        with mock.patch.multiple(m,KEEP=Path(keep.name),clear=lambda:None,TOOLS=(('Sherlock',sherlock),('Maigret',maigret),('SpiderFoot',spiderfoot),('Name search',spiderfoot)),
                once=lambda tool,name:tool(name,None),spiderfoot=spiderfoot),mock.patch('sys.stdin',io.StringIO('{"usernames":["fictional"],"name":"Jane Doe"}\n')),mock.patch('sys.stdout',out),\
                mock.patch.object(m.os,'umask'),mock.patch.object(m.os,'_exit',done),mock.patch.object(m.os,'geteuid',lambda:1000,create=True):
            with mock.patch.object(m,'watching',lambda:None),self.assertRaises(SystemExit):m.main()
        events=[json.loads(x) for x in out.getvalue().splitlines()]
        self.assertEqual({e['tool'] for e in events if e['event']=='failed'},{'SpiderFoot'});self.assertEqual(len(calls),2)
        self.assertEqual(events[-1]['accounts'],[{'url':'https://git.example/fictional','for':0,'tools':['Maigret','Sherlock'],'shown':['Jane Doe']},{'url':'https://git.example/janedoe','for':-1,'tools':['Name search'],'shown':[]}])
    def test_name_on_the_page(self):
        m=script('scan');self.assertEqual(m.shown({'fullname':'Jane Doe','name':'jane_doe1'},'jane.doe1'),('Jane Doe',))
        self.assertEqual(m.shown({'first_name':'Jane','last_name':'Doe'},'x1'),('Jane Doe',));self.assertEqual(m.shown({'uid':'5'},'x1'),())
    def test_runner_refuses_bad_names(self):
        m=script('scan')
        for line in ('','{}','{"usernames":[]}','{"usernames":["-x"]}','{"usernames":["a b"]}','[]','{"usernames":[],"name":"x\\" -m"}','{"usernames":[],"name":null}'):
            with mock.patch('sys.stdin',io.StringIO(line+'\n')),mock.patch('sys.stdout',io.StringIO()) as out,mock.patch.object(m.os,'umask'):
                self.assertEqual(m.main(),2);self.assertEqual(json.loads(out.getvalue()),{'event':'refused'})
    def test_every_package_is_pinned_with_a_hash(self):
        for name in ('requirements.txt','requirements-spiderfoot.txt'):
            text=(ROOT/'deploy'/'account-tools'/name).read_text(encoding='utf-8').replace('\\\n',' ')
            lines=[x for x in text.splitlines() if x.strip() and not x.startswith('#')];self.assertGreater(len(lines),20)
            for x in lines:self.assertRegex(x,r'^[a-z0-9_.-]+==\S+ .*--hash=sha256:[0-9a-f]{64}')

class Sites(unittest.TestCase):
    def test_a_username_in_the_website_name_is_not_kept(self):
        rows=[{'url':'https://fictional.weebly.com/'},{'url':'https://Fictional.Person.blog.example/'},{'url':'https://fictional.com/x'},{'url':'https://notfictional.example.net/'}]
        self.assertEqual([r['host'] for r in account_import.sites(rows,['Fictional','fictional.person'])['sites']],['blog.example','fictional.com','notfictional.example.net','weebly.com'])

    def test_likeliest_first_and_strangers_last(self):
        row=lambda host,tools,shown=(),n=0:{'url':'https://'+host+'/fictional','tools':tools,'shown':list(shown),'for':n}
        rows=account_import.sites([row('a.example',['Sherlock'],['Someone Else']),row('b.example',['Sherlock']),row('c.example',['Sherlock']),row('c.example',['Maigret']),
            row('d.example',['Maigret'],['JANÉ Q. Doe']),row('e.example',['Name search'],n=-1),row('gist.github.com',['Sherlock']),row('github.com',['Maigret'],n=1)],(),['Jane Doe'])['sites']
        self.assertEqual([(r['host'],account_import.confidence(r)) for r in rows],[('d.example','Your name'),('c.example','2 tools agree'),('b.example','One tool only'),
            ('github.com','One tool only'),('e.example','Guess from your name'),('a.example','Shows another name')]);self.assertEqual(rows[3]['more'],1)
        c=lambda s:account_import.compare(s,['Jane Marie Doe','J. Roe']);self.assertEqual([c(x) for x in ('Doe, Jane','Jane','Jane Smith','Bob Smith','cool gamer 99','Bob','Иван Петров','')],[0,1,1,2,1,1,1,1])

class Links(unittest.TestCase):
    def test_every_link_is_https_on_its_own_site(self):
        rows=account_links._links();self.assertGreater(len(rows),2500)
        for host,(effort,url) in rows.items():
            p=urlsplit(url);self.assertEqual(p.scheme,'https');self.assertTrue(p.hostname==host or p.hostname.endswith('.'+host),host);self.assertIn(effort,account_links.EFFORT)
        for host,(effort,url) in account_links.CHECKED.items():self.assertTrue(url.startswith('https://'));self.assertIn(effort,account_links.EFFORT);self.assertTrue(account_links.find(host)['checked'])
        self.assertEqual(account_links.find('gist.github.com'),account_links.find('github.com'));self.assertIsNone(account_links.find('nothing.example.net'));self.assertIsNone(account_links.find('com'))
    def test_open_asks_first_and_respects_pause(self):
        app=mock.Mock();app.core.is_paused.return_value=True;opened=[]
        self.assertIn('paused',account_links.open_page(app,'github.com',None,opened.append));app.core.is_paused.return_value=False
        self.assertIn('No deletion link',account_links.open_page(app,'nothing.example.net',None,opened.append))
        with mock.patch('tkinter.messagebox.askyesno',return_value=False):account_links.open_page(app,'github.com',None,opened.append)
        self.assertEqual(opened,[])
        with mock.patch('tkinter.messagebox.askyesno',return_value=True) as ask:account_links.open_page(app,'github.com',None,opened.append)
        self.assertEqual(opened,[account_links.find('github.com')['url']]);self.assertIn(opened[0],ask.call_args[0][1])

class Window(unittest.TestCase):
    def setUp(self):
        try:self.w=tk.Tk()
        except tk.TclError as e:raise unittest.SkipTest('No Tk display: '+str(e))
        self.addCleanup(gc.collect);self.addCleanup(self.w.destroy)
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.core=DesktopCore(Path(t.name)/'active');self.v=self.core.initialize_vault('synthetic-tools-pass')
        self.pid=self.v.put({'legal_name':'Fictional Tools Person','usernames':['fictional.one']},'self')
        self.app=App(self.w,self.core);self.parent=tk.Toplevel(self.w);self.calls=[]
    def runner(self,names,person,*,stop,emit):
        self.calls.append((names,person));emit({'event':'finished','tool':'Sherlock','found':1});return {'accounts':[{'url':'https://github.com/fictional','tools':['Sherlock','Maigret']},RESULT['accounts'][1]],'failed':['Maigret']}
    def open(self,answer,ok=True,ready=True):
        with mock.patch('tkinter.simpledialog.askstring',return_value=answer) as ask,mock.patch('tkinter.messagebox.askyesno',return_value=ok) as confirm,mock.patch('tkinter.messagebox.showinfo') as info:
            account_tools.dialog(self.app,self.v,self.pid,self.parent,lambda:None,ready=lambda:ready,runner=self.runner)
            for _ in range(60):
                self.w.update()
                if any(isinstance(x,tk.Toplevel) and x.title()=='Import accounts' for x in self.parent.winfo_children()):break
                threading.Event().wait(.02)
        return ask,confirm,info
    def test_saved_usernames_are_filled_in_and_results_reviewed(self):
        ask,confirm,_=self.open('fictional.one; second')
        self.assertEqual(ask.call_args[1]['initialvalue'],'fictional.one');self.assertIn('second',confirm.call_args[0][1])
        self.assertIn('fictional.person',confirm.call_args[0][1]);self.assertEqual(self.calls,[(['fictional.one','second'],'Fictional Person')]);self.assertEqual(self.v.get(self.pid)['attributes']['usernames'],['fictional.one','second'])
        d=next(x for x in self.parent.winfo_children() if isinstance(x,tk.Toplevel))
        def walk(x):
            for c in x.winfo_children():
                yield c
                yield from walk(c)
        tree=next(x for x in walk(d) if isinstance(x,ttk.Treeview))
        self.assertEqual(tree.item('github.com')['values'],['','github.com','3 tools agree','','Easy','https://github.com/fictional'])
        self.assertTrue(any('Maigret did not finish' in d.getvar(str(x.cget('textvariable'))) for x in walk(d) if isinstance(x,ttk.Label) and str(x.cget('textvariable'))))
        self.assertEqual(snapshot(self.core.root,self.v,self.pid)['rows'],[])
    def test_nothing_runs_without_approval_setup_or_when_paused(self):
        self.open('fictional.one',ok=False);self.open(None);self.open('me@example.invalid')
        self.assertIn('not set up',self.open('fictional.one',ready=False)[2].call_args[0][1])
        self.core.set_paused(True,confirmed=True);self.assertIn('paused',self.open('fictional.one')[2].call_args[0][1])
        self.core.set_paused(False,confirmed=True);(self.core.root/'RECOVERY_REVIEW_REQUIRED').touch();self.assertIn('recovery',self.open('fictional.one')[2].call_args[0][1])
        self.assertEqual(self.calls,[]);self.assertEqual(self.v.get(self.pid)['attributes']['usernames'],['fictional.one'])

if __name__=='__main__':unittest.main()
