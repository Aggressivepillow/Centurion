"""Automated owner acceptance checks Q01-Q10, E01-E11 and L01-L04 (docs/windows-test-quickstart.md).

Drives the real desktop App with real Tk widgets against a brand-new temporary fictional
vault. Only dialog prompts are answered programmatically (the same approach as the
packaged UI smoke tests). While it runs, every outbound socket connection and every browser
open is refused and counted, so a pass also shows the checks ran fully offline.

The results file holds check IDs, pass/fail/blocked and short non-sensitive notes only.
These checks measure behaviour, geometry, focus order and colour contrast. They cannot
judge whether the window looks right, so the owner should still glance at the app once.
"""
import json
import re
import socket
import webbrowser
from datetime import datetime,timezone
from pathlib import Path
from tempfile import TemporaryDirectory

CHECKS=(
    ('Q01','Launch: window opens, dark theme, readable contrast, no errors'),
    ('Q02','Navigation: every page opens in both themes, no clipped controls, Tab reaches every control'),
    ('Q03','First-run vault: fictional profile stored, external actions paused'),
    ('Q04','Reopen: wrong passphrase rejected, correct one unlocks'),
    ('Q05','Directory: broker research and manual route information available offline'),
    ('Q06','Review: local case/reminder recorded without contacting a provider'),
    ('E01','Masking: rows masked until Show selected; Hide or reselect remasks'),
    ('E02','All fields: one entry per field and a changed legal name, each its own row'),
    ('E03','Validation: bad email, impossible date, bad username and ninth email refused'),
    ('E04','Edit and remove: only the edited email and removed phone change'),
    ('E05','Cancel: staged edit discarded; cancel does not pause external actions'),
    ('E06','Declined save: answering No saves nothing'),
    ('E07','Save: changes saved and external actions paused'),
    ('E08','Reopen: edited values present after restart; wrong passphrase refused'),
    ('E09','Isolation: the second profile is unchanged'),
    ('E10','Keyboard and layout: editor controls reachable by Tab, not clipped, both themes'),
    ('E11','Backup after edit: encrypted backup verifies; inspection copy shows edited values'),
    ('Q07','Profile editor: all E checks pass'),
    ('Q08','Backup: encrypted backup, inspection-only recovery, existing folder not overwritten'),
    ('Q09','Pause: no external handoff or submission while paused'),
    ('L01','Brokers page shows at least 1,647 research candidates and no live integrations'),
    ('L02','Letter law: Texas shows TDPSA, 45 days and the Attorney General page; save is local'),
    ('L03','Letter law: Texas persists on reopen; switching to Generic letter saves'),
    ('L04','Letter preview with Texas cites 541.051 and contains only name and selected email'),
    ('Q10','Exit: app closes cleanly, reopens with the same explicit test root and remembers the theme'),
)
FORMAT='PG-OWNER-UI-CHECKS-1'
EDITOR='View / Edit Profile — local only'
SECRET='synthetic-owner-check-passphrase'
WRONG='synthetic-wrong-passphrase'

class CheckFailed(Exception):pass

def require(condition,message):
    if not condition:raise CheckFailed(message)

class Offline:
    """Refuse and count every outbound connection and browser open for the duration."""
    def __init__(self):self.attempts=[];self.opens=[]
    def __enter__(self):
        self.saved=(socket.socket.connect,socket.socket.connect_ex,socket.create_connection,socket.getaddrinfo,webbrowser.open,webbrowser.open_new,webbrowser.open_new_tab)
        attempts=self.attempts
        def refuse(*a,**kw):
            attempts.append(1);raise OSError('Network disabled during synthetic owner checks')
        socket.socket.connect=refuse;socket.socket.connect_ex=refuse
        socket.create_connection=refuse;socket.getaddrinfo=refuse
        def opened(url,*a,**kw):
            self.opens.append(1);return False
        webbrowser.open=webbrowser.open_new=webbrowser.open_new_tab=opened
        return self
    def __exit__(self,*exc):
        (socket.socket.connect,socket.socket.connect_ex,socket.create_connection,socket.getaddrinfo,webbrowser.open,webbrowser.open_new,webbrowser.open_new_tab)=self.saved
        return False

