"""Batch review dialog driven through real Tk callbacks (needs a display; skips otherwise).

Fictional profile, intercepted SMTP transport and browser opener: no network.
"""
import tempfile
import tkinter as tk
import unittest
import webbrowser
from datetime import datetime,timezone
from pathlib import Path
from unittest import mock
from tkinter import ttk
from privacy_guardian import desktop,outbound
from privacy_guardian.desktop import App
from privacy_guardian.desktop_core import DesktopCore

TITLE='Batch review queue — local only'

def walk(w):
    for c in w.winfo_children():
        yield c
        yield from walk(c)

class BatchReviewUiTests(unittest.TestCase):
    def setUp(self):
        try:self.window=tk.Tk()
        except tk.TclError as e:raise unittest.SkipTest('No Tk display: '+str(e))
        self.addCleanup(self.window.destroy)
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.core=DesktopCore(Path(t.name)/'active');self.secret='synthetic-batch-ui-passphrase'
        v=self.core.initialize_vault(self.secret)
        attrs={'legal_name':'Fictional Batch Person','emails':'batch@example.invalid','phones':'5555550100'}
        self.pid=v.put(attrs,'self')
        now=datetime.now(timezone.utc)
        ledger=self.core.exposure_ledger(v)
        for broker in ('apollo','intelius'):
            b=self.core.broker(broker);ledger.add(v,self.pid,b,'https://'+b.domain+'/fictional',attrs,attested=True,now=now)
        self.app=App(self.window,self.core)
        self.answers=[];self.info=[];self.errors=[];self.sent=[];self.opened=[]
        patches=[mock.patch.object(desktop.messagebox,'askyesnocancel',return_value=False),
                 mock.patch.object(desktop.messagebox,'askyesno',side_effect=lambda *a,**k:self.answers.pop(0)),
                 mock.patch.object(desktop.messagebox,'showinfo',side_effect=lambda *a,**k:self.info.append(a)),
                 mock.patch.object(desktop.messagebox,'showerror',side_effect=lambda *a,**k:self.errors.append(a)),
                 mock.patch.object(outbound,'smtp_send',side_effect=lambda *a:self.sent.append(a)),
                 mock.patch.object(webbrowser,'open',side_effect=lambda url,*a,**k:self.opened.append(url) or True),
                 mock.patch.object(self.app,'ask_secret',side_effect=lambda prompt:self.secret),
                 mock.patch.object(self.app,'mailbox_inputs',return_value=('gmail','sender@example.invalid','synthetic-token'))]
        for p in patches:p.start();self.addCleanup(p.stop)

    def dialog(self):
        button=[w for w in walk(self.app.planning) if isinstance(w,ttk.Button) and w.cget('text')=='Batch review queue']
        self.assertEqual(len(button),1);button[0].invoke()
        dialogs=[w for w in self.window.winfo_children() if isinstance(w,tk.Toplevel) and w.title()==TITLE]
        self.assertEqual(len(dialogs),1);return dialogs[0]

    def press(self,dialog,label):
        b=[w for w in walk(dialog) if isinstance(w,ttk.Button) and w.cget('text')==label];self.assertEqual(len(b),1);b[0].invoke()

    def rows(self,dialog):
        tree=[w for w in walk(dialog) if isinstance(w,ttk.Treeview)][0]
        return tree,[tree.item(i,'values') for i in tree.get_children()]

    def test_paused_vault_prepares_nothing(self):
        self.core.set_paused(True,confirmed=True)
        d=self.dialog()
        self.assertEqual(self.rows(d)[1],[])
        self.assertEqual(self.sent,[]);self.assertEqual(self.opened,[])

    def test_individual_approval_cancel_send_and_form(self):
        d=self.dialog()
        tree,rows=self.rows(d)
        self.assertEqual([r[2] for r in rows],['Web form','Email'])
        self.assertIn('Public listing',rows[0][1])
        tree.selection_set(tree.get_children()[1])
        # Declining the exact message sends nothing and reserves nothing.
        self.answers.append(False);self.press(d,'Review and approve selected')
        self.assertEqual(self.sent,[]);self.assertEqual(self.core.delivery.list(),[])
        tree.selection_set(tree.get_children()[1])
        # Approving sends exactly one message through the existing guarded path.
        self.answers.append(True);self.press(d,'Review and approve selected')
        self.assertEqual(len(self.sent),1)
        self.assertEqual([r['state'] for r in self.core.delivery.list()],['smtp_accepted'])
        tree,rows=self.rows(d)
        self.assertEqual([r[2] for r in rows],['Web form'])
        # Form: opens only the reviewed official URL after confirmation; nothing submitted.
        self.answers.append(True);self.press(d,'Review and approve selected')
        self.assertEqual(len(self.opened),1);self.assertTrue(self.opened[0].startswith('https://'))
        self.assertEqual(self.rows(d)[1],[])
        self.assertEqual(self.errors,[]);self.assertEqual(self.answers,[])

    def test_stale_item_refused(self):
        d=self.dialog()
        self.core.set_paused(True,confirmed=True)
        self.press(d,'Review and approve selected')
        self.assertEqual(self.sent,[]);self.assertEqual(self.opened,[])
        self.assertTrue(any('changed' in str(a) for a in self.info))

    def test_standing_approval_needs_typed_confirmation(self):
        from privacy_guardian import auto_send
        from privacy_guardian.oauth_store import OAuthStore
        from privacy_guardian.google_oauth import SCOPES,TOKEN
        v=self.core.unlock_vault(self.secret)
        OAuthStore(self.core.root,v).write('gmail',{'mailbox':'mail@example.invalid','credentials':{'scopes':SCOPES,'token_uri':TOKEN,'token':'t'}})
        self.app.render_plan(v)
        email=[i for i in self.app.plan_tree.get_children() if self.app.plan_tree.item(i,'values')[2]=='Review and send the email'][0]
        self.app.plan_tree.selection_set(email)
        for typed,expected in (('send it',0),('SEND AUTOMATICALLY',1)):
            self.answers.append(True)
            with mock.patch.object(desktop.simpledialog,'askstring',return_value=typed):
                [w for w in walk(self.app.planning) if isinstance(w,ttk.Button) and w.cget('text')=='Standing approval (auto-send)'][0].invoke()
            self.assertEqual(len(auto_send.pending(self.core.root,self.core.unlock_vault(self.secret))),expected)
            self.assertIn('1 approved' if expected else 'Automatic emails: off',self.app.mode.get())
        self.assertEqual(self.sent,[]);self.assertEqual(self.errors,[])

    def test_each_automatic_email_is_included_separately(self):
        from privacy_guardian import auto_send
        from privacy_guardian.oauth_store import OAuthStore
        from privacy_guardian.google_oauth import SCOPES,TOKEN
        v=self.core.unlock_vault(self.secret)
        OAuthStore(self.core.root,v).write('gmail',{'mailbox':'mail@example.invalid','credentials':{'scopes':SCOPES,'token_uri':TOKEN,'token':'t'}})
        self.answers.append(False)
        def drive(d):
            tree=[w for w in walk(d) if isinstance(w,ttk.Treeview)][0];box=[w for w in walk(d) if isinstance(w,tk.Text)][0]
            entry=[w for w in walk(d) if isinstance(w,ttk.Entry)][0];entry.insert(0,'SEND AUTOMATICALLY')
            self.assertEqual(len(tree.get_children()),22)
            self.press(d,'Approve included')  # nothing is included by default
            self.assertEqual(auto_send.pending(self.core.root,v),[])
            self.assertIn('privacy@beenverified.com',box.get('1.0','end'))
            self.press(d,'Include this email');self.assertIn('privacy@peoplelooker.com',box.get('1.0','end'))
            self.press(d,'Skip this email');self.press(d,'Include this email')
            tree.selection_set(tree.get_children()[2]);self.press(d,'Skip this email')
            entry.delete(0,'end');self.press(d,'Approve included')
            self.assertEqual(auto_send.pending(self.core.root,v),[])
            entry.insert(0,'SEND AUTOMATICALLY');self.press(d,'Approve included')
        with mock.patch.object(self.window,'wait_window',side_effect=drive),mock.patch('privacy_guardian.one_folder.updater_script',return_value=None):
            self.app.automatic_email_requests()
        self.assertEqual(self.errors,[],self.info)
        self.assertEqual([a['procedure_id'] for a in auto_send.pending(self.core.root,self.core.unlock_vault(self.secret))],['privacy-beenverified-com'])
        self.assertEqual(self.sent,[]);self.assertEqual(self.errors,[])

if __name__=='__main__':
    unittest.main()
