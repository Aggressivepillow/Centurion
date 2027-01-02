"""Do today's work: one window with what needs the owner today, in order, and one bar for where requests stand.

It only reads local records until a button is clicked. Each button opens the screen that already does that job, so every
approval, question and pause rule there still applies. See docs/todays-work.md.
"""
import os
import tkinter as tk
from tkinter import messagebox,ttk

TITLE="Do today's work"
# (key, legend, colour) from left to right in the bar.
PARTS=(('removed','Seen gone','#2fbf71'),('claims','Broker outcome','#9277bd'),('waiting','Waiting','#4a90d9'),
       ('needs','Needs you','#e0a52f'),('unsent','Not sent yet','#6b7280'))

def standing(found,emails,manual):
    """Counts for the bar, from Check back rows and Next steps rows."""
    from .check_back import GONE
    from .search_flow import TODO
    groups={}
    for row in found.values():
        req=row['request']
        groups.setdefault((req['kind'],req['key']),[]).append(row)
    counts=dict(removed=0,needs=0,waiting=0,unsent=0)
    for rows in groups.values():
        if any(r['now'] for r in rows):key='needs'
        elif all(r['listing']==GONE for r in rows):key='removed'
        elif rows[0]['request']['state'] in ('completion_claimed','provider_claimed'):key='claims'
        else:key='waiting'
        counts[key]=counts.get(key,0)+1
    counts['unsent']=sum(r.get('kind')!='reply' and r['status'] in (TODO,'Approved, not sent yet')
                         for r in [*emails.values(),*manual.values()])
    return counts

def needing(count):return f"{count} need{'s' if count==1 else ''} you"

def headline(counts):
    claims=counts.get('claims',0)
    sent=claims+counts['removed']+counts['waiting']+counts['needs']
    if not sent and not counts['unsent']:return 'Nothing to show yet.'
    return (f"{sent} asked: {counts['removed']} removed, {counts['waiting']} waiting, {needing(counts['needs'])}. "
            + (f"{claims} broker outcome{'' if claims==1 else 's'}. " if claims else '') + f"{counts['unsent']} not sent yet.")

def tasks(*,paused,saved,monthly_search,replies_to_read,replies,approved,proven,unapproved,gmail,forms,due):
    """Today's jobs, most useful first, as (key, sentence, button). Only what has something to do."""
    def n(count,one,many):return str(count)+' '+(one if count==1 else many)
    if paused:return [('resume','Centurion is paused, so nothing can be sent or opened.','Resume')]
    out=[]
    if not saved:out.append(('search','Look for pages about you.','Start searching'))
    elif monthly_search:out.append(('search','Do the monthly search for new listings.','Start searching'))
    if replies_to_read:out.append(('inbox','Check your mail for answers from companies.','Check replies'))
    if replies:out.append(('replies','Read '+n(replies,'reply','replies')+' that Centurion could not sort.','Read replies'))
    if approved:
        out.append(('send','Send '+n(approved,'email','emails')+' you already approved.','Send now') if proven else
                   ('setup',n(approved,'approved email goes','approved emails go')+' out with the daily run.','Setup checklist'))
    if unapproved:
        out.append(('approve','Read and approve '+n(unapproved,'new email','new emails')+'.','Read emails') if gmail else
                   ('setup','Connect your Gmail to send '+n(unapproved,'email','emails')+'.','Setup checklist'))
    if forms:out.append(('forms','Review '+n(forms,'manual step','manual steps')+' for forms or replies.','Review steps'))
    if due:out.append(('check','Check back on '+n(due,'request that is','requests that are')+' due.','Check back'))
    return out

