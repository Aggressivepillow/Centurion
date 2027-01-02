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

def status(root,v,*,state=None,backend=None):
    """[(what runs by itself, on, switch)]. switch names the permission its Turn off button withdraws, if it has one."""
    from . import auto_followup,confirm_links,inbox_auto,monitoring,recheck,service_credentials,standing
    from .auto_email_setup import task_state
    from .autopilot import permitted
    mode=v.pilot();tasks=[(state or task_state)(n)=='on' for n in TASKS]
    def on(job,task,setting=True):return bool(permitted(mode,job) and tasks[task] and setting)
    given={k:standing.allowed(root,v,k) for k in standing.KINDS};follow=auto_followup.enabled(root,v)
    def switch(name,is_set):return name if is_set else None
    return [('Send removal emails to companies where you saved a page, up to 3 a day',on('AutoSend',0,given['emails']),switch('emails',given['emails'])),
            ('Send one polite follow-up when a company has not answered in time',on('AutoSend',0,follow and inbox_auto.enabled(root,v)),switch('followup',follow)),
            ('Fill in and send opt-out forms for pages you saved, up to 5 a day',on('Forms',3,given['forms']),switch('forms',given['forms'])),
            ('Read answers in your Gmail and update each request',on('Inbox',1,inbox_auto.enabled(root,v)),None),
            ('Open the confirmation link a company emails after your request, up to 3 a day',on('Inbox',1,inbox_auto.enabled(root,v) and confirm_links.allowed(root)),switch('links',confirm_links.allowed(root))),
            ('Check monthly whether pages you were removed from are back',on('Recheck',2,recheck.enabled(root,v)),None),
            ('Keep the access key for the daily runs working',on('AutoSend',0,given['key'] and service_credentials.status(root,backend=backend)['valid']),switch('key',given['key'])),
            ('Tell you with a Windows pop-up when something needs you',monitoring.settings(root)['popups'],None)]

def agreement(approved):
    from .auto_followup import WORDING
    return ('Turn on all of these for your own profiles?\n\n'
            '• EMAILS: once a day Centurion SENDS REAL EMAILS from your Gmail, at most 3'+(f'. {approved} already approved go first' if approved else '')+'. It asks companies on the automatic list to '
            'remove you, only where you saved a page as yours. You will not see each email first. It gives your name, an email address and, for people-search sites, your city and state.\n'
            '• FOLLOW-UPS: one per late company, with the same details: “'+WORDING+'”\n'
            '• FORMS: once a day it SENDS OPT-OUT FORMS, at most 5, only where you saved a page as yours. Each gets only what the form asks: name, and if asked email, address and phone. '
            'A browser window opens while it works. On some forms it also answers that the request is for you and asks to delete or stop selling. It stops at robot checks, legal statements and anything else it does not know, and never sends a form twice.\n'
            '• ANSWERS: it reads answers in that Gmail without changing them, and opens the link a company sends to confirm your request, only when Gmail vouches for the sender and the link is on the company’s own site.\n'
            '• CHECKS: once a month it checks each page you asked to be removed.\n'
            '• ACCESS KEY: it saves a key so these runs work without your passphrase, and renews it. Programs in your Windows account could use it to read your details, including your Gmail sign-in, until you revoke it or up to 30 days after you turn this off. Only do this on your own computer.\n'
            '• Windows pop-ups show counts only.\n\n'
            'Sent emails and forms cannot be taken back. Pause external actions stops all of it at any time.')

def turn_on(root,v,*,confirmed=False,backend=None):
    from . import auto_followup,confirm_links,inbox_auto,monitoring,recheck,service_credentials,standing
    if confirmed is not True:raise ValueError('Explicit owner consent required')
    v.require_external_actions()
    service_credentials.enroll_unlocked(root,v.key,confirmed=True,backend=backend)
    confirm_links.enable(root);inbox_auto.enable(root,v,confirmed=True);recheck.enable(root,v,confirmed=True);auto_followup.enable(root,v,confirmed=True)
    for kind in standing.KINDS:standing.allow(root,v,kind,confirmed=True)
    monitoring.save(root,dict(monitoring.settings(root),popups=True))
    v.pilot('Automatic',confirmed=True)  # last, so nothing is released by a half-finished change

def withdraw(root,switch):
    from . import auto_followup,confirm_links,standing
    if switch=='followup':auto_followup.disable(root)
    elif switch=='links':confirm_links.disable(root)
    else:standing.withdraw(root,switch)

def turn_off(root,v):
    """Hold every scheduled job and withdraw the standing permissions. Emails the owner approved one by one stay approved."""
    from . import auto_followup,standing
    v.pilot('Manual',confirmed=True);auto_followup.disable(root);standing.withdraw(root)

def show(app,v):
    from . import auto_send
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
    stop=ttk.Button(bar,text='Stop everything');stop.pack(side='left',padx=6)
    ttk.Button(bar,text='Close',command=d.destroy).pack(side='right')
    def refresh(text=''):
        for w in body.winfo_children():w.destroy()
        rows=status(root,v)
        for i,(what,on,switch) in enumerate(rows):
            ttk.Label(body,text='On' if on else 'Off',width=5,style='Success.TLabel' if on else 'Muted.TLabel').grid(row=i,column=0,sticky='w',pady=3)
            ttk.Label(body,text=what,wraplength=560,justify='left').grid(row=i,column=1,sticky='w',pady=3)
            if switch:ttk.Button(body,text='Turn off',command=lambda s=switch:quiet(s)).grid(row=i,column=2,sticky='e',padx=(12,0))
        todo=missing(root,v,app.core)
        note.set(text or ('Finish this first in Setup checklist: '+', '.join(r['title'] for r in todo)+'.' if todo else ''))
        start.configure(state='disabled' if todo or all(on for _,on,_ in rows) else 'normal')
        stop.configure(state='disabled' if v.pilot()=='Manual' else 'normal')
    def go():
        script=updater_script()
        if script is None:return note.set('This copy cannot register daily runs with Windows. Use the installed Centurion app.')
        if not messagebox.askyesno(TITLE,agreement(len(auto_send.pending(root,v))),parent=d):return
        try:turn_on(root,v,confirmed=True)
        except Exception:return refresh('Not everything was turned on. Check that external actions are not paused, then try again.')
        try:launch_job(script,'Schedule',DAILY,confirmed=True)
        except Exception:return refresh('The settings are on, but the Windows scheduler window did not open. Click Turn on everything again.')
        app.refresh_mode();refresh('A window is registering the daily runs with Windows. When it closes, click Refresh.')
    def quiet(switch):
        withdraw(root,switch);refresh('Turned off. Centurion asks you about these again.')
    def halt():
        if not messagebox.askyesno(TITLE,'Hold all scheduled emails, mail reading and page checks? Emails you approved stay approved but are not sent by the daily run.',parent=d):return
        turn_off(root,v);app.refresh_mode();refresh('Everything scheduled is held. A step already in progress may finish.')
    again=ttk.Button(bar,text='Refresh',command=refresh);again.pack(side='right',padx=6)
    start.configure(command=go);stop.configure(command=halt)
    d.bind('<Escape>',lambda _:d.destroy());refresh();d.grab_set();d.focus_set()
    return d
