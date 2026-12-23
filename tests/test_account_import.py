"""Username results into Account cleanup. Made-up files and profile, no network."""
import gc
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from tkinter import ttk
from unittest import mock
from privacy_guardian import account_import
from privacy_guardian.account_cleanup import snapshot
from privacy_guardian.desktop import App
from privacy_guardian.desktop_core import DesktopCore

SHERLOCK='''username,name,url_main,url_user,exists,http_status,response_time_s
fictional,GitHub,https://github.com/,https://www.github.com/fictional,Claimed,200,0.1
fictional,Other,https://other.example/,https://other.example/fictional,Available,404,0.1
fictional,Forum,https://forum.example.net/,https://forum.example.net/u/fictional?x=1,Claimed,200,
'''

class Files(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.dir=Path(t.name)
    def load(self,text):
        p=self.dir/'r.csv';p.write_text(text,encoding='utf-8');return account_import.load(p)
    def test_supported_tools(self):
        self.assertEqual([r['host'] for r in self.load(SHERLOCK)['sites']],['forum.example.net','github.com'])
        self.assertEqual([r['host'] for r in self.load(SHERLOCK.replace('response_time_s','error_reason'))['sites']],['forum.example.net','github.com'])
        r=self.load('Updated,Type,Module,Source,F/P,Data\n1,ACCOUNT_EXTERNAL_OWNED,sfp_accounts,x,0,"GitHub (Category: coding)\nhttps://github.com/fictional"\n1,EMAILADDR,m,x,0,https://no.example.net/x\n')
        self.assertEqual(([(x['host'],x['url']) for x in r['sites']],r['skipped']),([('github.com','https://github.com/fictional')],0))
        self.assertEqual(self.load('SITE,USERNAME,CATEGORY,LINK\nGitHub,fictional,coding,https://github.com/fictional\n')['sites'][0]['host'],'github.com')
    def test_untrusted_content(self):
        bad=['javascript:alert(1)','file:///c:/x','https://a@github.com/x','https://[bad','https://','https://127.0.0.1/x','https://localhost/x','']
        r=self.load('site,link\n'+''.join('x,'+u+'\n' for u in bad));self.assertEqual((r['sites'],r['skipped']),([],len(bad)))
        with self.assertRaises(ValueError):self.load('a,b\n1,2\n')
        with mock.patch.object(account_import,'MAX_ROWS',1),self.assertRaises(ValueError):self.load(SHERLOCK)
        with mock.patch.object(account_import,'MAX_BYTES',10),self.assertRaises(ValueError):self.load(SHERLOCK)

class Window(unittest.TestCase):
    def test_only_ticked_accounts_are_added_without_the_username(self):
        try:w=tk.Tk()
        except tk.TclError as e:raise unittest.SkipTest('No Tk display: '+str(e))
        self.addCleanup(gc.collect);self.addCleanup(w.destroy)
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);folder=Path(t.name)
        core=DesktopCore(folder/'active');v=core.initialize_vault('synthetic-import-pass');pid=v.put({'legal_name':'Fictional Import Person'},'self')
        app=App(w,core);p=folder/'r.csv';p.write_text(SHERLOCK,encoding='utf-8');done=[]
        parent=tk.Toplevel(w)
        with mock.patch('tkinter.filedialog.askopenfilename',return_value=str(p)):account_import.dialog(app,v,pid,parent,lambda:done.append(1))
        d=next(x for x in parent.winfo_children() if isinstance(x,tk.Toplevel))
        def walk(x):
            for c in x.winfo_children():
                yield c
                yield from walk(c)
        button=lambda text:next(x for x in walk(d) if isinstance(x,ttk.Button) and x.cget('text').startswith(text))
        tree=next(x for x in walk(d) if isinstance(x,ttk.Treeview));self.assertEqual(str(button('Add ticked').cget('state')),'disabled')
        tree.selection_set('github.com');button('Tick').invoke()
        with mock.patch('tkinter.messagebox.askyesno',return_value=False):button('Add ticked').invoke()
        self.assertEqual(snapshot(core.root,v,pid)['rows'],[])
        with mock.patch('tkinter.messagebox.askyesno',return_value=True),mock.patch('tkinter.messagebox.showinfo') as info:button('Add ticked').invoke()
        self.assertEqual([r['host'] for r in snapshot(core.root,v,pid)['rows']],['github.com']);self.assertEqual(done,[1])
        self.assertIn('1 added',info.call_args[0][1])
        from privacy_guardian.service_cases import ServiceCases
        store=ServiceCases(core.root,v);self.assertEqual(store.get(store.list()[0]['id'])['target'],'https://github.com/')

if __name__=='__main__':unittest.main()
