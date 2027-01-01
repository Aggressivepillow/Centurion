"""Shared window sizing, wrapping and plain-language values. Fictional data only; needs a Tk display."""
import subprocess
import sys
import tempfile
import time
import tkinter as tk
import unittest
from pathlib import Path
from datetime import datetime,timezone
from tkinter import ttk
from unittest import mock
from privacy_guardian import desktop,desktop_layout as layout,profile_progress
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.desktop_theme import flow_rows

# Times are shown in the PC's own time zone.
LOCAL=datetime(2026,12,22,11,24,tzinfo=timezone.utc).astimezone().strftime('%Y-%m-%d %H:%M')

class WordTests(unittest.TestCase):
    def test_codes_become_words_and_text_is_kept(self):
        self.assertEqual(layout.words('observed_present'),'Observed present')
        self.assertEqual(layout.words('reserved'),'Send not confirmed')
        self.assertEqual(layout.words('self'),'Own profile')
        self.assertEqual(layout.words('2026-12-22'),'2026-12-22')
        self.assertEqual(layout.words(''),'')

    def test_stored_times_show_in_local_time_without_seconds(self):
        self.assertEqual(layout.when('2026-12-22T11:24:05.123456+00:00'),LOCAL)
        self.assertEqual(layout.when('2026-12-22T11:24:05-05:00'),'2026-12-22T11:24:05-05:00')
        self.assertEqual(layout.when(4),4)

    def test_results_are_lines_not_json(self):
        text=layout.readable({'mail_state':'delivery_uncertain','counts':{'due':2},'empty':[],'paused':False,'steps':[{'step':'one','done':True}]})
        self.assertEqual(text,'Mail state: Delivery uncertain\nCounts:\n    Due: 2\nEmpty: none\nPaused: No\nSteps:\n    Step: one, Done: Yes')

ESCAPE_CHECK="""
import tkinter as tk
from tkinter import ttk
from privacy_guardian import desktop_layout as layout
def same(a,b):
    if a!=b:raise SystemExit(f'{a!r} is not {b!r}')
def settle():
    for _ in range(4):w.update_idletasks();w.update()
w=tk.Tk();layout.install(w);errors=[];w.report_callback_exception=lambda *a:errors.append(a[1])
for own in (False,True):
    closed=[];d=tk.Toplevel(w);d.title('Some list \u2014 local only')
    if own:ttk.Label(d,text='Its own heading',font=('Segoe UI',15,'bold')).pack()
    entry=ttk.Entry(d);entry.pack()
    ttk.Button(d,text='Close',command=lambda:(closed.append(1),d.destroy())).pack();settle()
    same([x.cget('text') for x in d.pack_slaves() if isinstance(x,ttk.Label)],['Its own heading'] if own else ['Some list'])
    entry.focus_force();w.update();entry.event_generate('<Escape>');w.update()
    same((closed,d.winfo_exists()),([1],0))
# Without a Close or Cancel button, for example with unsaved edits, the key does nothing.
d=tk.Toplevel(w);ttk.Button(d,text='Close / cancel',command=d.destroy).pack();settle()
d.focus_force();w.update();d.event_generate('<Escape>');w.update();same((d.winfo_exists(),errors),(1,[]))
print('checked')
"""