def gather(app,v,profile):
    from . import auto_send,by_hand,check_back,inbox_auto,search_flow,search_memory
    from .oauth_store import OAuthStore
    core=app.core;paused=core.is_paused()
    emails,manual=search_flow.steps(app,v,profile)
    found=check_back.rows(core,v,profile)
    try:approved=len(auto_send.pending(core.root,v))
    except (ValueError,TypeError,KeyError,OSError):approved=0
    gmail=False
    if not paused:
        try:gmail=OAuthStore(core.root,v).read('gmail') is not None
        except Exception:pass  # Setup checklist explains an unreadable sign-in.
    proven=approved and gmail and auto_send.proven(core.delivery)
    jobs=tasks(paused=paused,saved=bool(emails or manual or any(r['exposure'] for r in found.values())),monthly_search=search_memory.due(core.root),
        replies_to_read=gmail and inbox_auto.enabled(core.root,v),replies=len(inbox_auto.pending_reviews(core.delivery,v)),
        approved=approved,proven=proven,
        unapproved=sum(r['status']==search_flow.TODO for r in emails.values()),gmail=gmail,
        forms=len(by_hand.waiting(manual)),due=sum(r['now'] for r in found.values()))
    from .standing import sends_first_emails
    if sends_first_emails(core.root,v):jobs=[j for j in jobs if j[0]!='approve']
    mode=v.pilot()
    if mode in ('Manual','Assisted'):
        jobs=[('pilot','You have approved email waiting. Choose Send approved in Autopilot.','Open Autopilot')
              if k=='setup' and approved and not proven and 'daily run' in text else (k,text,label) for k,text,label in jobs]
    if mode in ('Automatic','Assisted'):
        from .automation_dashboard import _status,_when
        from datetime import datetime,timedelta,timezone
        last=_status(core.root,inbox_auto.STATUS) or {}
        at=_when(last.get('checked_at'))
        if at and last.get('status')=='ok' and not last.get('unreadable') and timedelta(0)<=datetime.now(timezone.utc)-at<timedelta(days=1):
            jobs=[job for job in jobs if job[0]!='inbox']
        if mode=='Automatic' and not core.is_paused():
            from .autopilot import diagnostics
            if not any(task=='AutoSend' for task,_ in diagnostics(core.root,mode)):
                jobs=[job for job in jobs if job[0]!='send' and 'daily run' not in job[1]]
    if mode=='Custom' and not paused and gmail and (emails or manual or found):
        # Offered until the owner has chosen any mode, and always last.
        jobs.append(('automate','Let Centurion send, read answers and check back by itself.','Automate everything'))
    return jobs,standing(found,emails,manual)

def draw(canvas,counts):
    canvas.delete('all')
    width=max(canvas.winfo_width(),int(canvas['width']));height=int(canvas['height']);total=sum(counts.values());x=0
    canvas.create_rectangle(0,0,width,height,fill='#374151',width=0)
    for key,_,colour in PARTS:
        if not counts.get(key):continue
        right=x+width*counts[key]/total
        canvas.create_rectangle(x,0,right,height,fill=colour,width=0,tags=key);x=right

def check_replies(app,v,parent):
    from . import inbox_auto,waiting
    try:r=waiting.run(parent,'Checking your mail for answers. This can take a minute.',lambda:inbox_auto.run_with_vault(app.core.root,v))
    except Exception:
        return messagebox.showerror(TITLE,'Your mail could not be checked. Open Setup checklist and reconnect Gmail.',parent=parent)
    messagebox.showinfo(TITLE,f"Recorded {r['recorded']} new {'answer' if r['recorded']==1 else 'answers'}. {needing(r['needs_owner'])} to read {'it' if r['needs_owner']==1 else 'them'}.",parent=parent)

def act(app,v,profile,key,d):
    """Run one job. Returns False when the job takes over and this window should close."""
    from . import auto_email_setup,by_hand,check_back,search_flow
    child=None
    if key=='automate':d.destroy();app.automate_everything();return False
    if key=='pilot':d.destroy();app.autopilot();return False
    if key=='search':d.destroy();app.search_for_me();return False
    if key=='setup':d.destroy();app.automatic_email_setup();return False
    if key=='replies':d.destroy();app.automatic_inbox_handling();return False
    if key=='resume':app.change_pause(False)
    elif key=='inbox':check_replies(app,v,d)
    elif key=='send':auto_email_setup.send_all(app,v)
    elif key=='approve':child=search_flow.dialog(app,v,profile)
    elif key=='forms':child=by_hand.dialog(app,v,profile)
    elif key=='check':child=check_back.dialog(app,v,profile)
    if child is not None and child.winfo_exists():app.w.wait_window(child)
    return True

