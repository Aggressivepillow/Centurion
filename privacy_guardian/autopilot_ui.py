"""One entry point for the local desktop's existing permission and evidence flows."""
import tkinter as tk
from tkinter import messagebox,ttk,simpledialog
from . import autopilot as pilot
from .desktop_layout import words

TITLE='Autopilot'

def button(parent,label,fn,primary=False):
    b=ttk.Button(parent,text=label,command=fn,style='Primary.TButton' if primary else 'TButton')
    b.pack(side='left',padx=(0,6))
    return b

def line(parent):
    f=ttk.Frame(parent)
    f.pack(fill='x',pady=5)
    return f

def note(parent,text,bold=False):
    label=ttk.Label(parent,text=text,wraplength=700,justify='left',**({'font':('Segoe UI',12,'bold')} if bold else {}))
    label.pack(anchor='w',pady=4)
    return label

def choice(parent,options,width=34):
    box=ttk.Combobox(parent,values=list(options),state='readonly',width=width)
    box.pack(side='left',padx=(0,8))
    if options:box.current(0)
    return box

def show(app,v):
    from . import auto_email_setup as setup,auto_send,check_back,health_check,inbox_auto,monitoring,recheck,today
    from .automation_dashboard import key_alert,ran
    from .first_listing import own_profile
    from .playwright_assist import PREFILL,SUPPORTED
    from .one_folder import updater_script,launch_job
    from .service_credentials import available
    core=app.core
    root=core.root
    if not v.active_self_ids():return messagebox.showinfo(TITLE,'Add your own details in Setup checklist first.',parent=app.w)
    profile=own_profile(app,v,TITLE)
    if not profile:return
    d=tk.Toplevel(app.w)
    d.title(TITLE);d.transient(app.w);d.geometry('800x620');d.minsize(760,550)
    frame=ttk.Frame(d,padding=14);frame.pack(fill='both',expand=True)
    header=line(frame)
    title=ttk.Label(header,font=('Segoe UI',15,'bold'));title.pack(side='left',expand=True,anchor='w')
    tabs=ttk.Notebook(frame);tabs.pack(fill='both',expand=True)
    pages=[]
    for label in ('Overview','Mode & setup','Find listings','Forms','Health & recovery','Family'):
        page=ttk.Frame(tabs,padding=12);tabs.add(page,text=label);pages.append(page)
    home,modes,find,forms,health,family=pages
    def leave(fn):
        def go():
            d.destroy()
            fn()
        return go
    def safely(fn):
        def go():
            try:fn()
            except Exception:messagebox.showerror(TITLE,'This step could not finish. Refresh to check the current status. Check access and permissions before trying again.',parent=d)
        return go
    def switch(mode):
        if v.pilot()==mode:return
        n=len(auto_send.pending(root,v)) if mode=='Automatic' else 0
        detail=(' '+str(n)+' pending approvals can send on the next run.' if n else '')
        if messagebox.askyesno(TITLE,'Use '+mode+' for all your own profiles? '+pilot.MODES[mode]+detail+
                '\n\nOnly separately enabled jobs can run. Existing approvals stay saved until used, revoked or expired. A step already in progress may finish.',parent=d):
            v.pilot(mode,confirmed=True)
            if mode=='Manual':
                v.release_checks(False,confirmed=True)
                if app.update_watch.enabled:app.toggle_updates()
            refresh()
    def watches():
        chosen=[brokers[n] for n in sites.curselection()]
        if not 1<=len(chosen)<=25:return messagebox.showinfo(TITLE,'Choose 1 to 25 sites.',parent=d)
        v.require_external_actions()
        if not messagebox.askyesno(TITLE,'Add these sites to your watch list? An enabled Brave search can send your name and these domains using your account.\n\n'+
                ', '.join(b.domain for b in chosen),parent=d):return
        core.discovery_watch(v).add_batch(profile,core.registry,[(b.id,b.domain,b.interval_days) for b in chosen],confirmed=True,reviewed_search=True)
        refresh()
    def schedule(task):
        script=updater_script()
        if not script:return messagebox.showinfo(TITLE,'Open your installed Windows copy to repair a schedule.',parent=d)
        if task!='Backup':v.require_external_actions()
        if messagebox.askyesno(TITLE,'Open Windows setup to register '+task+' again at its default time? This may replace a custom time. Review the scheduler prompt before confirming.',parent=d):
            launch_job(script,'Schedule',task)
    def enroll_pages(found):
        from .listing_tracking import allow_checks
        if not recheck.enabled(root,v):return leave(app.monthly_rechecks)()
        added=skipped=0
        for i,r in found.items():
            data=r['data']
            if not data or data.get('verify_since') or data['confidence']!='high_confidence' or r.get('blocked'):continue
            if added+skipped>=10:break
            confirm=messagebox.askyesnocancel(TITLE,'Allow monthly checks for this exact public page? Confirm this is your listing and the site allows checks. It will see each visit. Missing pages are checked again after at least 24 hours. No sign-in or redirects.\n\n'+data['url'],parent=d)
            if confirm is None:break
            if not confirm:skipped+=1;continue
            try:allow_checks(core,v,i,data,allow=True,confirmed=True)
            except ValueError:skipped+=1
            else:added+=1
        messagebox.showinfo(TITLE,str(added)+' added, '+str(skipped)+' skipped. Only matched pages for eligible requests qualify. Use Check back to review others. Manual mode and Pause hold visits.',parent=d)
        refresh()
    def open_due(key):
        d.destroy()
        check_back.dialog(app,v,profile,start=key)
    def updates():
        enabled=v.release_checks()
        if not enabled:
            if v.pilot() not in ('Assisted','Automatic'):
                return messagebox.showinfo(TITLE,'Choose Assisted or Automatic first.',parent=d)
            v.require_external_actions()
            if not messagebox.askyesno(TITLE,'Check GitHub for reviewed Centurion and broker updates now and daily while open after unlock? GitHub receives connection information only. Installation requires a separate confirmation.',parent=d):return
        v.release_checks(not enabled,confirmed=True)
        if app.update_watch.enabled==enabled:app.update_watch.toggle(confirmed=True)
        if enabled:app.update_note.set('Daily update checks are off.')
        else:app.poll_updates()
        refresh()
    def gmail():
        row=next(r for r in setup.steps(root,v,core,task='on') if r['key']=='gmail')
        if row['state']=='blocked':return app.automatic_email_setup()
        if row['button']=='Connect Gmail':
            from .google_oauth import downloaded_client
            if downloaded_client() is None:row=dict(row,button='App password')
        setup.act(app,row,v)
    def send():
        if auto_send.proven(core.delivery):return setup.send_all(app,v)
        if not auto_send.pending(root,v):return app.next_steps()
        if not messagebox.askyesno(TITLE,'Send just the first eligible email you already approved, using your saved Gmail? Check Sent before sending more.',parent=app.w):return
        from .waiting import run
        result=run(app.w,'Checking your approval and sending one email.',lambda:auto_send.run_with_vault(root,v,limit=1))
        messagebox.showinfo(TITLE,'Mail server accepted one email. Check Gmail Sent.' if result['sent'] else
            'Delivery is uncertain. Check Sent before retrying.' if result['uncertain'] else 'No confirmed send. Check your approvals and mailbox in Setup checklist.',parent=app.w)
    def refresh():
        nonlocal brokers,sites
        mode=v.pilot()
        found=check_back.rows(core,v,profile)
        checks=recheck.listings(root,v,core.registry,core.delivery,core.operations)
        counts=pilot.coverage(found,checks)
        jobs,standing=today.gather(app,v,profile)
        issues=pilot.diagnostics(root,mode)
        key=key_alert(root)
        for page in pages:
            for child in page.winfo_children():child.destroy()
        title.configure(text='Autopilot   /   '+mode+('   •   External actions paused' if core.is_paused() else ''))
        note(home,today.headline(standing).replace(' removed,',' seen gone,'),True)
        bar=tk.Canvas(home,width=675,height=16,highlightthickness=0);bar.pack(fill='x')
        bar.bind('<Configure>',lambda e:today.draw(e.widget,standing))
        legend=line(home)
        for k,label,color in today.PARTS:
            tk.Label(legend,bg=color,width=1).pack(side='left')
            ttk.Label(legend,text=label+'  '+str(standing.get(k,0))).pack(side='left',padx=(4,10))
        on=recheck.enabled(root,v) and mode!='Manual' and not core.is_paused()
        note(home,'{covered} of {requests} requests have saved pages. Pages: {pages} saved, {blocked} blocked, {returns} possible returns.'.format(**counts))
        note(home,('URL checks enabled' if on else 'URL checks off or held')+'  •  '+str(counts['checking'])+' pages eligible for exact checks, '+
             str(counts['verified'])+' missing twice. '+('No saved original means no independent check.' if counts['covered']<counts['requests'] else 'A missing page does not prove database deletion.'))
        note(home,'What needs you'+('  •  '+str(counts['failures'])+' failed deliveries' if counts['failures'] else ''),True)
        if key or issues:
            f=line(home);button(f,'Check health',lambda:tabs.select(health),True)
            ttk.Label(f,text=str(key or issues[0][1]),wraplength=530).pack(side='left')
        due=[(i,r) for i,r in found.items() if r['now']]
        if due:
            f=line(home)
            options=[r['site']+' — '+r['next'] for i,r in due]
            pick=choice(f,options,62)
            button(f,'Review '+str(len(due))+' due',lambda:open_due(due[pick.current()][0]))
        if not due and not jobs and not issues and not key:note(home,'No actions due right now.')
        if jobs:note(home,jobs[0][1])
        f=line(home)
        button(f,"Do today's work",leave(app.todays_work),True)
        button(f,'Check back',leave(app.check_back))
        button(f,'Review replies',leave(app.automatic_inbox_handling))
        button(f,'Activity',leave(app.automation_dashboard))
        note(home,'Before requesting removal, save the original page so Centurion can check it later.')
        f=line(home)
        button(f,'Find pages',lambda:tabs.select(find))
        button(f,'Review requests',leave(app.next_steps))
        button(f,'Send approved',leave(send))
        button(f,'Page checks',leave(app.monthly_rechecks))
        f=line(modes);button(f,'Automate everything',leave(app.automate_everything),True);button(f,'Options',leave(app.run_options))
        note(modes,'Choose how much Centurion does for you',True)
        note(modes,'Custom keeps your existing individual settings. A mode never grants a new permission. Pause overrides all modes.')
        for name,text in pilot.MODES.items():
            f=line(modes);button(f,name,safely(lambda n=name:switch(n)),name==mode)
            ttk.Label(f,text=text,wraplength=525).pack(side='left')
        note(modes,'Enable each service once',True)
        f=line(modes)
        button(f,'Setup checklist',leave(app.automatic_email_setup))
        button(f,'Connect Gmail',leave(gmail))
        button(f,'Inbox',leave(app.automatic_inbox_handling))
        button(f,'Notifications',leave(lambda:monitoring.configure(app)))
        note(modes,'Daily jobs across this vault')
        for task,r in zip(pilot.TASKS,ran(root,vault=v)):
            held=task!='Backup' and not pilot.permitted(mode,task)
            note(modes,r['job']+': '+('held by this mode' if held else 'on' if r['on'] else 'off')+('.' if r['result']=='Off' else '. Last result: '+r['result']))
        note(find,'Start with a free search or add pages you already know',True)
        f=line(find)
        button(f,'Search for me',leave(app.search_for_me),True)
        button(f,'Add a listing',leave(app.add_listing))
        button(f,'Review saved pages',leave(app.check_back))
        button(f,'Enable URL checks',safely(lambda:enroll_pages(found)))
        note(find,'Centurion compares previews locally. Inspect each match before saving. In Check back, use Verify URL only for an exact page that permits visits.')
        from .original_discovery_ui import show as recover_originals
        button(line(find),'Recover original listings',leave(lambda:recover_originals(app,v,profile)))
        brokers=pilot.suggestions(core,v,profile,found)
        watched=core.discovery_watch(v).list(profile_id=profile) if (root/'exposures.vault').exists() else []
        due=sum(bool(r['due']) for r in watched)
        note(find,'Recurring searches   •   '+str(len(watched))+' watched sites, '+str(due)+' due',True)
        note(find,'Choose up to 25 sites. Free checks use your browser. Copy each results page for up to five due sites per session. The optional Brave API searches due sites automatically with your own key and a spending limit. No indexed match does not prove removal.')
        sites=tk.Listbox(find,selectmode='multiple',exportselection=False,height=7)
        for b in brokers:sites.insert('end',b.name+'  •  '+b.domain)
        sites.pack(fill='x',pady=4)
        f=line(find)
        from .self_search import dialog as search_dialog
        button(f,'Check due for free',leave(lambda:search_dialog(app,due_only=True)),bool(due))
        f=line(find)
        button(f,'Select first 25',lambda:(sites.selection_clear(0,'end'),sites.selection_set(0,24)))
        button(f,'Watch selected',safely(watches))
        button(f,'Daily search setup',leave(lambda:app.configure_scheduled_discovery(profile)))
        button(f,'Manage watches',leave(app.discovery_workbench))
        note(forms,'Browser assistant',True)
        note(forms,'Choose a reviewed form. Preview the information before it leaves this computer. Finish any identity checks directly on the site.')
        f=line(forms);form=choice(f,PREFILL.values(),48)
        def launch(submit):
            pid=list(PREFILL)[form.current()]
            fn=app.one_click_selected_form if submit else app.prefill_selected_form
            leave(lambda:fn(pid,profile))()
        f=line(forms)
        button(f,'Help me fill it in',lambda:launch(False),True)
        submit=button(f,'Review and submit',lambda:launch(True))
        def changed(*_):submit.configure(state='normal' if list(PREFILL)[form.current()] in SUPPORTED else 'disabled')
        form.bind('<<ComboboxSelected>>',changed);changed()
        note(forms,'Other forms and follow-ups',True)
        note(forms,'For other sites, Next steps guides you through the fields. Check back prepares eligible late follow-ups for approval. Failed deliveries stay open for review.')
        f=line(forms);button(f,'Next steps',leave(app.next_steps));button(f,'Follow-ups',leave(app.check_back))
        note(health,'Health & recovery',True)
        note(health,str(key or 'Check your daily access key and mailbox in Setup checklist.'))
        for task,text in issues:
            f=line(health)
            button(f,'Repair schedule',safely(lambda t=task:schedule(t)))
            ttk.Label(f,text=text,wraplength=520).pack(side='left')
        f=line(health)
        button(f,'Diagnostics',leave(lambda:health_check.panel(app)))
        button(f,'Renew access' if available(root) else 'Set up key',leave(lambda:setup._renew(app)))
        button(f,'Reconnect Gmail',leave(gmail))
        note(health,'Reviewed broker updates and encrypted backups',True)
        note(health,'Check daily while open for releases containing reviewed routes. Installation requires your approval. Verify a backup before recovery. Nothing is overwritten by verification.')
        f=line(health)
        button(f,'Stop daily checks' if v.release_checks() else 'Check daily',safely(updates))
        button(f,'Update app & routes',leave(app.check_for_updates))
        f=line(health)
        note(health,app.update_note.get())
        button(f,'Schedule backups',leave(app.configure_scheduled_backup))
        button(f,'Back up now',leave(app.backup_set))
        button(f,'Verify backup',leave(app.find_backup))
        button(f,'Compare copy',leave(app.compare_recovery_copy))
        household(family,d,v,safely,refresh)
    brokers=[];sites=None
    button(header,'Resume' if core.is_paused() else 'Pause',leave(lambda:app.change_pause(not core.is_paused())))
    button(header,'Refresh',safely(refresh))
    button(header,'Close',d.destroy)
    d.bind('<Escape>',lambda e:d.destroy())
    try:refresh()
    except Exception:
        d.destroy()
        raise
    if v.pilot()=='Custom':tabs.select(modes)
    d.grab_set()
    return d

