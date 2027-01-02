"""Records and breaches: guided official and free lookups the owner runs in their own browser.

Only fixed public pages are opened, with no profile data in the address. Centurion records what the owner says they saw and
when to look again. It does not search or read the pages itself. The one exception is email_breach.py, off by default.
"""
import tkinter as tk
from datetime import datetime,timezone
from tkinter import messagebox,ttk
from .address_variants import parse
from .discovery import values
from .exposure import active_self
from .removal import stamp
from .service_cases import FIXED_TARGETS,OUTCOMES,ServiceCases
from .services import service

TITLE='Records and breaches'
# Extra or more direct pages than the reviewed guide: check id -> ((button, address), ...)
LINKS={
    'records-google-results':(('Open Results about you','https://myactivity.google.com/results-about-you'),('How it works',FIXED_TARGETS['records-google-results'])),
    'records-google-alerts':(('Open Google Alerts','https://www.google.com/alerts'),('How it works',FIXED_TARGETS['records-google-alerts'])),
    'records-breach':(('Check an email',FIXED_TARGETS['records-breach']),('Turn on alerts','https://haveibeenpwned.com/NotifyMe')),
    'records-usernames':(('Open WhatsMyName',FIXED_TARGETS['records-usernames']),),
    'records-images':(('Google Lens',FIXED_TARGETS['records-images']),('TinEye','https://tineye.com/'),('Yandex Images','https://yandex.com/images/')),
    'records-archive':(('Open Wayback Machine',FIXED_TARGETS['records-archive']),),
    'records-domain':(('crt.sh',FIXED_TARGETS['records-domain']),('Shodan','https://www.shodan.io/'),('Censys','https://platform.censys.io/')),
}
STATE_LINKS={
    ('records-court','PA'):('Pennsylvania court search','https://ujsportal.pacourts.us/CaseSearch'),
    ('records-voter','PA'):('Pennsylvania voter status','https://www.pavoterservices.pa.gov/Pages/voterregistrationstatus.aspx'),
}
CHECKS=('records-google-results','records-google-alerts','records-breach','records-court','records-federal','records-property',
        'records-voter','records-usernames','records-images','records-archive','records-domain')
FOUND={
    'records-breach':'Change that password everywhere you used it, turn on two-factor sign-in, then track the steps with Breach remediation on Privacy services.',
    'records-google-results':'Ask Google to hide the result there, then add the page itself with Search for me. Hiding a result does not remove the page.',
    'records-google-alerts':'Add the page with Search for me if it is about you.',
    'records-usernames':'Close accounts you no longer use. Account cleanup on Privacy services tracks them and can import a CSV of the results.',
    'records-images':'Ask the site showing the picture to remove it. Custom URL removal on Exposure review can track that.',
    'records-archive':'Ask the Internet Archive to exclude the page. It decides each request.',
    'records-domain':'Fix what is exposed with your host or registrar. Turn on WHOIS privacy if your name shows.',
}
OFFICIAL='Official records usually cannot be deleted with an opt-out. Ask the office whether sealing, expungement, redaction or an address confidentiality program applies to you.'
STATUS={'none':'Not checked','clear':'Checked, nothing new','found':'Follow up','other':'In progress'}

def links(check,profile):
    """Fixed buttons for one check, with a state page first when the profile has an address there."""
    states=[]
    for value in values(profile['attributes'],'addresses'):
        parsed=parse(value)
        if parsed and parsed[5] not in states:states.append(parsed[5])
    direct=[STATE_LINKS[check,s] for s in states if (check,s) in STATE_LINKS]
    return tuple(direct)+LINKS.get(check,(('Find the official page',service(check).guide_url),))

def snapshot(root,vault,profile_id,*,now=None,checks=CHECKS):
    now=now or datetime.now(timezone.utc);t=stamp(now)
    active_self(vault,profile_id)
    cases={}
    if (root/'exposures.vault').is_file():
        store=ServiceCases(root,vault)
        for row in store.list(now,profile_id=profile_id):
            if row['service_id'] in checks:cases[row['service_id']]=row
    result=[]
    for check in checks:
        row=cases.get(check);state=row['state'] if row else None
        status='none' if not row or state=='planned' else 'clear' if state==OUTCOMES[service(check).scope] else 'found' if state in ('review_required','recurrence') else 'other'
        result.append({'id':check,'case':row['id'] if row else None,'status':status,'next':row['next_review'] if row and status!='none' else None,
                       'due':bool(row and status!='none' and row['next_review']<=t)})
    return result