def dialog(app,v,profile):
    from .monitoring import save,settings
    d=tk.Toplevel(app.w);d.title(TITLE);d.geometry('760x560');d.minsize(720,520);d.transient(app.w)
    frame=ttk.Frame(d,padding=16);frame.pack(fill='both',expand=True)
    bottom=ttk.Frame(frame);bottom.pack(side='bottom',fill='x',pady=(10,0))
    ttk.Label(frame,text=TITLE,font=('Segoe UI',15,'bold')).pack(anchor='w')
    head=tk.StringVar(d);ttk.Label(frame,textvariable=head,wraplength=700).pack(anchor='w',pady=(6,4))
    bar=tk.Canvas(frame,width=700,height=22,highlightthickness=0);bar.pack(fill='x')
    legend=ttk.Frame(frame);legend.pack(anchor='w',pady=(4,12))
    for _,label,colour in PARTS:
        tk.Label(legend,width=2,bg=colour).pack(side='left')
        ttk.Label(legend,text=label).pack(side='left',padx=(4,14))
    listing=ttk.Frame(frame);listing.pack(fill='both',expand=True)
    start=ttk.Button(frame,style='Primary.TButton');start.pack(anchor='w',pady=(8,0))
    counts={}
    def run(key):
        if not act(app,v,profile,key,d) or not d.winfo_exists():return
        # A job's window can lead on to another one; wait for that too before taking the screen back.
        while d.winfo_exists() and (other:=d.grab_current()) not in (None,d):app.w.wait_window(other)
        if not d.winfo_exists():return
        d.grab_set();refresh()
    def refresh():
        jobs,found=gather(app,v,profile);counts.clear();counts.update(found)
        head.set(headline(counts));d.update_idletasks();draw(bar,counts)
        for w in listing.winfo_children():w.destroy()
        for row,(key,text,button) in enumerate(jobs):
            ttk.Label(listing,text=f'{row+1}. {text}',wraplength=520,justify='left').grid(row=row,column=0,sticky='w',pady=4)
            ttk.Button(listing,text=button,command=lambda k=key:run(k)).grid(row=row,column=1,sticky='e',padx=(12,0),pady=3)
        listing.columnconfigure(0,weight=1)
        if jobs:
            if not start.winfo_manager():start.pack(anchor='w',pady=(8,0))
            start.configure(text='Start with number 1',command=lambda k=jobs[0][0]:run(k))
        else:
            start.pack_forget()
            ttk.Label(listing,text='You are done for today. Nothing needs you.').grid(row=0,column=0,sticky='w')
    bar.bind('<Configure>',lambda _:counts and draw(bar,counts))
    # Both are off until ticked: pop-ups replace the small reminder window, and the report is a new file each month.
    prefs=settings(app.core.root)
    boxes={k:tk.BooleanVar(d,prefs[k]) for k in ('popups','monthly')}
    def keep():
        try:save(app.core.root,dict(settings(app.core.root),**{k:b.get() for k,b in boxes.items()}))
        except OSError:return messagebox.showerror(TITLE,'Could not save that setting.',parent=d)
        if boxes['monthly'].get():report()
    def report():
        from . import monthly_summary
        try:monthly_summary.ready(app.core,v,profile)
        except Exception:pass  # Reports > Export monthly progress shows what is wrong.
        open_report.configure(state='normal' if monthly_summary.latest() else 'disabled')
    def opened():
        from . import monthly_summary
        path=monthly_summary.latest()
        if path:os.startfile(path)
    ttk.Checkbutton(bottom,text='Windows pop-ups from the daily runs',variable=boxes['popups'],command=keep).pack(anchor='w')
    ttk.Checkbutton(bottom,text='Save a progress report each month',variable=boxes['monthly'],command=keep).pack(anchor='w')
    row=ttk.Frame(bottom);row.pack(fill='x',pady=(6,0))
    open_report=ttk.Button(row,text='Open last report',command=opened,state='disabled');open_report.pack(side='left')
    ttk.Button(row,text='Close',command=d.destroy).pack(side='right')
    if prefs['monthly']:report()
    else:
        from . import monthly_summary
        if monthly_summary.latest():open_report.configure(state='normal')
    d.bind('<Escape>',lambda _:d.destroy());refresh();d.grab_set();d.focus_set()
    return d

def show(app):
    from .first_listing import own_profile
    def run(v):
        profile=own_profile(app,v,TITLE)
        if profile is not None:dialog(app,v,profile)
    app.with_vault(run)
