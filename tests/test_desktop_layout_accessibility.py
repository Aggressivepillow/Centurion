"""Automated layout and keyboard checks for the desktop pages (owner checks E10/Q02).

Needs a Tk display (a Windows desktop, or Xvfb on Linux) and skips otherwise. For every
navigation page at several display scalings it asserts that text controls
are not clipped (allocated size at least their requested size) and that Tab traversal
reaches every focusable control. Synthetic temporary vault only; no network.

These checks do not judge appearance. Owners should still look at the application once.
"""
import tempfile
import tkinter as tk
import unittest
from tkinter import ttk
from privacy_guardian import desktop
from privacy_guardian.desktop import App
from privacy_guardian.desktop_core import DesktopCore

TEXT_CONTROLS=(ttk.Button,ttk.Checkbutton,ttk.Radiobutton,ttk.Label,ttk.Entry,ttk.Combobox,tk.Button,tk.Label)
FOCUSABLE=(ttk.Button,ttk.Checkbutton,ttk.Radiobutton,ttk.Entry,ttk.Combobox,ttk.Treeview,ttk.Notebook,tk.Button,tk.Entry,tk.Text,tk.Listbox)
# Allowed rounding slack in pixels for geometry managers and borders.
SLACK=2

def walk(widget):
    for child in widget.winfo_children():
        yield child
        yield from walk(child)

def viewable(widget):
    # Mapped controls only; zero-size controls still count, so squeezed-out widgets are reported.
    try:return bool(widget.winfo_ismapped()) and bool(widget.winfo_viewable())
    except tk.TclError:return False

def managed(widget):
    try:return bool(widget.winfo_manager())
    except tk.TclError:return False

def disabled(widget):
    try:return str(widget.cget('state'))=='disabled'
    except (tk.TclError,AttributeError):return False

def text_of(widget):
    try:return str(widget.cget('text'))
    except (tk.TclError,AttributeError):return ''

class LayoutAccessibilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.window=tk.Tk()
        except tk.TclError as error:
            raise unittest.SkipTest('No Tk display available: '+str(error))
        cls.tmp=tempfile.TemporaryDirectory()
        cls.core=DesktopCore(cls.tmp.name)
        cls.app=App(cls.window,cls.core)
        cls.window.update()

    @classmethod
    def tearDownClass(cls):
        try:cls.window.destroy()
        except tk.TclError:pass
        cls.tmp.cleanup()

    def settle(self):
        # Wrapped rows and the scrolled page settle over a few geometry passes.
        for _ in range(4):self.window.update_idletasks();self.window.update()

    def each_page(self):
        original=self.window.tk.call('tk','scaling')
        try:
            for geometry,scaling in (('1250x800',1.0),('1250x800',1.25),('1250x800',1.5),('1000x620',1.0),('1000x620',1.5)):
                self.window.geometry(geometry)
                # Windows reports 96 dpi as scaling 1.333 (72/96*... ) so these approximate 100/125/150%.
                self.window.tk.call('tk','scaling',scaling*1.3333)
                self.settle()
                for key in self.app.pages:
                    self.app.navigate(key);self.settle()
                    yield geometry+'@'+str(scaling),key
        finally:
            self.window.geometry('1250x800')
            self.window.tk.call('tk','scaling',original)
            self.settle()

    def test_text_controls_are_not_clipped(self):
        problems=[]
        for scaling,key in self.each_page():
            page=self.app.pages[key][0]
            for widget in walk(page):
                if isinstance(widget,TEXT_CONTROLS) and managed(widget) and widget.winfo_ismapped()==0 and widget.master.winfo_ismapped():
                    problems.append('%s/%s %s %r not shown (no space)'%(scaling,key,widget.winfo_class(),text_of(widget)[:30]))
                    continue
                if not isinstance(widget,TEXT_CONTROLS) or not viewable(widget) or not text_of(widget).strip() and not isinstance(widget,(ttk.Entry,ttk.Combobox)):
                    continue
                short_w=widget.winfo_reqwidth()-widget.winfo_width()
                short_h=widget.winfo_reqheight()-widget.winfo_height()
                if short_w>SLACK or short_h>SLACK:
                    problems.append('%s/%s %s %r short by %dx%d px'%(scaling,key,widget.winfo_class(),text_of(widget)[:30],max(short_w,0),max(short_h,0)))
        self.assertEqual(problems,[],'Clipped controls:\n'+'\n'.join(problems[:40]))

    def test_update_is_in_view_on_every_page(self):
        button=self.app.update_button
        for where,key in self.each_page():
            for b in button.master.winfo_children():
                left=b.winfo_rootx()-self.window.winfo_rootx()
                self.assertTrue(b.winfo_viewable() and b.winfo_width()>=b.winfo_reqwidth()-SLACK and left>=0 and left+b.winfo_width()<=self.window.winfo_width(),(where,key,text_of(b)))
            self.assertLess(button.winfo_rooty()-self.window.winfo_rooty(),self.window.winfo_height()//4)

    def test_tab_traversal_reaches_every_focusable_control(self):
        problems=[]
        for scaling,key in self.each_page():
            if not scaling.endswith('@1.0'):continue
            page=self.app.pages[key][0]
            targets=[w for w in walk(page) if isinstance(w,FOCUSABLE) and viewable(w) and not disabled(w) and str(w.cget('takefocus')) not in ('0',)]
            if not targets:continue
            reached=set()
            current=targets[0];current.focus_force();self.settle()
            for _ in range(len(targets)*4+50):
                nxt=current.tk_focusNext()
                if nxt is None:break
                reached.add(str(nxt))
                current=nxt
            missing=[str(w) for w in targets if str(w) not in reached]
            if missing:problems.append('%s: %d of %d focusable controls unreachable, e.g. %s'%(key,len(missing),len(targets),missing[0]))
        self.assertEqual(problems,[],'\n'.join(problems[:40]))

    def test_every_page_has_a_focusable_control_or_is_informational(self):
        # Guards against a page that renders nothing keyboard-operable at all.
        empty=[]
        for key in self.app.pages:
            self.app.navigate(key);self.settle()
            page=self.app.pages[key][0]
            if not any(isinstance(w,FOCUSABLE) and viewable(w) for w in walk(page)):empty.append(key)
        self.assertEqual(empty,[],'Pages without a keyboard-operable control: %s'%empty)

    def test_profile_editor_dialog_layout_and_keyboard(self):
        """Open the real full profile editor on a fictional profile and check E10 properties."""
        secret='synthetic-layout-test-passphrase'
        with tempfile.TemporaryDirectory(prefix='pg-layout-') as tmp:
            core=DesktopCore(tmp+'/active');vault=core.initialize_vault(secret)
            pid=vault.put({'legal_name':'Fictional Layout Subject','emails':['a@example.invalid','b@example.invalid'],'phones':'5555550100','websites':['https://example.invalid']},'self')
            core.set_paused(True,confirmed=True)
            app=App(self.window,core);app.render_profiles(vault);app.pt.selection_set(pid);self.settle()
            findings=[];ran=[]
            original=(desktop.messagebox.askyesno,app.ask_secret)
            desktop.messagebox.askyesno=lambda *a,**kw:True
            app.ask_secret=lambda prompt:secret
            def drive():
                dialogs=[w for w in self.window.winfo_children() if isinstance(w,tk.Toplevel) and w.title()=='View / Edit Profile — local only']
                try:
                    if len(dialogs)!=1:findings.append('editor dialog did not open');return
                    dialog=dialogs[0];dialog.update_idletasks();dialog.update()
                    for widget in walk(dialog):
                        if isinstance(widget,TEXT_CONTROLS) and viewable(widget) and (text_of(widget).strip() or isinstance(widget,(ttk.Entry,ttk.Combobox))):
                            if widget.winfo_reqwidth()-widget.winfo_width()>SLACK or widget.winfo_reqheight()-widget.winfo_height()>SLACK:
                                findings.append('clipped %s %r'%(widget.winfo_class(),text_of(widget)[:30]))
                    labels={text_of(w) for w in walk(dialog) if isinstance(w,ttk.Button)}
                    for needed in ('Show selected','Add entry','Edit selected','Remove selected','Save changes','Close / cancel'):
                        if needed not in labels:findings.append('missing button '+needed)
                    targets=[w for w in walk(dialog) if isinstance(w,FOCUSABLE) and viewable(w) and not disabled(w)]
                    reached=set();current=targets[0];current.focus_force();dialog.update()
                    for _ in range(len(targets)*4+50):
                        nxt=current.tk_focusNext()
                        if nxt is None:break
                        reached.add(str(nxt));current=nxt
                    findings.extend('unreachable by Tab: %s'%w for w in targets if str(w) not in reached)
                    ran.append(True)
                finally:
                    for w in dialogs:
                        if w.winfo_exists():w.destroy()
            callback=self.window.after(0,drive)
            try:
                buttons=[w for w in walk(app.profiles) if isinstance(w,ttk.Button) and text_of(w)=='View / Edit Profile']
                self.assertEqual(len(buttons),1);buttons[0].invoke()
            finally:
                try:self.window.after_cancel(callback)
                except tk.TclError:pass
                desktop.messagebox.askyesno,app.ask_secret=original
                for w in self.window.winfo_children():
                    if isinstance(w,tk.Toplevel):w.destroy()
            self.assertTrue(ran,'editor checks did not run')
            self.assertEqual(findings,[],'\n'.join(findings))

if __name__=='__main__':
    unittest.main()
