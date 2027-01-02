"""Automate everything: one screen that turns on every daily job after one clear agreement. See docs/hands-off.md.

Each job keeps its own limits, settings file and off switch. Nothing here sends, reads or opens anything by itself.
"""
import tkinter as tk
from tkinter import messagebox,ttk

TITLE='Automate everything'
NEEDED=('profile','running','gmail')
TASKS=('PrivacyGuardian-AutoSend','PrivacyGuardian-InboxAuto','PrivacyGuardian-Recheck','PrivacyGuardian-AutoForms')
YOURS=('Centurion still leaves these to you: saying which pages are about you, robot and ID checks, forms with a question it does not know, '
       'companies where you saved no page, and replies it cannot read.')

def missing(root,v,core,*,backend=None):
    """Setup steps that have to be finished first, in order."""
    from .auto_email_setup import steps
    return [r for r in steps(root,v,core,backend=backend,task='on') if r['key'] in NEEDED and r['state']!='done']

# One entry per line on the screen, in order: (name, the scheduled job that does it, its Windows task or None).
STEPS=(('emails','AutoSend',0),('followup','AutoSend',0),('forms','Forms',3),('inbox','Inbox',1),('links','Inbox',1),('recheck','Recheck',2),('key','AutoSend',0),('popups',None,None))
NEEDS={'followup':('inbox',),'links':('inbox',)}  # steps that do nothing without another one

def _set(root,v):
    """{step: whether the owner allowed it}, whatever the mode or Windows say."""
    from . import auto_followup,confirm_links,inbox_auto,monitoring,recheck,standing
    return {**{k:standing.allowed(root,v,k) for k in standing.KINDS},'followup':auto_followup.enabled(root,v),'inbox':inbox_auto.enabled(root,v),
            'links':confirm_links.allowed(root),'recheck':recheck.enabled(root,v),'popups':monitoring.settings(root)['popups']}

def status(root,v,*,state=None,backend=None):
    """[(what runs by itself, on, switch)], one per entry in STEPS. switch names the permission its Turn off button withdraws, if it is given."""
    from . import options,service_credentials
    from .auto_email_setup import task_state
    from .autopilot import permitted
    mode=v.pilot();tasks=[(state or task_state)(n)=='on' for n in TASKS];given=_set(root,v)
    try:o=options.load(v);broken=False
    except ValueError:o=options.checked({});broken=True  # the runs stop until the options are saved again
    works={**given,'key':given['key'] and service_credentials.status(root,backend=backend)['valid']}
    words={'emails':f"Send removal emails to companies where you saved a page, up to {o['emails']} a day"+options.on_days(o),
           'followup':'Send one polite follow-up when a company has not answered in time',
           'forms':f"Fill in and send opt-out forms for pages you saved, up to {o['forms']} a day"+options.on_days(o),
           'inbox':'Read answers in your Gmail and update each request',
           'links':'Open the confirmation link a company emails after your request, up to 3 a day',
           'recheck':'Check '+options.often(o).lower()+' whether pages you were removed from are back',
           'key':'Keep the access key for the daily runs working','popups':'Tell you with a Windows pop-up when something needs you'}
    def on(name,job,task):
        held=job and not (permitted(mode,job) and tasks[task]) or broken and job in ('AutoSend','Forms','Recheck')
        return bool(works[name] and all(works[n] for n in NEEDS.get(name,())) and not held)
    return [(words[name],on(name,job,task),name if given[name] else None) for name,job,task in STEPS]

def _clauses(approved,o):
    from . import options
    from .auto_followup import WORDING
    return {
        'emails':f"EMAILS: once a day Centurion SENDS REAL EMAILS from your Gmail, at most {o['emails']}"+options.on_days(o)+(f'. {approved} already approved go first' if approved else '')+'. It asks companies on the automatic list to '
            'remove you, only where you saved a page as yours. You will not see each email first. It gives your name, an email address and, for people-search sites, your city and state.',
        'followup':'FOLLOW-UPS: one email per late company, with your name, email address and, for people-search sites, your city and state: “'+WORDING+'”',
        'forms':f"FORMS: once a day it SENDS OPT-OUT FORMS, at most {o['forms']}"+options.on_days(o)+', only where you saved a page as yours. Each gets only what the form asks: name, and if asked email, address and phone. '
            'A browser window opens while it works. On some forms it also answers that the request is for you and asks to delete or stop selling. It stops at robot checks, legal statements and anything else it does not know, and never sends a form twice.',
        'inbox':'ANSWERS: it reads answers in that Gmail without changing them, and opens the link a company sends to confirm your request, only when Gmail vouches for the sender and the link is on the company’s own site.',
        'recheck':'CHECKS: '+options.often(o).lower()+' it checks each page you asked to be removed.',
        'key':'ACCESS KEY: it saves a key so these runs work without your passphrase, and renews it. Programs in your Windows account could use it to read your details, including your Gmail sign-in, until you revoke it or up to 30 days after you turn this off. Only do this on your own computer.',
        'popups':'Windows pop-ups show counts only.'}