class WindowTests(unittest.TestCase):
    def setUp(self):
        try:self.w=tk.Tk()
        except tk.TclError as error:raise unittest.SkipTest('No Tk display available: '+str(error))
        self.addCleanup(self.w.destroy)

    def settle(self):
        for _ in range(4):self.w.update_idletasks();self.w.update()

    def test_choice_shows_labels_and_keeps_codes(self):
        code=tk.StringVar(self.w,value='explicit_absence')
        box=layout.Choice(self.w,code,('explicit_absence','inconclusive'))
        self.assertEqual((box.get(),box['values']),('Explicit absence',('Explicit absence','Inconclusive')))
        box.set('Inconclusive');self.assertEqual(code.get(),'inconclusive')
        code.set('explicit_absence');self.assertEqual(box.get(),'Explicit absence')
        box.destroy();code.set('inconclusive')

    def test_table_formats_states_but_not_names(self):
        table=layout.Table(self.w,columns=('Legal name','State','Due UTC'))
        row=table.insert('','end',values=('sample_name','observed_present','2026-12-22T11:24:00+00:00'))
        self.assertEqual(table.item(row,'values'),('sample_name','Observed present',LOCAL))

    def test_heading_sorts_rows_and_a_refresh_keeps_the_order(self):
        table=layout.Table(self.w,columns=('Name','Count','Check again'),show='headings')
        for c in table['columns']:table.heading(c,text=c)
        def fill():
            table.delete(*table.get_children())
            for name,n,at in (('b','10','2026-12-22T11:24:00+00:00'),('C','9','—'),('a','2','2026-11-02T11:24:00+00:00')):table.insert('','end',iid=name,values=(name,n,at))
        fill();self.assertEqual(table.set('b','Check again'),LOCAL[:10])
        table.sort('Count');self.assertEqual(table.get_children(),('a','C','b'))
        table.sort('Count');self.assertEqual((table.get_children(),table.heading('Count','text')),(('b','C','a'),'Count ▼'))
        table.sort('Name');fill();self.w.update();self.assertEqual(table.get_children(),('a','b','C'))
        # A row without a date stays last in both directions.
        for order in (('a','b','C'),('b','a','C')):table.sort('Check again');self.assertEqual(table.get_children(),order)
        fill();table.destroy();self.w.update()

    def test_window_gets_a_heading_and_escape_presses_close(self):
        # Tk 8.6 can crash in focus -force once an earlier root was destroyed in the same process, so this runs in a new one.
        result=subprocess.run([sys.executable,'-c',ESCAPE_CHECK],capture_output=True,text=True,timeout=60,cwd=Path(__file__).resolve().parents[1])
        self.assertEqual((result.returncode,result.stdout.split()),(0,['checked']),result.stderr)

    def test_empty_choice_cannot_be_opened(self):
        box=layout.Choice(self.w,tk.StringVar(self.w));self.assertEqual(str(box.cget('state')),'disabled')
        box.set_values(('present',));self.assertEqual(str(box.cget('state')),'readonly')

    def test_internal_codes_are_left_out_of_details(self):
        self.assertEqual(layout.without_codes({'broker_id':'x','state':'open','requests':[{'id':'y','state':'sent'}]}),{'state':'open','requests':[{'state':'sent'}]})

    def test_empty_table_says_so_until_it_has_rows(self):
        table=layout.Table(self.w,'No replies yet.',columns=('a',),show='headings');table.heading('a',text='A');table.pack()
        self.w.update();self.assertEqual((table.note.winfo_manager(),str(table.heading('a','anchor'))),('place','w'))
        table.insert('','end',values=('x',));self.w.update();self.assertEqual(table.note.winfo_manager(),'')
        table.delete(*table.get_children());table.say('Up to date.');self.w.update()
        self.assertEqual((table.note.winfo_manager(),table.note.cget('text')),('place','Up to date.'))
    def test_scroll_bar_shows_only_when_needed(self):
        self.w.geometry('300x200');box=ttk.Frame(self.w);box.pack(fill='both',expand=True)
        table=layout.Table(box,columns=('a',),show='headings');bar=ttk.Scrollbar(box,command=table.yview)
        table.pack(side='left',fill='both',expand=True);layout.hide_when_full(table,bar)
        self.w.update();self.assertEqual(bar.winfo_manager(),'')
        for n in range(80):table.insert('','end',values=(n,))
        self.w.update();self.assertEqual(bar.winfo_manager(),'pack')
        table.delete(*table.get_children());self.w.update();self.assertEqual(bar.winfo_manager(),'')
    def test_first_button_of_a_main_row_is_highlighted(self):
        row=ttk.Frame(self.w);layout.button_row(row,[('Go',lambda:None),('Other',lambda:None)],main=True)
        self.assertEqual([str(b.cget('style')) for b in row.winfo_children()[0].winfo_children()],['Primary.TButton','TButton'])
    def test_centered_row_stays_on_one_line_and_narrow_row_wraps(self):
        self.w.geometry('700x300')
        centered=ttk.Frame(self.w);centered.pack()
        wide=ttk.Frame(self.w);wide.pack(fill='x')
        pair=[ttk.Button(centered,text=t) for t in ('Save','Cancel')]
        many=[ttk.Button(wide,text='Button number %d'%n) for n in range(6)]
        for b in pair+many:b.pack(side='left',padx=3)
        end=ttk.Button(wide,text='Close');end.pack(side='right')
        flow_rows(self.w);self.settle()
        self.assertEqual(pair[0].winfo_y(),pair[1].winfo_y())
        self.w.geometry('330x400');self.settle()
        self.assertGreater(len({b.winfo_y() for b in many}),1)
        self.assertAlmostEqual(end.winfo_x()+end.winfo_width(),wide.winfo_width(),delta=2)
        for b in many+[end]:self.assertLessEqual(b.winfo_y()+b.winfo_height(),wide.winfo_height())

    def dialog(self,screen,scale):
        layout.install(self.w);self.w.tk.call('tk','scaling',scale*96/72)
        with mock.patch.object(layout,'usable',return_value=screen):
            d=tk.Toplevel(self.w);d.geometry('1000x600')
            ttk.Label(d,text='A long explanation. '*20,wraplength=900).pack()
            body=ttk.Frame(d);body.pack(fill='both',expand=True)
            table=layout.Table(body,columns=('A','B','C'),show='headings',height=20)
            for c in 'ABC':table.column(c,width=320)
            table.pack(side='left',fill='both',expand=True)
            bar=ttk.Scrollbar(body,command=table.yview);bar.pack(side='right',fill='y')
            row=ttk.Frame(d);row.pack(fill='x')
            close=ttk.Button(row,text='Close');close.pack(side='right')
            self.settle()
        return d,table,bar,close

    def test_dialog_keeps_buttons_scroll_bar_and_columns_inside(self):
        for screen,scale in (((1600,1000),1),((1600,1000),1.75),((900,420),1),((900,420),1.5)):
            with self.subTest(screen=screen,scale=scale):
                d,table,bar,close=self.dialog(screen,scale)
                self.assertLessEqual(d.winfo_width(),screen[0]);self.assertLessEqual(d.winfo_height(),screen[1])
                self.assertTrue(close.winfo_viewable() and bar.winfo_viewable())
                self.assertGreaterEqual(close.winfo_height(),close.winfo_reqheight())
                self.assertLessEqual(close.winfo_rooty()+close.winfo_height(),d.winfo_rooty()+d.winfo_height())
                self.assertLessEqual(sum(table.column(c,'width') for c in 'ABC'),table.winfo_width())
                d.destroy()

    def test_window_that_grows_later_keeps_its_designed_height(self):
        heights=[]
        for keep in (False,True):
            d=tk.Toplevel(self.w);d.keep_height=keep;d.geometry('500x400');ttk.Label(d,text='One line').pack();self.w.update()
            d._fitted=False;layout.fit(d);self.w.update();heights.append(d.winfo_height());d.destroy()
        self.assertLess(heights[0],200);self.assertGreaterEqual(heights[1],400)
    def test_main_window_never_exceeds_the_display(self):
        with mock.patch.object(layout,'usable',return_value=(800,500)):layout.main_window(self.w)
        self.settle();self.assertEqual((self.w.winfo_width(),self.w.winfo_height()),(800,500))

    def test_activity_chart_fits_its_canvas(self):
        data={'labels':['01-01']*6,'buckets':[[1,0,2,0]]*6}
        for scale in (1,1.75):
            self.w.tk.call('tk','scaling',scale*96/72)
            canvas=tk.Canvas(self.w,width=700*scale,height=208*scale);canvas.pack();self.settle()
            profile_progress.draw(canvas,data);box=canvas.bbox('all')
            self.assertLessEqual(box[2],canvas.winfo_width());self.assertLessEqual(box[3],canvas.winfo_height())
            canvas.destroy()

