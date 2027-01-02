"""Putting a backup back into use. Fictional people and temporary folders only; no mailbox, network or browser."""
import json
import os
import tempfile
import tkinter as tk
import unittest
from datetime import datetime,timedelta,timezone
from pathlib import Path
from tkinter import ttk
from unittest import mock

from privacy_guardian import desktop,restore_backup,restore_ui
from privacy_guardian.auto_send import DESTINATIONS
from privacy_guardian.backup_set import create_backup
from privacy_guardian.controls import MARKER,PENDING,RESTORED,RETIRED,present,require_running
from privacy_guardian.data_location import _files
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.restore_backup import NotRestored,candidates,confirm,find,restore,review

SECRET='synthetic-restore-passphrase'
FIRST,SECOND,THIRD=sorted(DESTINATIONS)[:3]
NOW=datetime(2027,1,2,12,tzinfo=timezone.utc)

class Base(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.base=Path(t.name).resolve();self.root=self.base/'live';self.core=DesktopCore(self.root)
        self.v=self.core.initialize_vault(SECRET);self.i=self.v.put({'legal_name':'Synthetic Owner','emails':'owner@example.com'},'self')
        self.request=self.sent(FIRST,NOW-timedelta(days=20))
        self.backup=self.base/'backup'
        create_backup(self.root,self.backup,SECRET,include_operations=True)
    def sent(self,procedure,when):
        r=self.core.delivery.reserve(self.i,procedure,now=when);self.core.delivery.finish(r,'smtp_accepted',now=when);return r
    def reopen(self):
        core=DesktopCore(self.root);return core,core.unlock_vault(SECRET)
    def restore(self,**kw):return restore(self.root,kw.pop('backup',self.backup),kw.pop('secret',SECRET),confirmed=True,now=NOW,**kw)

class RestoreTests(Base):
    def test_restored_data_is_back_and_the_replaced_data_is_kept(self):
        self.v.put({'legal_name':'Added Later'},'self');(self.root/'oauth.vault').write_bytes(b'saved sign-in');(self.root/'standing-emails.json').write_text('{}')
        before=_files(self.root);result=self.restore();core,v=self.reopen()
        self.assertEqual(v.list_profiles(),[self.i]);self.assertEqual([r['procedure_id'] for r in core.delivery.list()],[FIRST])
        for name in ('oauth.vault','standing-emails.json',PENDING):self.assertFalse((self.root/name).exists(),name)
        self.assertEqual([p.name for p in self.root.iterdir() if p.name.startswith(('.restore','.replaced'))],[])
        kept=Path(result['kept']);saved=_files(kept);saved.pop(RETIRED);self.assertEqual(saved,before)
        with self.assertRaises(ValueError):require_running(kept)
    def test_sending_stays_blocked_until_later_emails_are_recorded(self):
        self.sent(SECOND,NOW-timedelta(days=1));self.restore();core,v=self.reopen()
        self.assertTrue(core.is_paused())
        with self.assertRaises(ValueError):core.set_paused(False,confirmed=True)
        (self.root/MARKER).unlink()
        with self.assertRaises(ValueError):require_running(self.root)
        core.set_paused(True,confirmed=True)
        rows=candidates(core,v);known=[r for r in rows if r['known']]
        self.assertEqual([(r['kind'],r['procedure']) for r in known],[('first',SECOND)]);self.assertEqual(rows[0],known[0])
        self.assertIn(('followup',FIRST),[(r['kind'],r['procedure']) for r in rows])
        with self.assertRaises(ValueError):confirm(core,v,known)
        follow=next(r for r in rows if r['kind']=='followup')
        self.assertEqual(confirm(core,v,[*known,follow],checked=True,now=NOW),2)
        self.assertIsNone(review(self.root));self.assertTrue(core.is_paused());core.set_paused(False,confirmed=True);require_running(self.root)
        with self.assertRaises(ValueError):core.delivery.reserve(self.i,SECOND)
        row=next(r for r in core.delivery.list() if r['id']==self.request)
        with self.assertRaises(ValueError):core.delivery.reserve_followup(self.request,row,'<x@example.com>',now=NOW+timedelta(days=60))
        from privacy_guardian.migration_inventory import validate_ledger
        validate_ledger(self.root/'delivery.db')
    def test_changed_list_is_refused_before_anything_is_recorded(self):
        self.restore();core,v=self.reopen();rows=[r for r in candidates(core,v) if r['kind']=='first'][:2]
        core.delivery.reserve(self.i,rows[1]['procedure'])
        with self.assertRaises(ValueError):confirm(core,v,rows,checked=True)
        self.assertNotIn(rows[0]['procedure'],[r['procedure_id'] for r in core.delivery.list()]);self.assertTrue(present(self.root,RESTORED))
    def test_refusals_change_nothing(self):
        before=_files(self.root);bad=self.base/'bad'
        create_backup(self.root,bad,SECRET,include_operations=True)
        with (bad/'delivery.db').open('ab') as f:f.write(b'x')
        with self.assertRaisesRegex(NotRestored,'passphrase'):self.restore(secret='another-synthetic-passphrase')
        with self.assertRaisesRegex(NotRestored,'damaged'):self.restore(backup=bad)
        with self.assertRaises(ValueError):restore(self.root,self.backup,SECRET)
        (self.root/RETIRED).write_text('x')
        with self.assertRaisesRegex(NotRestored,'moved copy'):self.restore()
        (self.root/RETIRED).unlink()
        self.assertEqual(_files(self.root),before);self.assertEqual({p.name for p in self.base.iterdir()},{'live','backup','bad'})
    def test_file_in_use_puts_everything_back(self):
        # Windows refuses to rename a file another program has open.
        before=_files(self.root);real=os.rename
        for stuck in ('registry.db','.restore-'):
            def rename(a,b,stuck=stuck):
                if Path(a).name==stuck and Path(a).parent==self.root or stuck=='.restore-' and Path(a).parent.name.startswith(stuck) and Path(a).name=='operations.db':raise PermissionError('in use')
                real(a,b)
            with mock.patch.object(restore_backup.os,'rename',rename),self.assertRaisesRegex(NotRestored,'left as it was'):self.restore()
            self.assertEqual(_files(self.root),before);self.assertEqual({p.name for p in self.base.iterdir()},{'live','backup'})
        self.restore();self.assertEqual(self.reopen()[1].list_profiles(),[self.i])
    def test_cut_off_halfway_stays_blocked_and_can_be_restarted(self):
        real=os.rename;count=[]
        def rename(a,b):
            count.append(1)
            if len(count)>3:raise PermissionError('in use')
            real(a,b)
        with mock.patch.object(restore_backup.os,'rename',rename),self.assertRaisesRegex(NotRestored,'halfway'):self.restore()
        self.assertTrue(present(self.root,PENDING))
        with self.assertRaises(ValueError):require_running(self.root)
        restore(self.root,self.backup,SECRET,confirmed=True,now=NOW+timedelta(minutes=1))
        self.assertEqual(self.reopen()[1].list_profiles(),[self.i]);self.assertFalse(present(self.root,PENDING))
    def test_backup_without_history_keeps_the_history_here(self):
        plain=self.base/'plain';create_backup(self.root,plain,SECRET);self.sent(SECOND,NOW)
        self.assertFalse(self.restore(backup=plain)['history']);core,_=self.reopen()
        self.assertEqual({r['procedure_id'] for r in core.delivery.list()},{FIRST,SECOND})
    def test_damaged_records_are_replaced(self):
        (self.root/'operations.db').write_bytes(b'\x00broken'*300)
        with self.assertRaises(Exception):DesktopCore(self.root)
        self.restore();self.assertEqual(self.reopen()[1].list_profiles(),[self.i])
    def test_new_pc(self):
        self.root=self.base/'new';DesktopCore(self.root);self.restore()
        core,v=self.reopen();self.assertEqual(v.list_profiles(),[self.i]);self.assertEqual(len(core.delivery.list()),1)
    def test_folder_of_backups_uses_the_newest(self):
        folder=self.base/'many';folder.mkdir()
        for name,created in (('b','2026-12-30T00:00:00+00:00'),('a','2027-01-01T00:00:00+00:00')):
            (folder/name).mkdir();(folder/name/'manifest.json').write_text(json.dumps({'created':created}))
        (folder/'c').mkdir();self.assertEqual(find(folder).name,'a');self.assertEqual(find(folder/'b').name,'b')
        with self.assertRaises(NotRestored):find(folder/'c')
    def test_restored_folder_cannot_be_staged_or_moved_on_before_the_check(self):
        self.restore()
        with self.assertRaises(ValueError):self.core.stage_rotation(self.base/'staged',SECRET,SECRET+'-new',confirmed=True,include_operations=True)

class WindowTests(Base):
    def setUp(self):
        super().setUp()
        try:self.window=tk.Tk()
        except tk.TclError as e:self.skipTest('No Tk display: '+str(e))
        self.addCleanup(lambda:self.window.destroy());self.sent(SECOND,NOW-timedelta(days=1));self.restore()
        self.core,self.v=self.reopen()
        self.app=desktop.App(self.window,self.core);self.app.open_desktop_vault=lambda dialog=None:self.v
    def walk(self,w):
        yield w
        for c in w.winfo_children():yield from self.walk(c)
    def button(self,w,text):return next(b for b in self.walk(w) if isinstance(b,ttk.Button) and b.cget('text')==text)
    def resume(self,act):
        failed=[]
        def drive():
            d=next(w for w in self.window.winfo_children() if isinstance(w,tk.Toplevel))
            try:d.update();act(d)
            except Exception as e:failed.append(e)
            finally:
                if d.winfo_exists():d.destroy()
        self.window.after(50,drive)
        with mock.patch.object(desktop.messagebox,'askyesno',return_value=True):self.app.change_pause(False)
        if failed:raise failed[0]
    def test_resume_asks_first_and_then_resumes(self):
        self.assertIn('Restored from a backup',self.app.pause_status.get()) if self.app.refresh_pause_status() is None else None
        self.resume(lambda d:self.button(d,'Not now').invoke())
        self.assertTrue(self.core.is_paused());self.assertTrue(present(self.root,RESTORED))
        def answer(d):
            save=self.button(d,'Save and continue');self.assertEqual(str(save.cget('state')),'disabled')
            tree=next(w for w in self.walk(d) if isinstance(w,ttk.Treeview));first,second=tree.get_children()[:2]
            self.assertEqual((tree.set(first,'sent'),tree.set(second,'sent')),('✓',''))
            tree.selection_set(second);tree.focus(second);self.button(d,'Tick or untick').invoke();self.button(d,'Tick or untick').invoke();self.assertEqual(tree.set(second,'sent'),'')
            next(w for w in self.walk(d) if isinstance(w,ttk.Checkbutton)).invoke();save.invoke()
        self.resume(answer)
        self.assertFalse(self.core.is_paused());self.assertEqual({r['procedure_id'] for r in self.core.delivery.list()},{FIRST,SECOND})
    def test_restore_button_and_start_offer(self):
        with mock.patch.object(restore_ui.messagebox,'askyesno',return_value=True),mock.patch.object(restore_ui.filedialog,'askdirectory',return_value=str(self.backup)),\
             mock.patch.object(restore_ui.simpledialog,'askstring',return_value='not-the-right-passphrase'),mock.patch.object(restore_ui.messagebox,'showerror') as error:
            self.app.restore_backup()
        self.assertIn('passphrase',error.call_args[0][1]);self.assertTrue(self.window.winfo_exists())
        with mock.patch.object(restore_ui.messagebox,'askyesno',return_value=True),mock.patch.object(restore_ui.filedialog,'askdirectory',return_value=str(self.backup)),\
             mock.patch.object(restore_ui.simpledialog,'askstring',return_value=SECRET),mock.patch.object(restore_ui.messagebox,'showinfo') as said:
            self.assertTrue(restore_ui.run(self.window,self.root))
        self.assertIn('-before-restore-',said.call_args[0][1])
    def test_damaged_start_offers_a_restore(self):
        (self.root/'registry.db').write_bytes(b'\x00broken'*300)
        with mock.patch.object(desktop.sys,'argv',['x','--root',str(self.root)]),mock.patch.object(desktop.messagebox,'askyesno',return_value=True) as ask,\
             mock.patch.object(restore_ui,'run',return_value=True) as run,self.assertRaises(SystemExit):desktop.main()
        self.assertIn('registry.db',ask.call_args[0][1]);self.assertEqual(run.call_args[0][1],self.root)

if __name__=='__main__':unittest.main()