def record(root,vault,profile_id,check,found,*,attested=False,now=None):
    """Store only that a lookup was done, what kind of outcome it had and when to look again."""
    if attested is not True or type(found) is not bool or check not in CHECKS:raise ValueError('Actual lookup confirmation required')
    now=now or datetime.now(timezone.utc)
    row=next(r for r in snapshot(root,vault,profile_id,now=now) if r['id']==check)
    if found and row['status']=='found':return 'review_required'
    store=ServiceCases(root,vault)
    case=row['case'] or store.add(profile_id,check,FIXED_TARGETS[check],confirmed=True,now=now)
    return store.record(case,'review_required' if found else OUTCOMES['records_review'],attested=True,now=now)

def dialog(app):
    def show(v):
        from .first_listing import own_profile
        profile=own_profile(app,v,TITLE)
        if profile is None:return
        person=active_self(v,profile);root=app.core.root
        d=tk.Toplevel(app.w);d.title(TITLE);d.geometry('1000x660');d.minsize(880,580);d.transient(app.w)
        frame=ttk.Frame(d,padding=16);frame.pack(fill='both',expand=True)
        bar=ttk.Frame(frame);bar.pack(side='bottom',fill='x',pady=(8,0))
        ttk.Label(frame,text='Check records, breaches and alerts',font=('Segoe UI',15,'bold')).pack(anchor='w')
        ttk.Label(frame,text='Each check opens a public page in your browser, and you do the search there. Centurion sends nothing about you and '
                  'cannot see the result, so record what you found. Only the optional check inside Centurion, off until you turn it on, sends an email address.',wraplength=940).pack(anchor='w',pady=6)
        count=tk.StringVar(d);ttk.Label(frame,textvariable=count).pack(anchor='w',pady=(0,4))
        tree=app.tree(frame,[('Check',380),('Status',220),('Look again',160),('Due',70)])
        detail=tk.StringVar(d,value='Select a check to see what to do.')
        ttk.Label(frame,textvariable=detail,wraplength=940).pack(anchor='w',pady=8)
        opens=ttk.Frame(frame);opens.pack(fill='x')
        message=tk.StringVar(d);ttk.Label(frame,textvariable=message,style='Warning.TLabel',wraplength=940).pack(anchor='w',pady=6)
        clear=ttk.Button(bar,text='Nothing new',state='disabled');clear.pack(side='left',padx=4)
        found=ttk.Button(bar,text='Found something',state='disabled');found.pack(side='left',padx=4)
        ttk.Button(bar,text='Close',command=d.destroy).pack(side='right',padx=4)
        bar.lift()
        def visit(label,url):
            if app.core.is_paused():return message.set('External actions are paused. Use Resume external actions on Removal plan first.')
            v.require_external_actions()
            import webbrowser
            webbrowser.open(url);message.set(label+' opened in your browser. Come back here and record what you found.')
        def refresh():
            chosen=app.selected(tree);tree.delete(*tree.get_children())
            rows=snapshot(root,v,profile);due=sum(r['due'] for r in rows)
            count.set(f"{sum(r['status']!='none' for r in rows)} of {len(rows)} checked, {due} due again.")
            for row in rows:
                tree.insert('','end',iid=row['id'],values=(service(row['id']).name,STATUS[row['status']],row['next'][:10] if row['next'] else '—','Yes' if row['due'] else 'No'))
            if chosen:tree.selection_set(chosen)
        def select(_event=None):
            check=app.selected(tree)
            for w in opens.winfo_children():w.destroy()
            for w in (clear,found):w.configure(state='normal' if check else 'disabled')
            if not check:return
            text=service(check).instruction
            if tree.set(check,'Status')==STATUS['found']:text+='\n\nYou found something here. '+FOUND.get(check,OFFICIAL)
            detail.set(text)
            for label,url in links(check,person):
                ttk.Button(opens,text=label,command=lambda a=label,b=url:visit(a,b)).pack(side='left',padx=4)
            if check=='records-breach':
                from .email_breach import window
                ttk.Button(opens,text='Check inside Centurion',command=lambda:window(app,v,profile,d)).pack(side='left',padx=4)
        def save(something):
            check=app.selected(tree)
            if not check or not messagebox.askyesno(TITLE,'Did you do this check yourself and '+('find something about you?' if something else 'find nothing new?'),parent=d):return
            try:record(root,v,profile,check,something,attested=True)
            except Exception:return message.set('Not saved. Close this window and try again.')
            refresh();message.set('Saved. '+(FOUND.get(check,OFFICIAL)+' Look again in 7 days.' if something else 'Centurion reminds you to look again in 30 days.'))
        clear.configure(command=lambda:save(False));found.configure(command=lambda:save(True))
        tree.bind('<<TreeviewSelect>>',select);d.bind('<Escape>',lambda _:d.destroy())
        refresh();d.grab_set();tree.focus_set();tree.selection_set(CHECKS[0]);tree.focus(CHECKS[0])
    app.with_vault(show)
