import gc
import sqlite3
import tempfile
import threading
import time
import tkinter as tk
import unittest
from pathlib import Path
from tkinter import messagebox
from unittest import mock
from privacy_guardian import error_help,waiting
from privacy_guardian.desktop import App,DesktopCore,main
from privacy_guardian.oauth_sessions import enroll

class WaitingTest(unittest.TestCase):
    def setUp(self):
        gc.collect()  # Free earlier tests' closed windows here, not on a waiting step's thread.
        try:self.w=tk.Tk()
        except tk.TclError as e:self.skipTest(str(e))
        self.w.withdraw();self.addCleanup(self.close)
    def close(self):
        try:self.w.destroy()
        except tk.TclError:pass
    def boxes(self):return [c for c in self.w.winfo_children() if isinstance(c,tk.Toplevel)]
    def test_window_stays_alive_and_result_and_error_come_back(self):
        beats=[]
        def beat():beats.append(len(self.boxes()));self.w.after(30,beat)
        self.w.after(30,beat)
        self.assertEqual(waiting.run(self.w,'Working.',lambda:(time.sleep(0.9),7)[1]),7)
        self.assertGreater(len(beats),5);self.assertEqual(max(beats),1);self.assertEqual(self.boxes(),[])
        def fail():time.sleep(0.4);raise ValueError('kept')
        with self.assertRaisesRegex(ValueError,'kept'):waiting.run(self.w,'Working.',fail)
        self.assertEqual(self.boxes(),[])
    def test_automatic_cleanup_stays_out_of_the_worker(self):
        self.assertTrue(gc.isenabled());self.assertFalse(waiting.run(self.w,'x',gc.isenabled));self.assertTrue(gc.isenabled())
        def fail():raise ValueError('kept')
        with self.assertRaises(ValueError):waiting.run(self.w,'x',fail)
        self.assertTrue(gc.isenabled())
    def test_quick_step_opens_no_window(self):
        with mock.patch.object(waiting,'_wait') as wait:self.assertEqual(waiting.run(self.w,'x',lambda:3),3)
        wait.assert_not_called()
    def test_close_is_ignored_during_a_step_and_restored(self):
        closed=[];self.w.protocol('WM_DELETE_WINDOW',lambda:closed.append(1));before=self.w.protocol('WM_DELETE_WINDOW')
        press=lambda:self.w.tk.call(self.w.protocol('WM_DELETE_WINDOW'))
        self.w.after(400,press)
        waiting.run(self.w,'x',lambda:time.sleep(0.8));self.assertEqual(closed,[])
        self.assertEqual(self.w.protocol('WM_DELETE_WINDOW'),before);press();self.assertEqual(closed,[1])
    def test_app_closed_anyway_still_finishes_the_step(self):
        self.w.after(350,self.w.destroy);done=[]
        self.assertEqual(waiting.run(self.w,'x',lambda:(time.sleep(0.8),done.append(1),5)[2]),5);self.assertEqual(done,[1])
    def test_questions_run_on_the_window_thread(self):
        main_thread=threading.get_ident()
        def step():
            time.sleep(0.4);return waiting.on_screen(lambda n:(n,threading.get_ident()),4)
        self.assertEqual(waiting.run(self.w,'x',step),(4,main_thread))
        self.assertEqual(waiting.on_screen(lambda n:n+1,1),2)
        self.assertEqual(waiting.run(self.w,'x',lambda:waiting.on_screen(lambda:9)),9)
    def test_cancelled_sign_in_is_not_saved(self):
        saved=[];proceed=threading.Event();ended=threading.Event()
        class Store:
            def read(self,_):return None
            def guard(self):pass
            def write(self,*a,**k):saved.append(a)
        class Mail:
            def __enter__(self):return self
            def __exit__(self,*_):return False
        def work(stopped):
            try:
                with mock.patch('privacy_guardian.oauth_sessions.interactive_credentials',lambda *a,**k:(proceed.wait(10),mock.Mock(token='t'))[1]),\
                     mock.patch('privacy_guardian.oauth_sessions.google_data',lambda c:{}),mock.patch('privacy_guardian.oauth_sessions.connect',lambda *a:Mail()):
                    return enroll(Store(),'gmail','me@example.invalid','x',confirmed=True,stopped=stopped)
            finally:ended.set()
        def press():
            stack=self.boxes()
            while stack:
                w=stack.pop();stack+=w.winfo_children()
                if w.winfo_class()=='TButton':w.invoke()
        self.w.after(600,press);start=time.monotonic()
        with self.assertRaises(waiting.Cancelled):waiting.sign_in(self.w,work)
        self.assertLess(time.monotonic()-start,5)
        proceed.set();self.assertTrue(ended.wait(5));self.assertEqual(saved,[])
        self.assertEqual(waiting.sign_in(self.w,work)['connected'],True);self.assertEqual(len(saved),1)

