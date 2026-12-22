"""Actual Tk workbench callback rehearsal with fictional data and intercepted dialogs."""
from datetime import datetime,timezone,date,timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from .desktop_core import DesktopCore
from . import account_cleanup,prevention_checklist,consent_overview
from .provider_history import record_consent
from .representative_cases import grant

def require(condition,step):
    if not condition:raise ValueError('Private workbench interface rehearsal: '+step)

def run(window,app_class):
    from . import desktop
    import webbrowser
    with TemporaryDirectory(prefix='pg-private-ui-') as tmp:
        core=DesktopCore(Path(tmp)/'active');secret='synthetic-workbench-ui-passphrase'
        v=core.initialize_vault(secret)
        attrs={'legal_name':'Fictional Interface Owner','emails':'owner@example.invalid','phones':'5555550100'}
        owner=v.put(attrs,'self')
        other=v.put({'legal_name':'Fictional Interface Other'},'self')
        adult=v.put({'legal_name':'Fictional Interface Adult'},'explicit_subject_consent')
        today=date.today();now=datetime.now(timezone.utc)
        def renew():
            record_consent(v,adult,adult_confirmed=True,subject_confirmed=True,local_only_confirmed=True,today=today)
            grant(v,adult,adult_confirmed=True,subject_confirmed=True,scope_confirmed=True,today=today)
        renew()
        core.set_paused(True,confirmed=True)
        ledger=core.exposure_ledger(v)
        past=now-timedelta(days=1)
        e=ledger.add(v,owner,core.broker('apollo'),'https://apollo.io/fictional-interface',attrs,attested=True,now=past)
        ledger.record(v,e,'explicit_absence',attested=True,now=past+timedelta(hours=1))
        app=app_class(window,core);app.render_profiles(v)
        app.pt.selection_set(owner)
        info=[];errors=[];questions=[];answers=[];external=[];callback_errors=[]
        original=(desktop.messagebox.showinfo,desktop.messagebox.showerror,desktop.messagebox.askyesno,desktop.simpledialog.askstring,app.ask_secret,webbrowser.open,window.report_callback_exception)
        def confirm(*args,**kwargs):
            questions.append(args)
            return answers.pop(0) if answers else False
        def walk(parent):
            for child in parent.winfo_children():
                yield child
                yield from walk(child)
        def button(parent,label):
            matches=[w for w in walk(parent) if isinstance(w,desktop.ttk.Button) and w.cget('text')==label]
            require(len(matches)==1,'button '+label)
            return matches[0]
        def table(parent):
            matches=[w for w in walk(parent) if isinstance(w,desktop.ttk.Treeview)]
            require(len(matches)==1,'workbench table')
            return matches[0]
        def values(t):
            return [tuple(t.item(i,'values')) for i in t.get_children()]
        def exercise(parent,label,title,action):
            failures=[];ran=[]
            def drive():
                dialogs=[w for w in window.winfo_children() if isinstance(w,desktop.tk.Toplevel) and w.title()==title]
                try:
                    require(len(dialogs)==1,'dialog '+title)
                    action(dialogs[0]);ran.append(True)
                except Exception as exc:failures.append(exc)
                finally:
                    for w in dialogs:
                        if w.winfo_exists():w.destroy()
                    if not dialogs:
                        for w in window.winfo_children():
                            if isinstance(w,desktop.tk.Toplevel):w.destroy()
            callback=window.after(0,drive)
            try:button(parent,label).invoke()
            finally:
                try:window.after_cancel(callback)
                except desktop.tk.TclError:pass
            if failures:raise failures[0]
            require(ran and not callback_errors,'callback '+label)
            require(not answers,'unexpected confirmation count')
        try:
            desktop.messagebox.showinfo=lambda *a,**kw:info.append(a)
            desktop.messagebox.showerror=lambda *a,**kw:errors.append(a)
            desktop.messagebox.askyesno=confirm
            desktop.simpledialog.askstring=lambda *a,**kw:'first.example.invalid,second.example.invalid,FIRST.example.invalid'
            app.ask_secret=lambda prompt:secret
            webbrowser.open=lambda url,*a,**kw:external.append(url) or False
            window.report_callback_exception=lambda *args:callback_errors.append(args)
            desktop.simpledialog.askstring=lambda *a,**kw:'synthetic.user; synthetic.user; other_1'
            button(app.profiles,'Edit usernames').invoke()
            require(v.get(owner)['attributes'].get('usernames')==['synthetic.user','other_1'],'encrypted username edit')
            desktop.simpledialog.askstring=lambda *a,**kw:None
            button(app.profiles,'Edit usernames').invoke()
            require(v.get(owner)['attributes'].get('usernames')==['synthetic.user','other_1'],'cancelled username edit')
            desktop.simpledialog.askstring=lambda *a,**kw:''
            button(app.profiles,'Edit usernames').invoke()
            require('usernames' not in v.get(owner)['attributes'],'cleared username edit')
            require(not errors and not external and not callback_errors,'local username workflow')
            # Rehearse the full editor on the second synthetic self identity.
            app.pt.selection_set(other)
            before_other=v.get(other)
            def cancel_edit(dialog):
                t=table(dialog);require(len(values(t))==11,'all fields visible')
                require(t.item('legal_name:0','values')[2]=='********','name masked')
                button(dialog,'Show selected').invoke()
                require(t.item('legal_name:0','values')[2]=='Fictional Interface Other','explicit reveal')
                button(dialog,'Hide selected').invoke()
                require(t.item('legal_name:0','values')[2]=='********','explicit remask')
                t.selection_set('emails:-1')
                desktop.simpledialog.askstring=lambda *a,**kw:'cancelled@example.invalid'
                button(dialog,'Add entry').invoke()
                button(dialog,'Close / cancel').invoke()
            answers.append(True)
            exercise(app.profiles,'View / Edit Profile','View / Edit Profile — local only',cancel_edit)
            require(v.get(other)==before_other,'cancelled staged profile edits')
            core.set_paused(False,confirmed=True)
            def full_edit(dialog):
                t=table(dialog)
                desktop.simpledialog.askstring=lambda *a,**kw:'Fictional Other Updated'
                button(dialog,'Edit selected').invoke()
                t.selection_set('emails:-1')
                desktop.simpledialog.askstring=lambda *a,**kw:'first@example.invalid'
                button(dialog,'Add entry').invoke()
                desktop.simpledialog.askstring=lambda *a,**kw:'second@example.invalid'
                button(dialog,'Add entry').invoke()
                require(t.exists('emails:1'),'two independent email entries')
                t.selection_set('emails:0')
                button(dialog,'Remove selected').invoke()
                t.selection_set('birth_date:-1')
                desktop.simpledialog.askstring=lambda *a,**kw:'2000-01-01'
                button(dialog,'Add entry').invoke()
                answers.append(False);button(dialog,'Save changes').invoke()
                require(v.get(other)==before_other and not core.is_paused(),'declined save leaves data and pause unchanged')
                answers.append(True);button(dialog,'Save changes').invoke()
            answers.append(True)
            exercise(app.profiles,'View / Edit Profile','View / Edit Profile — local only',full_edit)
            require(v.get(other)['attributes']=={'legal_name':'Fictional Other Updated','emails':['second@example.invalid'],'birth_date':'2000-01-01'},'full editor persisted changes')
            require(v.get(owner)['attributes']==attrs and core.is_paused() and not external and not errors,'profile isolation and paused actions')
            app.pt.selection_set(owner)
            desktop.simpledialog.askstring=lambda *a,**kw:'first.example.invalid,second.example.invalid,FIRST.example.invalid'
            def bulk(dialog):
                t=table(dialog);require(not values(t),'empty account list')
                answers.append(False);button(dialog,'Bulk add').invoke()
                require(not values(t),'cancelled bulk intake')
                answers.append(True);button(dialog,'Bulk add').invoke()
                require({r[0] for r in values(t)}=={'first.example.invalid','second.example.invalid'},'bulk preview and dedup')
                button(dialog,'Bulk add').invoke()
                require(len(values(t))==2,'duplicate preserved')
                require(not errors,'bulk errors')
                button(dialog,'Close').invoke()
            exercise(app.privacy_services,'Account cleanup','Account cleanup — selected profile',bulk)
            require(len(account_cleanup.snapshot(core.root,v,owner)['rows'])==2,'persisted bulk records')
            require(not account_cleanup.snapshot(core.root,v,other)['rows'],'bulk profile isolation')
            def prevention(dialog):
                t=table(dialog);require(len(values(t))==15,'catalog rows')
                t.selection_set('freeze-chexsystems')
                answers.append(False);button(dialog,'Track item').invoke()
                require(t.item('freeze-chexsystems','values')[2]=='Not tracked','cancelled enrollment')
                answers.append(True);button(dialog,'Track item').invoke()
                require(t.item('freeze-chexsystems','values')[2]=='Action needed','enrolled review')
                answers.append(True);button(dialog,'Record actual review').invoke()
                require(t.item('freeze-chexsystems','values')[2]=='Review recorded','attested review')
                before=len(errors)
                answers.append(True);button(dialog,'Official guide').invoke()
                require(len(errors)==before+1 and not external,'paused official guide denied')
                answers.append(True);button(dialog,'Needs review').invoke()
                require(t.item('freeze-chexsystems','values')[2]=='Action needed','needs review')
                button(dialog,'Close').invoke()
            exercise(app.privacy_services,'Prevention checklist','Privacy prevention checklist',prevention)
            require(prevention_checklist.snapshot(core.root,v,owner)['counts']['action_needed']==1,'persisted prevention review')
            def history(dialog):
                t=table(dialog);rows=values(t)
                require(len(rows)==2 and rows[0][3]=='Explicit absence' and rows[1][3]=='Observed present','chronological timeline')
                require('fictional-interface' not in str(rows) and 'owner@example.invalid' not in str(rows),'timeline redaction')
                button(dialog,'Refresh').invoke()
                require(values(t)==rows,'timeline stable refresh')
                button(dialog,'Close').invoke()
            exercise(app.reports,'Exposure timeline','Personal exposure timeline',history)
            def consent(dialog):
                t=table(dialog);t.selection_set(adult)
                before=len(errors)
                renew()
                answers.append(True);button(dialog,'Withdraw cases only').invoke()
                require(len(errors)==before+1 and consent_overview.status(v,adult,today=today)['cases']=='current','stale consent rejected')
                button(dialog,'Refresh').invoke();t.selection_set(adult)
                answers.append(True);button(dialog,'Withdraw history + cases').invoke()
                state=consent_overview.status(v,adult,today=today)
                require(state['history']=='consent_required' and state['cases']=='parent_permission_required','withdrawal persisted')
                button(dialog,'Close').invoke()
            exercise(app.profiles,'Consent overview','Friends and family — local consent',consent)
            require(len(errors)==2 and not external and core.is_paused(),'only expected errors; no browser visits')
        finally:
            desktop.messagebox.showinfo,desktop.messagebox.showerror,desktop.messagebox.askyesno,desktop.simpledialog.askstring,app.ask_secret,webbrowser.open,window.report_callback_exception=original
    return True