END='Sent emails and forms cannot be taken back. Pause external actions stops all of it at any time.'

def _options(v):
    from . import options
    return options.load(v) if v is not None else options.checked({})

def agreement(approved,v=None):
    return 'Turn on all of these for your own profiles?\n\n'+'\n'.join('• '+t for t in _clauses(approved,_options(v)).values())+'\n\n'+END

def _with(kind):return (*NEEDS.get(kind,()),kind)

def _released(root,v,kind):
    """Other permissions that a change of mode for this step would wake up. They are withdrawn instead."""
    from .autopilot import permitted
    mode=v.pilot();jobs={n:j for n,j,_ in STEPS};given=_set(root,v)
    if all(not jobs[k] or permitted(mode,jobs[k]) for k in _with(kind)):return []
    return [n for n,j in jobs.items() if given[n] and j and not permitted(mode,j) and n not in (*_with(kind),'key','links')]

def agreement_one(root,v,kind,approved,*,keyed):
    """What turning on one step means. keyed: the daily access key already works."""
    from .autopilot import permitted
    from .scheduled_discovery import NAME
    clauses=_clauses(approved,_options(v));kinds=_with(kind);jobs={n:j for n,j,_ in STEPS};lines=[clauses[k] for k in kinds if k!='links']
    if jobs[kind] and kind!='key' and not keyed:lines.append(clauses['key'].replace(', and renews it','')+' It ends after 30 days unless you also turn on keeping it working.')
    if jobs[kind]=='AutoSend' and kind!='emails' and approved:lines.append(f'The daily email run also sends the {approved} emails you already approved.')
    if jobs[kind] and not permitted(v.pilot(),'Discovery') and (root/NAME).is_file():lines.append('The scheduled search you set up before starts again too.')
    return 'Turn this on for your own profiles?\n\n'+'\n'.join('• '+t for t in lines)+'\n\n'+(END if jobs[kind] else '')

def _give(root,v,kind):
    from . import auto_followup,confirm_links,inbox_auto,monitoring,recheck,standing
    if kind in standing.KINDS:standing.allow(root,v,kind,confirmed=True)
    elif kind=='followup':auto_followup.enable(root,v,confirmed=True)
    elif kind=='inbox':inbox_auto.enable(root,v,confirmed=True)
    elif kind=='links':confirm_links.enable(root)
    elif kind=='recheck':recheck.enable(root,v,confirmed=True)
    elif kind=='popups':monitoring.save(root,dict(monitoring.settings(root),popups=True))
    else:raise ValueError('Unknown step')

def turn_on_one(root,v,kind,*,confirmed=False,backend=None):
    """Turn on one step (and what it cannot work without) and nothing else."""
    from . import service_credentials
    from .autopilot import permitted
    if confirmed is not True or kind not in [n for n,_,_ in STEPS]:raise ValueError('Explicit owner consent required')
    job=next(j for n,j,_ in STEPS if n==kind)
    if job:
        v.require_external_actions();service_credentials.enroll_unlocked(root,v.key,confirmed=True,backend=backend)
        for other in _released(root,v,kind):withdraw(root,other)
    for k in _with(kind):_give(root,v,k)
    if job and not permitted(v.pilot(),job):v.pilot('Assisted' if permitted('Assisted',job) else 'Automatic',confirmed=True)  # last, as in turn_on

def turn_on(root,v,*,confirmed=False,backend=None):
    from . import service_credentials
    if confirmed is not True:raise ValueError('Explicit owner consent required')
    v.require_external_actions()
    service_credentials.enroll_unlocked(root,v.key,confirmed=True,backend=backend)
    for kind,_,_ in STEPS:_give(root,v,kind)
    v.pilot('Automatic',confirmed=True)  # last, so nothing is released by a half-finished change

def withdraw(root,switch):
    from . import auto_followup,confirm_links,inbox_auto,monitoring,recheck,standing
    if switch=='followup':auto_followup.disable(root)
    elif switch=='links':confirm_links.disable(root)
    elif switch=='inbox':inbox_auto.disable(root)
    elif switch=='recheck':recheck.disable(root)
    elif switch=='popups':monitoring.save(root,dict(monitoring.settings(root),popups=False))
    else:standing.withdraw(root,switch)

def turn_off(root,v):
    """Hold every scheduled job and withdraw the standing permissions. Emails the owner approved one by one stay approved."""
    from . import auto_followup,standing
    v.pilot('Manual',confirmed=True);auto_followup.disable(root);standing.withdraw(root)