class Driver:
    """Answers dialog prompts from explicit queues and finds real widgets by label."""
    def __init__(self,desktop,window,app):
        self.d=desktop;self.w=window;self.app=app
        self.yes=[];self.strings=[];self.secrets=[];self.dirs=[]
        self.info=[];self.errors=[];self.unexpected=[];self.callback_errors=[]
        d=desktop
        self.saved=(d.messagebox.showinfo,d.messagebox.showerror,d.messagebox.askyesno,d.messagebox.askyesnocancel,d.simpledialog.askstring,d.filedialog.askdirectory,window.report_callback_exception)
        d.messagebox.showinfo=lambda *a,**kw:self.info.append(' '.join(str(x) for x in a))
        d.messagebox.showerror=lambda *a,**kw:self.errors.append(' '.join(str(x) for x in a))
        d.messagebox.askyesno=lambda *a,**kw:self._pop(self.yes,'confirmation',False,a)
        d.messagebox.askyesnocancel=lambda *a,**kw:self._pop(self.yes,'confirmation',None,a)
        d.simpledialog.askstring=lambda *a,**kw:self._pop(self.strings,'text prompt',None,a)
        d.filedialog.askdirectory=lambda *a,**kw:self._pop(self.dirs,'folder prompt','',a)
        window.report_callback_exception=lambda *args:self.callback_errors.append(repr(args[1])[:120])
        self.attach(app)
    def attach(self,app):
        self.app=app
        app.ask_secret=lambda prompt:self._pop(self.secrets,'passphrase prompt',None,(prompt,))
    def _pop(self,queue,kind,default,args):
        if queue:return queue.pop(0)
        self.unexpected.append(kind+': '+str(args[0])[:60]);return default
    def restore(self):
        d=self.d
        (d.messagebox.showinfo,d.messagebox.showerror,d.messagebox.askyesno,d.messagebox.askyesnocancel,d.simpledialog.askstring,d.filedialog.askdirectory,self.w.report_callback_exception)=self.saved
    def settle(self):
        for _ in range(3):self.w.update_idletasks();self.w.update()
    def clean(self,step):
        require(not self.callback_errors,step+': callback error '+(self.callback_errors[0] if self.callback_errors else ''))
        require(not self.unexpected,step+': unexpected '+(self.unexpected[0] if self.unexpected else ''))
        require(not (self.yes or self.strings or self.secrets or self.dirs),step+': not every prepared answer was used')
    def button(self,parent,label):
        from .ui_audit import walk
        matches=[w for w in walk(parent) if isinstance(w,self.d.ttk.Button) and w.cget('text')==label]
        require(len(matches)==1,'button '+label+' not found')
        return matches[0]
    def toplevel(self,title):
        found=[w for w in self.w.winfo_children() if isinstance(w,self.d.tk.Toplevel) and w.winfo_exists() and w.title()==title]
        return found[0] if len(found)==1 else None
    def close_toplevels(self):
        for w in self.w.winfo_children():
            if isinstance(w,self.d.tk.Toplevel) and w.winfo_exists():w.destroy()
    def modal(self,parent,label,title,action):
        """Click a button that opens a modal dialog and run action(dialog) inside its event loop."""
        failures=[];ran=[]
        def drive():
            dialog=self.toplevel(title)
            try:
                require(dialog is not None,'dialog '+title+' did not open')
                dialog.update_idletasks();dialog.update()
                action(dialog);ran.append(True)
            except Exception as exc:failures.append(exc)
            finally:
                if dialog is not None and dialog.winfo_exists():dialog.destroy()
        callback=self.w.after(0,drive)
        try:self.button(parent,label).invoke()
        finally:
            try:self.w.after_cancel(callback)
            except self.d.tk.TclError:pass
            self.close_toplevels()
        if failures:raise failures[0]
        require(ran,'dialog '+title+' did not run')

