"""Automate everything: one screen that turns on every daily job after one clear agreement. See docs/hands-off.md.

Each job keeps its own limits, settings file and off switch. Nothing here sends, reads or opens anything by itself.
"""
import tkinter as tk
from tkinter import messagebox,ttk

TITLE='Automate everything'
NEEDED=('profile','running','gmail','key')
TASKS=('PrivacyGuardian-AutoSend','PrivacyGuardian-InboxAuto','PrivacyGuardian-Recheck')
YOURS=('Centurion still leaves these to you: saying which pages are about you, approving each first email, human checks and ID requests on forms, '
       'replies it cannot read, and renewing the daily access key every 30 days.')

def missing(root,v,core,*,backend=None):
    """Setup steps that have to be finished first, in order."""
    from .auto_email_setup import steps
    return [r for r in steps(root,v,core,backend=backend,task='on') if r['key'] in NEEDED and r['state']!='done']

def status(root,v,*,state=None):
    """[(what runs by itself, on)]. Reads local settings and asks Windows about the three tasks."""
    from . import auto_followup,inbox_auto,monitoring,recheck
    from .auto_email_setup import task_state
    from .autopilot import permitted
    mode=v.pilot();tasks=[(state or task_state)(n)=='on' for n in TASKS]
    def on(job,task,setting=True):return bool(permitted(mode,job) and tasks[task] and setting)
    return [('Send the emails you approved, up to 3 a day',on('AutoSend',0)),
            ('Send one polite follow-up when a company has not answered in time',on('AutoSend',0,auto_followup.enabled(root,v) and inbox_auto.enabled(root,v))),
            ('Read answers in your Gmail and update each request',on('Inbox',1,inbox_auto.enabled(root,v))),
            ('Check monthly whether pages you were removed from are back',on('Recheck',2,recheck.enabled(root,v))),
            ('Tell you with a Windows pop-up when something needs you',monitoring.settings(root)['popups'])]

def agreement(approved):
    from .auto_followup import WORDING
    return ('Turn on all of these for your own profiles?\n\n'
            '• Once a day Centurion SENDS REAL EMAILS from your Gmail: at most 3, only removal requests you approved'+(f' ({approved} approved now)' if approved else '')+
            ', plus one follow-up to a company on the automatic list that is late.\n'
            '• You will not see each follow-up first. It gives the same name, email and city as the first request, and says: “'+WORDING+'”\n'
            '• Once a day it reads answers in that Gmail without changing them, and opens only confirmation links on a reviewed company address.\n'
            '• Once a month it checks each page you asked to be removed.\n'
            '• Windows pop-ups show counts only.\n\n'
            'This runs while you are signed in to Windows. Pause external actions stops it at any time.')

def turn_on(root,v,*,confirmed=False):
    from . import auto_followup,inbox_auto,monitoring,recheck
    if confirmed is not True:raise ValueError('Explicit owner consent required')
    v.require_external_actions()
    inbox_auto.enable(root,v,confirmed=True);recheck.enable(root,v,confirmed=True);auto_followup.enable(root,v,confirmed=True)
    monitoring.save(root,dict(monitoring.settings(root),popups=True))
    v.pilot('Automatic',confirmed=True)  # last, so nothing is released by a half-finished change

def turn_off(root,v):
    """Hold every scheduled job. Approvals and settings stay, except the standing permission for follow-ups."""
    from . import auto_followup
    v.pilot('Manual',confirmed=True);auto_followup.disable(root)

def show(app,v):
    from . import auto_followup,auto_send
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
    follow=ttk.Button(bar,text='Stop automatic follow-ups');follow.pack(side='left')
    stop=ttk.Button(bar,text='Stop everything');stop.pack(side='left',padx=6)
    ttk.Button(bar,text='Close',command=d.destroy).pack(side='right')
    def refresh(text=''):
        for w in body.winfo_children():w.destroy()
        rows=status(root,v)
        for i,(what,on) in enumerate(rows):
            ttk.Label(body,text='On' if on else 'Off',width=5,style='Success.TLabel' if on else 'Muted.TLabel').grid(row=i,column=0,sticky='w',pady=3)
            ttk.Label(body,text=what,wraplength=560,justify='left').grid(row=i,column=1,sticky='w',pady=3)
        todo=missing(root,v,app.core)
        note.set(text or ('Finish this first in Setup checklist: '+', '.join(r['title'] for r in todo)+'.' if todo else ''))
        start.configure(state='disabled' if todo or all(on for _,on in rows) else 'normal')
        follow.configure(state='normal' if auto_followup.enabled(root,v) else 'disabled')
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
    def quiet():
        auto_followup.disable(root);refresh('Automatic follow-ups are off. Check back shows each late company again.')
    def halt():
        if not messagebox.askyesno(TITLE,'Hold all scheduled emails, mail reading and page checks? Emails you approved stay approved but are not sent by the daily run.',parent=d):return
        turn_off(root,v);app.refresh_mode();refresh('Everything scheduled is held. A step already in progress may finish.')
    again=ttk.Button(bar,text='Refresh',command=refresh);again.pack(side='right',padx=6)
    start.configure(command=go);follow.configure(command=quiet);stop.configure(command=halt)
    d.bind('<Escape>',lambda _:d.destroy());refresh();d.grab_set();d.focus_set()
    return d