def household(page,d,v,safely,refresh):
    from . import representative_cases as cases
    note(page,'Family • private tracking',True)
    note(page,'Each consenting adult reports their own progress. No searches, emails or form submissions run for relatives. Each person can use their own Windows account for full automation. Adding a profile limits automatic checks on old forms without owner details.')
    ids=[i for i in v.list_profiles() if v.get(i)['authorization']=='explicit_subject_consent']
    def consent():
        return messagebox.askyesno(TITLE,'Has this adult explicitly allowed you to store their label, removal history and self-reported cases locally for 90 days? This grants no authority to act for them.',parent=d)
    def add():
        if not consent():return
        label=simpledialog.askstring(TITLE,'Private nickname for this adult',parent=d)
        if not label or not label.strip():return
        i=v.put({'legal_name':label.strip()},'explicit_subject_consent')
        pilot.family_consent(v,i,v.get(i))
        refresh()
    f=line(page)
    button(f,'Add consenting adult',safely(add))
    if not ids:return
    def name(i):
        value=v.get(i)['attributes']['legal_name']
        return (value if isinstance(value,str) else value[0])[:30]
    person=choice(f,[str(n+1)+' • '+name(i) for n,i in enumerate(ids)])
    area=ttk.Frame(page);area.pack(fill='both',expand=True)
    def display(*_):
        for child in area.winfo_children():child.destroy()
        i=ids[person.current()]
        expected=v.get(i)
        status=cases.status(v,i)
        def renew():
            if consent():pilot.family_consent(v,i,expected);display()
        def withdraw():
            if messagebox.askyesno(TITLE,'Revoke permission for '+name(i)+'? Encrypted records remain in the vault.',parent=d):
                v.revoke(i);refresh()
        f=line(area)
        button(f,'Renew consent',safely(renew))
        button(f,'Revoke',safely(withdraw))
        if not status['current']:return note(area,'Permission required before accessing cases.')
        note(area,'Local permission through '+status['expires']+'. All outcomes are self-reported.')
        records=cases.cases(v,i)
        table=ttk.Treeview(area,columns=('site','state','date'),show='headings',height=5)
        for k,title in [('site','Site'),('state','Reported status'),('date','Review on')]:
            table.heading(k,text=title)
        for r in records:table.insert('','end',values=(r['domain'],words(r['state'].removeprefix('subject_reported_')),str(cases.case_due(r))))
        table.pack(fill='x')
        f=line(area)
        domains=sorted(set(cases.eligible())|{r['domain'] for r in records})
        site=choice(f,domains,28)
        states=choice(f,[s.removeprefix('subject_reported_').replace('_',' ') for s in cases.STATES],22)
        def save():
            if not site.get():return
            if not messagebox.askyesno(TITLE,'Did '+name(i)+' report “'+states.get()+'” for '+site.get()+'?',parent=d):return
            try:cases.record(v,i,site.get(),cases.STATES[states.current()],attested=True,expected=expected)
            except ValueError:return messagebox.showinfo(TITLE,'Start a new site as planned, then record submission before the outcome. Refresh if the record changed.',parent=d)
            display()
        button(f,'Record report',safely(save))
    person.bind('<<ComboboxSelected>>',display)
    display()