def show(app,v):
    from . import auto_send,options,service_credentials
    from .auto_email_setup import task_state
    from .one_folder import DAILY,launch_job,updater_script
    root=app.core.root
    if not v.active_self_ids():return app.automatic_email_setup()
    d=tk.Toplevel(app.w);d.title(TITLE);d.transient(app.w)
    frame=ttk.Frame(d,padding=16);frame.pack(fill='both',expand=True)
    ttk.Label(frame,text='What Centurion does by itself',font=('Segoe UI',15,'bold')).pack(anchor='w')
    body=ttk.Frame(frame);body.pack(fill='x',pady=8)
    note=tk.StringVar(d)
    ttk.Label(frame,text=YOURS,wraplength=620,justify='left',style='Muted.TLabel').pack(anchor='w',pady=(4,8))
    ttk.Label(frame,textvariable=note,wraplength=620,justify='left',style='Warning.TLabel').pack(anchor='w')
    bar=ttk.Frame(frame);bar.pack(fill='x',pady=(12,0))
    start=ttk.Button(bar,text='Turn on everything',style='Primary.TButton');start.pack(side='left')
    setup=ttk.Button(bar,text='Setup checklist',command=lambda:(d.destroy(),app.automatic_email_setup()));setup.pack(side='left',padx=6)
    choose=ttk.Button(bar,text='Options');choose.pack(side='left')
    stop=ttk.Button(bar,text='Stop everything');stop.pack(side='left',padx=6)
    ttk.Button(bar,text='Close',command=d.destroy).pack(side='right')
    def refresh(text=''):
        for w in body.winfo_children():w.destroy()
        rows=status(root,v);todo=missing(root,v,app.core)
        for i,(what,on,switch) in enumerate(rows):
            ttk.Label(body,text='On' if on else 'Off',width=5,style='Success.TLabel' if on else 'Muted.TLabel').grid(row=i,column=0,sticky='w',pady=3)
            ttk.Label(body,text=what,wraplength=560,justify='left').grid(row=i,column=1,sticky='w',pady=3)
            if switch:ttk.Button(body,text='Turn off',command=lambda s=switch:quiet(s)).grid(row=i,column=2 if on else 3,sticky='e',padx=(12 if on else 6,0))
            if not on:ttk.Button(body,text='Turn on',state='disabled' if todo else 'normal',command=lambda n=STEPS[i][0]:one(n)).grid(row=i,column=2,sticky='e',padx=(12,0))
        note.set(text or ('Finish this first in Setup checklist: '+', '.join(r['title'] for r in todo)+'.' if todo else ''))
        start.configure(state='disabled' if todo or all(on for _,on,_ in rows) else 'normal')
        stop.configure(state='disabled' if v.pilot()=='Manual' else 'normal')
    def go():
        script=updater_script()
        if script is None:return note.set('This copy cannot register daily runs with Windows. Use the installed Centurion app.')
        if not messagebox.askyesno(TITLE,agreement(len(auto_send.pending(root,v)),v),parent=d):return
        try:turn_on(root,v,confirmed=True)
        except Exception:return refresh('Not everything was turned on. Check that external actions are not paused, then try again.')
        try:launch_job(script,'Schedule',DAILY,confirmed=True,**at())
        except Exception:return refresh('The settings are on, but the Windows scheduler window did not open. Click Turn on everything again.')
        app.refresh_mode();refresh('A window is registering the daily runs with Windows. When it closes, click Refresh.')
    def at(job=None):
        """The chosen start time for the scheduler, when there is one."""
        o=options.load(v);time=options.job_time(o,job) if job else o['start']
        return {'at':time} if time else {}
    def one(kind):
        """Turn on a single step. Only the Windows job it needs is registered."""
        jobs=list(dict.fromkeys((j,TASKS[t]) for n,j,t in STEPS if n in _with(kind) and j));script=updater_script()
        if jobs and script is None:return note.set('This copy cannot register daily runs with Windows. Use the installed Centurion app.')
        if not messagebox.askyesno(TITLE,agreement_one(root,v,kind,len(auto_send.pending(root,v)),keyed=service_credentials.status(root)['valid']),parent=d):return
        try:turn_on_one(root,v,kind,confirmed=True)
        except Exception:return refresh('Not turned on. Check that external actions are not paused, then try again.')
        needed=[j for j,t in jobs if task_state(t)!='on']
        try:
            for job in needed:launch_job(script,'Schedule',job,confirmed=True,**at(job))
        except Exception:return refresh('The setting is on, but the Windows scheduler window did not open. Click Turn on again.')
        app.refresh_mode();refresh('A window is registering the daily run with Windows. When it closes, click Refresh.' if needed else 'Turned on.')
    def choices():
        def back():
            if d.winfo_exists():refresh();d.grab_set()
        options.dialog(app,v,closed=back)
    def quiet(switch):
        withdraw(root,switch);app.refresh_mode();refresh('Turned off.')
    def halt():
        if not messagebox.askyesno(TITLE,'Hold all scheduled emails, mail reading and page checks? Emails you approved stay approved but are not sent by the daily run.',parent=d):return
        turn_off(root,v);app.refresh_mode();refresh('Everything scheduled is held. A step already in progress may finish.')
    again=ttk.Button(bar,text='Refresh',command=refresh);again.pack(side='right',padx=6)
    start.configure(command=go);choose.configure(command=choices);stop.configure(command=halt)
    d.bind('<Escape>',lambda _:d.destroy());refresh();d.grab_set();d.focus_set()
    return d