class SimplePageTests(unittest.TestCase):
    def setUp(self):
        try:self.w=tk.Tk()
        except tk.TclError as error:raise unittest.SkipTest('No Tk display available: '+str(error))
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.addCleanup(self.w.destroy)
        self.app=desktop.App(self.w,DesktopCore(tmp.name));self.w.geometry('1000x620');self.settle()

    def settle(self):
        for _ in range(4):self.w.update_idletasks();self.w.update()

    def test_removal_tracker_search_and_started_only(self):
        app=self.app;total=len(app.rt.get_children());name=app.procedure_rows['zoominfo-assisted']['broker']
        app.request_query.set(name.lower());app.show_requests()
        self.assertIn('zoominfo-assisted',app.rt.get_children());self.assertLess(len(app.rt.get_children()),total)
        app.request_query.set('no such company');app.show_requests();self.assertEqual(app.request_count.get(),f'0 of {total} companies')
        app.request_query.set('');app.only_started.set(True);app.show_requests();self.assertEqual(app.rt.get_children(),())
        app.core.operations.start('zoominfo-assisted');app.refresh_requests();self.assertEqual(app.rt.get_children(),('zoominfo-assisted',))
        # Another window that jumps to a company must always find it here.
        app.show_all_requests();self.assertEqual(len(app.rt.get_children()),total)

    def test_lists_follow_what_is_typed(self):
        self.app.query.set('spokeo')
        for _ in range(40):
            self.w.update();time.sleep(.02)
            if len(self.app.bt.get_children())<50:break
        self.assertTrue(0<len(self.app.bt.get_children())<50)

    def test_everyday_pages_first_and_others_on_request(self):
        shown=lambda:{k for k,b in self.app.nav_buttons.items() if b.winfo_manager()}
        self.assertEqual(shown(),set(desktop.EVERYDAY))
        self.app.navigate('reports');self.settle()
        self.assertEqual(shown(),set(self.app.pages))
        self.app.toggle_pages();self.assertEqual(shown(),set(desktop.EVERYDAY))
        self.app.toggle_pages();self.app.navigate('planning');self.settle();self.assertEqual(shown(),set(desktop.EVERYDAY))

    def test_more_tools_open_inside_the_scrolled_page(self):
        self.assertTrue(self.app.more_tools)
        for key,more in self.app.more_tools:
            with self.subTest(page=key):
                self.app.navigate(key);self.settle();self.assertFalse(more.winfo_ismapped())
                # Home keeps the profile tools tucked away until they are asked for.
                if key=='profiles' and more is not self.app.overview.more:self.app.overview.details.invoke();self.settle()
                more.button.invoke();self.settle()
                page=self.app.pages[key][0]
                for child in page.winfo_children():
                    if child.winfo_manager():self.assertTrue(child.winfo_ismapped(),str(child))
                for tool in more.tools:self.assertTrue(tool.winfo_viewable(),tool.cget('text'))
                more.button.invoke();self.settle();self.assertFalse(more.winfo_ismapped())

    def test_jump_finds_tucked_tools(self):
        from privacy_guardian.quick_navigation import picker
        picker(self.app);dialog=[x for x in self.w.winfo_children() if isinstance(x,tk.Toplevel)][0]
        names=[x for f in dialog.winfo_children() for t in f.winfo_children() if isinstance(t,ttk.Treeview) for x in t.get_children()]
        dialog.destroy()
        for _,more in self.app.more_tools:
            for tool in more.tools:self.assertIn(tool.cget('text'),names)