class AppTest(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup);self.root=Path(self.t.name)
        gc.collect()  # Free earlier tests' closed windows here, not on a waiting step's thread.
        try:self.w=tk.Tk()
        except tk.TclError as e:self.skipTest(str(e))
        self.w.withdraw();self.addCleanup(self.w.destroy);self.app=App(self.w,DesktopCore(self.root))
    def test_password_check_does_not_freeze_the_window(self):
        beats=[]
        def beat():beats.append(1);self.w.after(30,beat)
        self.w.after(30,beat);self.app.ask_secret=lambda *a,**k:'fictional'
        with mock.patch('privacy_guardian.breach.assess',lambda *a,**k:(time.sleep(0.9),{'status':'none'})[1]),mock.patch.object(messagebox,'askyesno',return_value=True),mock.patch.object(messagebox,'showinfo') as info:
            self.app.check_password_breach()
        info.assert_called_once();self.assertGreater(len(beats),5)
    def test_research_visit_while_paused_says_so(self):
        from tkinter import ttk
        from privacy_guardian import procedure_research_ui
        core=self.app.core;core.set_paused(True,confirmed=True)
        def walk(w):
            yield w
            for c in w.winfo_children():yield from walk(c)
        def press():
            d=[c for c in self.w.winfo_children() if isinstance(c,tk.Toplevel)][-1]
            try:next(b for b in walk(d) if isinstance(b,ttk.Button) and b.cget('text')=='Open broker homepage').invoke()
            finally:d.destroy()
        self.w.after(50,press)  # The window waits until it is closed.
        with mock.patch.object(messagebox,'askyesno',return_value=True),mock.patch.object(messagebox,'showerror') as error:
            procedure_research_ui.show(self.w,core.root,core.registry,core.registry.list()[0].id)
        self.assertIn('paused',error.call_args.args[1])
    def test_failed_reminder_check_is_shown_and_tried_again(self):
        self.w.after_cancel(self.app._poll_id)
        with mock.patch.object(self.app.core,'due',side_effect=sqlite3.OperationalError('database is locked')):self.app.poll()
        self.assertIn('could not be refreshed',self.app.notice.get());self.assertIn(self.app._poll_id,self.w.tk.call('after','info'))
        self.w.after_cancel(self.app._poll_id);self.app.poll();self.assertNotIn('could not',self.app.notice.get())
    def test_stopped_step_says_what_to_do(self):
        self.app.core.vaultfile.write_bytes(b'x');self.app.open_desktop_vault=lambda:object()
        def fail(e):
            def step(v):raise e
            with mock.patch.object(messagebox,'showerror') as error:self.app.with_vault(step)
            return error.call_args.args[1]
        self.assertIn('No mailbox is connected yet',fail(ValueError('No enrolled mailbox')))
        text=fail(ValueError('private detail'));self.assertNotIn('private detail',text);self.assertIn('Refresh the list',text)

class ErrorHelpTest(unittest.TestCase):
    def test_unexpected_error_is_reported_once_without_its_text(self):
        window=mock.Mock();error_help.report_problems(window)
        try:raise KeyError('private detail')
        except KeyError as e:problem=e
        with mock.patch.object(messagebox,'showerror') as box:
            for _ in range(2):window.report_callback_exception(KeyError,problem,problem.__traceback__)
            window.report_callback_exception(tk.TclError,tk.TclError('invalid command name ".!x"'),problem.__traceback__)
        box.assert_called_once();self.assertIn('KeyError at',box.call_args.args[1]);self.assertNotIn('private',box.call_args.args[1])
    def test_known_reasons(self):
        self.assertIn('daily run',error_help.explain(sqlite3.OperationalError('database is locked')))
        self.assertIn('internet',error_help.explain(TimeoutError()))
        self.assertIsNone(error_help.explain(ValueError('anything else')));self.assertIsNone(error_help.explain(KeyError('No enrolled mailbox')))
    def test_stopped_step_says_why_when_it_is_known(self):
        from cryptography.exceptions import InvalidTag
        because=error_help.because
        self.assertIn('paused',because(ValueError('External operations are paused'),'Visit rejected.'))
        self.assertIn('same as the old one',because(ValueError('Choose a different passphrase'),'Change rejected.'))
        self.assertIn('passphrase is not right',because(InvalidTag(),'Change rejected.',passphrase=True))
        self.assertEqual(because(InvalidTag(),'Visit rejected.'),'Visit rejected.')
        self.assertEqual(because(ValueError('private detail'),'Visit rejected.'),'Visit rejected.')
    def test_every_reason_still_exists_in_the_code(self):
        code=''.join(p.read_text(encoding='utf-8') for p in Path(error_help.__file__).parent.glob('*.py') if p.name!='error_help.py')
        for reason in error_help.REASONS:self.assertIn("'"+reason+"'",code)
    def test_damaged_file_at_start_is_named(self):
        with tempfile.TemporaryDirectory() as t:
            DesktopCore(t);(Path(t)/'operations.db').write_bytes(b'\x00broken'*300);damaged=(Path(t)/'operations.db').read_bytes()
            window=mock.Mock()
            with mock.patch('sys.argv',['centurion','--root',t]),mock.patch('privacy_guardian.desktop.tk.Tk',return_value=window),mock.patch('privacy_guardian.desktop_layout.sharp_text'),\
                 mock.patch.object(messagebox,'askyesno',return_value=False) as box,mock.patch.object(messagebox,'showerror'),mock.patch('privacy_guardian.restore_ui.run') as restore,self.assertRaises(SystemExit) as end:main()
            self.assertEqual(end.exception.code,1);self.assertIn('operations.db',box.call_args.args[1]);window.mainloop.assert_not_called();restore.assert_not_called()
            self.assertEqual((Path(t)/'operations.db').read_bytes(),damaged)

if __name__=='__main__':unittest.main()