def _tree(desktop,dialog):
    from .ui_audit import walk
    trees=[w for w in walk(dialog) if isinstance(w,desktop.ttk.Treeview)]
    require(len(trees)==1,'one table expected')
    return trees[0]

def run(results_path=None):
    """Run every check and return the results dict; write it to results_path when given."""
    import tkinter as tk
    from . import __version__,desktop
    from .desktop import App
    from .desktop_core import DesktopCore
    from .desktop_theme import PALETTES
    from . import ui_audit,laws
    from .backup_set import verify_backup,recover_inspection
    results={cid:{'id':cid,'title':title,'status':'blocked','note':'Not reached'} for cid,title in CHECKS}
    state={}
    def check(cid,fn,needs=()):
        missing=[n for n in needs if results[n]['status']!='pass']
        if missing:
            results[cid].update(status='blocked',note='Needs '+', '.join(missing));return
        try:
            note=fn()
            results[cid].update(status='pass',note=note or 'Automated check passed')
        except Exception as exc:
            results[cid].update(status='fail',note=(str(exc) if isinstance(exc,CheckFailed) else type(exc).__name__+' raised')[:200])
    started=datetime.now(timezone.utc).isoformat(timespec='seconds')
    with Offline() as offline,TemporaryDirectory(prefix='pg-owner-checks-') as tmp:
        base=Path(tmp);root=base/'fictional-data'
        window=tk.Tk()
        core=DesktopCore(root)
        app=App(window,core)
        drv=Driver(desktop,window,app)
        try:
            def settle():drv.settle()
            settle()

            def q01():
                require(window.winfo_viewable(),'main window not shown')
                require(window.title().startswith('Privacy Guardian '+__version__),'unexpected window title')
                require(app.theme_mode=='dark' and app.active_page=='profiles','did not open in dark mode on Identity vault')
                low=ui_audit.low_contrast(PALETTES['dark'])+ui_audit.low_contrast(PALETTES['light'])
                require(not low,'low contrast: '+'; '.join(low[:3]))
                drv.clean('Q01')
                return 'Window shown in dark mode; all text colour pairs at least 4.5:1 in both themes'
            check('Q01',q01)

            def q02():
                problems=[]
                for mode in ('dark','light'):
                    if app.theme_mode!=mode:app.toggle_theme()
                    for geometry in ('1250x800','1000x620'):
                        window.geometry(geometry);settle()
                        for key in app.pages:
                            app.navigate(key);settle()
                            page=app.pages[key][0]
                            problems+=['%s %s %s: clipped %s'%(mode,geometry,key,p) for p in ui_audit.clipped(page)]
                            if geometry=='1250x800':
                                problems+=['%s %s: Tab misses %s'%(mode,key,p) for p in ui_audit.unreachable(page,settle)]
                if app.theme_mode!='dark':app.toggle_theme()
                window.geometry('1250x800');app.navigate('profiles');settle()
                require(not problems,'; '.join(problems[:3])+(' (+%d more)'%(len(problems)-3) if len(problems)>3 else ''))
                drv.clean('Q02')
                return '%d pages x 2 themes x 2 window sizes: nothing clipped, Tab reaches every control'%len(app.pages)
            check('Q02',q02)

            def q03():
                require(not core.is_paused(),'fresh root unexpectedly paused')
                def wizard(dialog):
                    drv.yes+=[True];drv.strings+=[SECRET,SECRET]
                    drv.button(dialog,'1. Initialize encrypted vault').invoke()
                    drv.strings+=[SECRET,'Test Example'];drv.yes+=[True]
                    drv.button(dialog,'2. Unlock / initial profile').invoke()
                drv.modal(app.profiles,'First-run setup','Private setup wizard',wizard)
                require(not drv.errors,'setup reported an error')
                v=core.unlock_vault(SECRET);ids=v.list_profiles()
                require(len(ids)==1 and v.get(ids[0])['authorization']=='self','fictional self profile not stored')
                require(core.is_paused(),'external actions not paused after setup')
                state['test']=ids[0]
                drv.yes+=[True];drv.secrets+=['Second Example','second@example.invalid','5555550199','',SECRET]
                drv.button(app.profiles,'Add profile').invoke()
                ids=v.list_profiles();require(len(ids)==2,'second fictional profile not stored')
                state['second']=next(i for i in ids if i!=state['test'])
                state['second_before']=v.get(state['second'])
                drv.clean('Q03')
                return 'Vault created through First-run setup; 2 fictional self profiles stored; external actions paused'
            check('Q03',q03)

            def q04():
                drv.secrets+=[WRONG]
                before=len(drv.errors)
                app.pt.delete(*app.pt.get_children())
                drv.button(app.profiles,'List IDs').invoke()
                require(len(drv.errors)==before+1 and not app.pt.get_children(),'wrong passphrase was not refused')
                drv.secrets+=[SECRET]
                drv.button(app.profiles,'List IDs').invoke()
                require(set(app.pt.get_children())=={state['test'],state['second']},'correct passphrase did not list both profiles')
                drv.errors.clear();drv.clean('Q04')
                return 'Wrong passphrase refused with an error; correct passphrase listed both profiles'
            check('Q04',q04,('Q03',))

            def q05():
                require(len(core.registry.list())>=1002,'broker directory below 1,002 entries')
                rows=core.procedures();require(len(rows)>=6,'fewer than 6 manual procedures')
                app.navigate('requests');settle()
                app.rt.selection_set(rows[0]['id']);settle()
                require(app.detail.get().strip() and app.detail.get()!='Select a procedure to see instructions.','no manual route instructions shown')
                app.navigate('brokers');settle()
                require(len(app.bt.get_children())>=1002,'broker table not populated')
                drv.clean('Q05')
                return '%d brokers and %d manual procedures with instructions shown offline'%(len(core.registry.list()),len(rows))
            check('Q05',q05)

            def q06():
                app.navigate('requests');settle()
                pid=core.procedures()[0]['id']
                app.rt.selection_set(pid);settle();app.update_actions()
                require(app.action.get()=='Start tracking','first action is not Start tracking')
                drv.yes+=[True];drv.button(app.requests,'Record actual action').invoke()
                row=next(x for x in core.procedures() if x['id']==pid)
                require(row['state']!='not_tracked','tracking not started')
                # Record a (fictional) submission so the follow-up reminder is scheduled.
                app.rt.selection_set(pid);settle();app.update_actions()
                require(app.action.get(),'no next action offered')
                drv.yes+=[True];drv.button(app.requests,'Record actual action').invoke()
                row=next(x for x in core.procedures() if x['id']==pid)
                require(row['due'],'follow-up reminder date not recorded')
                require(not drv.errors,'recording reported an error')
                drv.clean('Q06')
                return 'Local case recorded as %s with a follow-up reminder; no provider contacted'%row['state'].replace('_',' ')
            check('Q06',q06)

            def open_editor(profile,action):
                app.navigate('profiles');app.pt.selection_set(profile);settle()
                drv.yes+=[True];drv.secrets+=[SECRET]
                drv.modal(app.profiles,'View / Edit Profile',EDITOR,action)
            def values(t):return {i:tuple(t.item(i,'values')) for i in t.get_children()}
            def select(dialog,t,item):t.selection_set(item);t.focus(item);dialog.update()
            def vault():return core.unlock_vault(SECRET)

            def e05():
                core.set_paused(False,confirmed=True)
                before=vault().get(state['test'])
                def cancel(dialog):
                    t=_tree(desktop,dialog)
                    select(dialog,t,'aliases:-1');drv.strings+=['Cancelled Alias']
                    drv.button(dialog,'Add entry').invoke()
                    require(t.exists('aliases:0'),'staged alias not shown')
                    drv.button(dialog,'Close / cancel').invoke()
                open_editor(state['test'],cancel)
                require(vault().get(state['test'])==before,'cancelled edit was saved')
                require(not core.is_paused(),'cancel paused external actions')
                core.set_paused(True,confirmed=True)
                drv.clean('E05')
                return 'Staged alias discarded on cancel; pause state unchanged by cancel'
            check('E05',e05,('Q03',))

            def e03():
                before=vault().get(state['test'])
                cases=[('emails:-1',['bad'],'email bad'),('birth_date:-1',['2000-02-30'],'birth date 2000-02-30'),('usernames:-1',['bad@name'],'username bad@name'),
                       ('emails:-1',['n%d@example.invalid'%n for n in range(9)],'ninth email')]
                refused=[]
                for item,entries,label in cases:
                    def attempt(dialog):
                        t=_tree(desktop,dialog)
                        for n,value in enumerate(entries):
                            select(dialog,t,item if n==0 else item.split(':')[0]+':'+str(n-1))
                            drv.strings+=[value];drv.button(dialog,'Add entry').invoke()
                        errors=len(drv.errors)
                        drv.yes+=[True];drv.button(dialog,'Save changes').invoke()
                        require(len(drv.errors)==errors+1,label+' was not refused')
                        drv.button(dialog,'Close / cancel').invoke()
                    open_editor(state['test'],attempt)
                    require(vault().get(state['test'])==before,label+' changed the profile')
                    refused.append(label)
                drv.errors.clear();drv.clean('E03')
                return 'Refused with a message and nothing saved: '+', '.join(refused)
            check('E03',e03,('Q03',))

            edits={'aliases':['Test Alias'],'emails':['test@example.invalid','test2@example.invalid'],'phones':['5555550101','5555550102'],
                   'addresses':['1 Example Street, Example City, EX 00000'],'usernames':['test_example'],'birth_date':['1990-01-01'],
                   'employers':['Example Employer'],'education':['Example School'],'websites':['https://example.invalid']}
            def full_edit(dialog):
                t=_tree(desktop,dialog)
                notes=state.setdefault('editor_notes',{})
                # E01: every value masked until explicitly shown; reselecting or Hide remasks.
                try:
                    rows=values(t)
                    require(rows and all(v[2] in ('********','(not set)') for v in rows.values()),'a value was visible before Show selected')
                    select(dialog,t,'legal_name:0');drv.button(dialog,'Show selected').invoke()
                    require(t.item('legal_name:0','values')[2]=='Test Example','Show selected did not reveal the value')
                    drv.button(dialog,'Hide selected').invoke()
                    require(t.item('legal_name:0','values')[2]=='********','Hide selected did not remask')
                    drv.button(dialog,'Show selected').invoke()
                    select(dialog,t,'aliases:-1')
                    require(t.item('legal_name:0','values')[2]=='********','selecting another row did not remask')
                    notes['E01']=('pass','All rows masked; Show reveals one; Hide and reselect remask')
                except Exception as exc:notes['E01']=('fail',str(exc))
                # E02: one entry per field (empty fields accept Add entry) and a changed legal name.
                for field,entries in edits.items():
                    for n,value in enumerate(entries):
                        select(dialog,t,field+(':-1' if n==0 else ':'+str(n-1)))
                        drv.strings+=[value];drv.button(dialog,'Add entry').invoke()
                select(dialog,t,'legal_name:0');drv.strings+=['Test Example Updated'];drv.button(dialog,'Edit selected').invoke()
                rows=values(t)
                expected=sum(len(v) for v in edits.values())+1
                if len(rows)==expected and all(t.exists(f+':'+str(n)) for f,v in edits.items() for n in range(len(v))):
                    notes['E02']=('pass','%d values across 10 fields, each its own row'%expected)
                else:notes['E02']=('fail','expected %d rows, found %d'%(expected,len(rows)))
                # E04: edit one email, remove one phone.
                select(dialog,t,'emails:1');drv.strings+=['test2-edited@example.invalid'];drv.button(dialog,'Edit selected').invoke()
                select(dialog,t,'phones:0');drv.button(dialog,'Remove selected').invoke()
                # E06: declined same-person confirmation saves nothing.
                before=vault().get(state['test']);paused=core.is_paused()
                drv.yes+=[False];drv.button(dialog,'Save changes').invoke()
                notes['E06']=('pass','Answering No left the stored profile unchanged') if vault().get(state['test'])==before and core.is_paused()==paused else ('fail','declined save changed data or pause state')
                # E10: editor layout and keyboard in both themes.
                problems=[]
                for mode in ('dark','light'):
                    if app.theme_mode!=mode:app.toggle_theme()
                    dialog.update_idletasks();dialog.update()
                    problems+=[mode+': clipped '+p for p in ui_audit.clipped(dialog)]
                    problems+=[mode+': Tab misses '+p for p in ui_audit.unreachable(dialog,dialog.update)]
                if app.theme_mode!='dark':app.toggle_theme()
                notes['E10']=('fail','; '.join(problems[:3])) if problems else ('pass','Editor: nothing clipped and Tab reaches every control in both themes')
                # E07: confirmed save pauses external actions.
                core.set_paused(False,confirmed=True)
                drv.yes+=[True];drv.button(dialog,'Save changes').invoke()
            def editor_session():
                open_editor(state['test'],full_edit)
                drv.clean('Editor session')
                v=vault().get(state['test'])['attributes']
                want=dict(edits,legal_name='Test Example Updated')
                want['emails']=['test@example.invalid','test2-edited@example.invalid'];want['phones']=['5555550102']
                def norm(x):return x if isinstance(x,list) else [x]
                state['saved']=all(norm(v.get(f))==norm(want[f]) for f in want)
                state['want']=want
            try:
                if results['Q03']['status']!='pass':raise CheckFailed('Needs Q03')
                editor_session()
                notes=state.get('editor_notes',{})
                for cid in ('E01','E02','E06','E10'):
                    status,note=notes.get(cid,('fail','did not run'))
                    results[cid].update(status=status,note=note)
                results['E04'].update(status='pass',note='Only the edited email and the removed phone changed') if state['saved'] else results['E04'].update(status='fail',note='stored values differ from the edits')
                ok=state['saved'] and core.is_paused() and any('External actions remain paused' in i for i in drv.info)
                results['E07'].update(status='pass' if ok else 'fail',note='Saved to the same profile; external actions paused' if ok else 'save did not persist or did not pause')
            except Exception as exc:
                for cid in ('E01','E02','E04','E06','E07','E10'):
                    if results[cid]['status']!='pass':results[cid].update(status='fail' if results['Q03']['status']=='pass' else 'blocked',note=str(exc)[:200])

            def e09():
                require(vault().get(state['second'])==state['second_before'],'second profile changed')
                return 'Second Example unchanged after all edits'
            check('E09',e09,('E07',))

            def backup_into(parent,name):
                drv.dirs+=[str(parent)];drv.strings+=[name];drv.yes+=[True,False];drv.secrets+=[SECRET]
                drv.button(app.profiles,'Backup set').invoke()
            def e11():
                parent=base/'backups';parent.mkdir()
                app.navigate('profiles');settle()
                backup_into(parent,'test-backup')
                require(not drv.errors and any('Backup set created' in i for i in drv.info),'Backup set reported an error')
                info=verify_backup(parent/'test-backup',SECRET)
                recovered=base/'inspection-copy'
                result=recover_inspection(parent/'test-backup',recovered,SECRET)
                require(result['mode']=='inspection_only' and (recovered/'RECOVERY_REVIEW_REQUIRED').exists(),'recovery copy is not inspection-only')
                rcore=DesktopCore(recovered)
                rv=rcore.unlock_vault(SECRET)
                require(rv.get(state['test'])['attributes'].get('legal_name') in ('Test Example Updated',['Test Example Updated']),'recovered copy lacks the edited values')
                state['backup_parent']=parent
                drv.clean('E11')
                return 'Backup set created in the app, verified (%d files) and recovered inspection-only with the edited values'%len(info['files'])
            check('E11',e11,('E07',))

            def q07():
                failed=[c for c in ('E01','E02','E03','E04','E05','E06','E07','E08','E09','E10','E11') if results[c]['status']!='pass']
                require(not failed,'Not passed: '+', '.join(failed))
            # Q07 is evaluated after E08 runs at the end.

            def q08():
                parent=state['backup_parent']
                marker=sorted(p.name for p in (parent/'test-backup').iterdir())
                errors=len(drv.errors)
                backup_into(parent,'test-backup')
                require(len(drv.errors)==errors+1,'second backup into an existing folder was not refused')
                require(sorted(p.name for p in (parent/'test-backup').iterdir())==marker,'existing backup folder was modified')
                drv.errors.clear();drv.clean('Q08')
                return 'Encrypted backup verified; inspection-only recovery; existing backup folder not overwritten'
            check('Q08',q08,('E11',))

            def q09():
                require(core.is_paused(),'external actions not paused')
                from .outbound import build_request
                app.navigate('requests');settle()
                pid=core.procedures()[0]['id'];app.rt.selection_set(pid);settle()
                errors=len(drv.errors);opens=len(offline.opens)
                drv.yes+=[True];drv.button(app.requests,'Open official form').invoke()
                require(len(drv.errors)==errors+1 and len(offline.opens)==opens,'official form opened while paused')
                try:
                    build_request(vault(),state['test'],'apollo-privacy','sender@example.invalid')
                    raise CheckFailed('email request built while paused')
                except CheckFailed:raise
                except ValueError:pass
                drv.errors.clear();drv.clean('Q09')
                return 'Paused: official form refused, email request refused, no browser opened'
            check('Q09',q09,('Q03',))

            def l01():
                app.navigate('brokers');settle()
                text=app.broker_count.get()
                m=re.fullmatch(r'(\d+) of (\d+) research candidates • No live integrations',text)
                require(m and int(m.group(2))>=1647,'broker line reads %r'%text)
                return 'Brokers page: '+text
            check('L01',l01)

            def letter_dialog():
                app.navigate('profiles');app.pt.selection_set(state['test']);settle()
                drv.button(app.profiles,'Letter law').invoke();settle()
                dialog=drv.toplevel('Letter law');require(dialog is not None,'Letter law dialog did not open')
                box=[w for w in ui_audit.walk(dialog) if isinstance(w,desktop.ttk.Combobox)];require(len(box)==1,'law selector missing')
                return dialog,box[0]
            def shown_text(dialog):
                # The law summary is a Label bound to a StringVar.
                return ' '.join(str(w.tk.globalgetvar(w.cget('textvariable'))) for w in ui_audit.walk(dialog) if isinstance(w,desktop.ttk.Label) and str(w.cget('textvariable')))
            texas=dict(laws.choices())['texas']
            def l02():
                dialog,box=letter_dialog()
                box.set(texas);box.event_generate('<<ComboboxSelected>>');settle()
                text=shown_text(dialog)
                require('Texas Data Privacy and Security Act' in text,'dialog does not name the TDPSA')
                require('within 45 days' in text,'dialog does not give a 45-day reply window')
                require('texasattorneygeneral.gov' in text,'dialog does not link the Texas Attorney General complaint page')
                drv.button(dialog,'Save').invoke();settle()
                require(any('Saved locally' in i and 'Nothing was sent' in i for i in drv.info),'save message missing')
                require(core.delivery.jurisdiction(state['test'])=='texas','Texas not stored')
                drv.close_toplevels();drv.clean('L02')
                return 'Texas: TDPSA, 45-day reply and AG complaint page shown; saved locally, nothing sent'
            check('L02',l02,('Q03',))

            def l03():
                dialog,box=letter_dialog()
                require(box.get()==texas,'Texas not preselected on reopen')
                box.set('Generic letter');box.event_generate('<<ComboboxSelected>>');settle()
                drv.button(dialog,'Save').invoke();settle()
                require(core.delivery.jurisdiction(state['test']) is None,'Generic letter not stored')
                drv.close_toplevels();drv.clean('L03')
                return 'Texas persisted on reopen; Generic letter saved'
            check('L03',l03,('L02',))

            def l04():
                from .outbound import build_request
                core.delivery.set_jurisdiction(state['test'],'texas')
                core.set_paused(False,confirmed=True)
                try:msg=build_request(vault(),state['test'],'apollo-privacy','sender@example.invalid')
                finally:
                    core.set_paused(True,confirmed=True);core.delivery.set_jurisdiction(state['test'],None)
                body=msg.get_content()
                want=state['want']
                require('541.051' in body,'letter does not cite section 541.051')
                require('Test Example Updated' in body and want['emails'][0] in body,'letter lacks the name or selected email')
                leaked=[x for x in want['phones']+want['addresses']+want['emails'][1:]+want['aliases'] if x in body]
                require(not leaked,'letter contains unselected profile details')
                require(not offline.attempts,'network was attempted')
                return 'Texas preview cites 541.051 with only the name and selected email; nothing sent'
            check('L04',l04,('L02','E07'))

            def reopen():
                """Q10 and E08: close the app cleanly, then reopen the same explicit test root."""
                nonlocal window,app
                drv.close_toplevels()
                if app.theme_mode!='light':app.toggle_theme()
                drv.restore()
                window.destroy()
                window=tk.Tk();drv.w=window
                drv.__init__(desktop,window,App(window,DesktopCore(root)))
                app=drv.app;settle()
                require(app.theme_mode=='light','light mode was not remembered after reopening')
                app.toggle_theme();settle()
                require(app.theme_mode=='dark','could not switch back to dark mode')
                drv.secrets+=[WRONG];drv.button(app.profiles,'List IDs').invoke()
                require(len(drv.errors)==1 and not app.pt.get_children(),'wrong passphrase not refused after reopen')
                drv.secrets+=[SECRET];drv.button(app.profiles,'List IDs').invoke()
                require(set(app.pt.get_children())=={state['test'],state['second']},'profiles missing after reopen')
                drv.errors.clear();drv.clean('reopen')
            def q10():
                reopen()
                return 'Closed without errors; reopened with the same test root; light mode remembered; profiles listed'
            check('Q10',q10,('Q03',))

            def e08():
                core2=DesktopCore(root)
                v=core2.unlock_vault(SECRET).get(state['test'])['attributes']
                def norm(x):return x if isinstance(x,list) else [x]
                require(all(norm(v.get(f))==norm(x) for f,x in state['want'].items()),'edited values missing after reopen')
                try:
                    core2.unlock_vault(WRONG);raise CheckFailed('wrong passphrase unlocked the vault')
                except CheckFailed:raise
                except Exception:pass
                return 'After restart the edited values are present; wrong passphrase refused'
            check('E08',e08,('Q10','E07'))
            check('Q07',q07)
            if results['Q07']['status']=='pass':results['Q07']['note']='All 11 editor checks passed'
        finally:
            drv.restore()
            try:window.destroy()
            except tk.TclError:pass
    network=len(offline.attempts);browser=len(offline.opens)
    if network or browser:
        for r in results.values():
            if r['status']=='pass':r.update(status='fail',note='Network or browser use was attempted during the checks')
    ordered=[results[cid] for cid,_ in CHECKS]
    summary={'format':FORMAT,'version':__version__,'started_at':started,
             'finished_at':datetime.now(timezone.utc).isoformat(timespec='seconds'),
             'passed':sum(r['status']=='pass' for r in ordered),'failed':sum(r['status']=='fail' for r in ordered),
             'blocked':sum(r['status']=='blocked' for r in ordered),
             'network_attempts':network,'browser_opens':browser,
             'still_manual':'Look at the app once in each theme; these checks cannot judge appearance.',
             'checks':ordered}
    if results_path is not None:
        path=Path(results_path)
        with open(path,'x',encoding='utf-8') as out:json.dump(summary,out,indent=2)
    return summary