class MessageTests(unittest.TestCase):
    def setUp(self):
        try:self.w=tk.Tk()
        except tk.TclError as error:raise unittest.SkipTest('No Tk display available: '+str(error))
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.addCleanup(self.w.destroy)
        self.core=DesktopCore(tmp.name);self.app=desktop.App(self.w,self.core)

    def test_nothing_selected_is_explained(self):
        with mock.patch.object(desktop.messagebox,'showinfo') as info:self.assertIsNone(self.app.chosen(self.app.pt,'a profile'))
        self.assertEqual(info.call_args.args,('Nothing selected','Select a profile in the table first.'))

    def test_vault_problems_have_different_messages(self):
        action=mock.Mock()
        for answer in (False,True):
            with mock.patch.object(desktop.messagebox,'askyesno',return_value=answer) as ask,mock.patch.object(self.app,'show_first_run') as setup:self.app.with_vault(action)
            self.assertEqual(ask.call_args.args[0],'Set up Centurion first');self.assertEqual(setup.called,answer);action.assert_not_called()
        vault=self.core.initialize_vault('synthetic-message-passphrase')
        with mock.patch.object(desktop.messagebox,'showerror') as error:
            with mock.patch.object(self.app,'open_desktop_vault',side_effect=ValueError('private detail')):self.app.with_vault(action)
            self.assertEqual(error.call_args.args[0],'Vault locked')
            action.side_effect=ValueError('private detail')
            with mock.patch.object(self.app,'open_desktop_vault',return_value=vault):self.app.with_vault(action)
        self.assertEqual(error.call_args.args[0],'Not completed')
        self.assertNotIn('private detail',str(error.call_args_list))

    def test_the_only_profile_is_used_without_a_second_passphrase(self):
        vault=self.core.initialize_vault('synthetic-message-passphrase');seen=[]
        def tool():
            profile=self.app.selected(self.app.pt)
            if not profile:return self.app.with_my_profile('Tool',tool)
            self.app.with_vault(lambda v:seen.append((v,profile)))
        with mock.patch.object(self.app,'open_desktop_vault',return_value=vault) as unlock,mock.patch.object(desktop.messagebox,'showinfo') as info:
            tool();self.assertEqual(seen,[]);self.assertIn('Add your own profile',info.call_args.args[1])
            mine=vault.put({'legal_name':'Fictional Owner'},'self');unlock.reset_mock()
            tool();self.assertEqual(seen,[(vault,mine)]);unlock.assert_called_once_with()
            self.assertIsNone(self.app.unlocked);tool();self.assertEqual(unlock.call_count,2)
            # Two profiles stay the owner's choice.
            self.app.pt.selection_set(());vault.put({'legal_name':'Fictional Second'},'self')
            tool();self.assertEqual(len(seen),2);self.assertIn('Choose your own profile',info.call_args.args[1])

if __name__=='__main__':unittest.main()
