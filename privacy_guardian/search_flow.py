"""Next steps after Search for me: email the companies that accept it, and one list of the rest to do by hand.

Nothing is sent here. Approving uses auto_send's own exact-message approvals, so its caps, duplicate guard, pause and
expiry apply unchanged. Web forms are opened for the owner, who fills them in and records having sent them.
"""
import tkinter as tk
from datetime import date
from tkinter import messagebox,ttk
from .exposure import active_self
from .local_storage import reading
from .operations import PROCEDURES as FORMS
from .outbound import PROCEDURES as EMAILS
from .expanded_routes import EMAIL_NOTES
from .planning import DO_FIRST,PLANNING_ROUTES,first_rank
from .research_handoff import lead
from .service_cases import ServiceCases
from . import reply_sort

TITLE='Next steps'
TODO,SENT,DONE,CHECK,ALONE='To do','Sent, waiting','Site says done','Check the reply','You leave it alone'
FORM_STATES={'submitted':SENT,'acknowledged':SENT,'completion_claimed':DONE,'manual_review':CHECK}
CASE_STATES={'submitted':SENT,'provider_claimed':DONE,'review_required':CHECK,'observed_listing_absent':DONE}
EMAIL_STATES={'smtp_accepted':SENT,'delivery_uncertain':'Unclear, do not resend','reserved':'Unclear, do not resend','completion_claimed':DONE,'acknowledged':SENT,'followup_reserved':SENT}
NO_SEARCH=('Companies without a public search page are separate. They may hold nothing about you, and an email gives them your name and '
           'email address either way.')

@reading()
def saved(app,v,profile):
    """This profile's saved pages: [(broker, listing record)]. Pages last seen as gone are left out."""
    if not (app.core.root/'exposures.vault').is_file():return []
    ledger=app.core.exposure_ledger(v);brokers={b.id:b for b in app.core.registry.list()}
    rows=[ledger.get(r['id']) for r in ledger.list(v)]
    return [(brokers[d['broker_id']],d) for d in rows if d['profile_id']==profile and d['broker_id'] in brokers and d['state']!='operator_observed_absent']

def _fresh(value,today):return 0<=(today-date.fromisoformat(value)).days<=90

@reading()
def steps(app,v,profile,*,today=None):
    """Split saved pages into (emails, by hand). One row per company request, however many pages it covers."""
    from . import auto_forms,auto_send,options
    today=today or date.today();emails={};manual={}
    sent={r['procedure_id']:r['state'] for r in app.core.delivery.list() if r['profile_id']==profile}
    try:approved={a['procedure_id'] for a in auto_send.pending(app.core.root,v) if a['profile_id']==profile}
    except ValueError:approved=set()
    tracked={r['procedure_id']:r for r in app.core.operations.status()['cases']}
    service=ServiceCases(app.core.root,v);cases={}
    for r in service.list(profile_id=profile):
        if r['service_id']=='broker-form':case=service.get(r['id']);cases[case['target']]=dict(case,id=r['id'])
    for broker,data in saved(app,v,profile):
        kind,pid=PLANNING_ROUTES.get(broker.domain,(None,None))
        if kind=='email' and pid in auto_send.DESTINATIONS and _fresh(EMAILS[pid]['reviewed'],today):
            row=emails.setdefault(pid,{'sites':[],'pages':[],'address':auto_send.DESTINATIONS[pid],
                'status':EMAIL_STATES.get(sent[pid],CHECK) if pid in sent else 'Approved, not sent yet' if pid in approved else TODO})
        elif kind=='form':
            p=FORMS[pid];state=tracked.get(pid,{})
            row=manual.setdefault(pid,{'sites':[],'pages':[],'domain':broker.domain,'kind':'form','what':'Fill in the opt-out form','link':p['form'],'note':p['note'],
                'status':FORM_STATES.get(state.get('state'),TODO),'due':(state.get('due') or '')[:10],'ready':_fresh(p['reviewed'],today)})
        else:
            target=data['url'].split('?')[0];case=cases.get(target,{});found=lead(broker.domain)
            row={'sites':[],'pages':[],'domain':broker.domain,'kind':'page','procedure':pid,'target':target,'ready':True,'status':CASE_STATES.get(case.get('state'),TODO),
                 'due':(case.get('next_review') or '')[:10] if case.get('state') in CASE_STATES else ''}
            if kind=='email':
                row.update(to=EMAILS[pid]['recipient'],what='Email '+EMAILS[pid]['recipient']+' yourself',link=EMAILS[pid]['source'],note='The link is the company’s own privacy page. Check there that the address is still right.'+' '*(pid in EMAIL_NOTES)+EMAIL_NOTES.get(pid,''))
            elif found and _fresh(found['research_date'],today):
                row.update(what='Fill in the opt-out form (link not confirmed)',link=found['form'],note=found.get('tip','')+' '*('tip' in found)+'Centurion could not confirm this form on the site itself. Check that you are on the right site before entering anything.')
            else:row.update(what='Find the opt-out link on the page',link=data['url'],note='Centurion knows no opt-out page for this site. Look for "Do not sell" or "Privacy" at the bottom of the page.')
            manual[data['url']]=row
        if broker.name not in row['sites']:row['sites'].append(broker.name)
        if data['url'] not in row['pages']:row['pages'].append(data['url'])
    _replies(app,profile,emails,manual,today)
    for key,tried in auto_forms.attempts(app.core.delivery,profile).items():
        if key in manual and manual[key]['status']==TODO and tried['outcome'] in auto_forms.NOTES:manual[key]['note']=(auto_forms.NOTES[tried['outcome']]+' '+manual[key]['note']).strip()
    chosen=options.load(v)
    for kind,group in (('email',emails),('form',manual)):
        for key,r in group.items():
            if r['status'] in (TODO,'Approved, not sent yet') and (options.skips(chosen,kind,key) if r.get('kind')!='page' else options.skips_site(chosen,r['domain'])):r['status']=ALONE
    for r in manual.values():r['first']=r['domain'] in DO_FIRST
    return dict(sorted(emails.items(),key=lambda x:first_rank(EMAILS[x[0]]['target']))),dict(sorted(manual.items(),key=lambda x:first_rank(x[1]['domain'])))

def _replies(app,profile,emails,manual,today):
    """Place each company whose reply was sorted, also when no page was saved for it."""
    meanings=reply_sort.notes(app.core.delivery)
    for pid,(name,r) in reply_sort.requests(app,profile).items():
        meaning=meanings.get(r['id'])
        if not meaning:continue
        # The form this reply asks for is already a row of its own when a page was saved there.
        if meaning['current'] and meaning['kind']=='use_form' and PLANNING_ROUTES.get(reply_sort.domain_of(pid)) in [('form',k) for k in manual]:continue
        row=emails.pop(pid,None);sites=row['sites'] if row else [];pages=row['pages'] if row else []
        for key in [k for k,m in manual.items() if m.get('procedure')==pid]:
            old=manual.pop(key);sites+=[s for s in old['sites'] if s not in sites];pages+=[p for p in old['pages'] if p not in pages]
        sites=sites or [name];kind=meaning['kind'] if meaning['current'] else None
        if kind in reply_sort.HAND and r['state'] in ('manual_review','acknowledged'):
            what,button,note=reply_sort.HAND[kind];link=''
            if kind=='use_form':link,extra=form_link(pid,today);note+=extra
            if kind=='bounced' and _fresh(EMAILS[pid]['reviewed'],today):link=EMAILS[pid]['source']
            manual['reply:'+pid]={'sites':sites,'pages':pages,'domain':reply_sort.domain_of(pid),'kind':'reply','request':r['id'],'form':kind=='use_form','bounce':kind=='bounced','what':what,'link':link,'note':note,'button':button,
                'ready':True,'status':TODO if r['state']=='manual_review' else SENT,'due':(r['next_review'] or '')[:10]}
        else:emails[pid]={'sites':sites,'pages':pages,'address':EMAILS[pid]['recipient'],'status':reply_sort.STATUS.get(kind) or EMAIL_STATES.get(r['state'],CHECK)}

def form_link(pid,today):
    """The opt-out page Centurion already knows for an emailed company. Never a link from its reply."""
    domain=reply_sort.domain_of(pid);kind,form=PLANNING_ROUTES.get(domain,(None,None));found=lead(domain)
    if kind=='form' and _fresh(FORMS[form]['reviewed'],today):return FORMS[form]['form'],''
    if found and _fresh(found['research_date'],today):return found['form'],' Centurion could not confirm this form itself, so check that you are on the right site.'
    return EMAILS[pid]['source'],' Centurion knows only their privacy page. Look for the opt-out form there.'

def progress(emails,manual):
    rows=[r for r in (*emails.values(),*manual.values()) if r['status']!=ALONE];left=sum(r['status']==TODO for r in rows)
    if not rows:return 'No saved pages yet. Search, tick the pages that are yours and save them first.'
    return f'{len(rows)-left} of {len(rows)} requests started. '+(f'{left} still to do.' if left else 'Nothing left to do for now. Check back for replies.')

def mark_sent(app,v,profile,key,row):
    """Record the owner's own statement that they sent a request. Contacts nobody."""
    if row['status']!=TODO:raise ValueError('Already recorded')
    if row['kind']=='reply':return reply_sort.finished(app.core.delivery,v,row['request'],attested=True)
    if row['kind']=='form':
        app.core.operations.start(key);app.core.operations.record(key,'record_submitted',attested=True)
    else:
        service=ServiceCases(app.core.root,v);i=service.add(profile,'broker-form',row['target'],confirmed=True)
        service.record(i,'submitted',attested=True)

def open_row(app,v,profile,key,row):
    """Open one by-hand link in the owner's browser after they asked for it. Fills in and sends nothing."""
    v.require_external_actions();active_self(v,profile)
    if row['kind']=='form':app.core.launch(key,confirmed=True)
    else:
        import webbrowser
        webbrowser.open(row['link'])

def dialog(app,v,profile):
    from . import auto_send,by_hand,standing
    from .oauth_store import OAuthStore
    # Opened only when needed: the saved mailbox refuses to open while external actions are paused.
    store=lambda:OAuthStore(app.core.root,v)
    included={};messages={};emails={};manual={}
    d=tk.Toplevel(app.w);d.title(TITLE);d.geometry('1000x680');d.minsize(960,600);d.transient(app.w)
    frame=ttk.Frame(d,padding=16);frame.pack(fill='both',expand=True)
    bar=ttk.Frame(frame);bar.pack(side='bottom',fill='x',pady=(8,0))
    message=tk.StringVar(d);detail=tk.StringVar(d);note=tk.StringVar(d)
    ttk.Label(frame,text='Ask these sites to remove you',font=('Segoe UI',15,'bold')).pack(anchor='w')
    ttk.Label(frame,textvariable=message,style='Warning.TLabel',wraplength=940).pack(anchor='w',pady=4)
    ttk.Label(frame,text='1. Centurion can email these for you',font=('Segoe UI',11,'bold')).pack(anchor='w',pady=(6,2))
    mails=app.tree(frame,[('Send',80),('Site',300),('Email address',300),('Status',220)]);mails.configure(height=4)
    row=ttk.Frame(frame);row.pack(fill='x',pady=4)
    read=ttk.Button(row,text='Read and include',state='disabled');read.pack(side='left',padx=(0,4))
    every=ttk.Button(row,text='Read all on one page',state='disabled');every.pack(side='left',padx=4)
    approve=ttk.Button(row,text='Approve included',state='disabled');approve.pack(side='left',padx=4)
    setup=ttk.Button(row,text='Setup checklist');setup.pack(side='left',padx=4)
    ttk.Label(row,textvariable=note,wraplength=480).pack(side='left',padx=8)
    row=ttk.Frame(frame);row.pack(fill='x',pady=(6,2))
    ttk.Label(row,text='2. Do these yourself',font=('Segoe UI',11,'bold')).pack(side='left')
    each=ttk.Button(row,text='Do these one by one',state='disabled');each.pack(side='left',padx=12)
    hand=app.tree(frame,[('Site',250),('What to do',390),('Status',160),('Check back',120)]);hand.configure(height=6)
    ttk.Label(bar,textvariable=detail,wraplength=940).pack(anchor='w',pady=(0,6))
    visit=ttk.Button(bar,text='Open link',state='disabled');visit.pack(side='left',padx=(0,4))
    mark=ttk.Button(bar,text='I sent it',state='disabled');mark.pack(side='left',padx=4)
    absent=ttk.Button(bar,text='Not listed there')
    pasted=ttk.Button(bar,text='Sort a reply');pasted.pack(side='left',padx=4)
    others=ttk.Button(bar,text='Companies without a search page');others.pack(side='left',padx=4)
    ttk.Button(bar,text='Close',command=d.destroy).pack(side='right',padx=4)
    def ready():return [p for p in messages if emails[p]['status']==TODO]
    def by_itself():return standing.sends_first_emails(app.core.root,v)
    def refresh():
        emails.clear();manual.clear();messages.clear()
        from . import options
        daily=options.load(v)['emails'];a,b=steps(app,v,profile);emails.update(a);manual.update(b);problem=''
        if any(r['status']==TODO for r in emails.values()):
            try:messages.update({r['procedure_id']:r for r in auto_send.initial_candidates(app.core.root,v,app.core.delivery,store(),profile) if r['procedure_id'] in emails})
            except Exception:problem='External actions are paused. Resume them on Removal plan first.' if app.core.is_paused() else 'Add your email address to your profile first.' if not v.get(profile)['attributes'].get('emails') else 'Finish Setup checklist first, then come back here.'
        for pid in list(included):
            if pid not in messages or messages[pid]['digest']!=included[pid] or emails[pid]['status']!=TODO:included.pop(pid)
        for tree in (mails,hand):tree.chosen=app.selected(tree);tree.delete(*tree.get_children())
        for pid,r in emails.items():mails.insert('','end',iid=pid,values=('✓' if pid in included else '',', '.join(r['sites']),r['address'],r['status']))
        for key,r in sorted(manual.items(),key=lambda x:x[1]['status']!=TODO):hand.insert('','end',iid=key,values=(', '.join(r['sites']),('Do first: ' if r['first'] and r['status']==TODO else '')+r['what'],r['status'],r['due']))
        for tree in (mails,hand):
            if tree.chosen and tree.exists(tree.chosen):tree.selection_set(tree.chosen)
        message.set(progress(emails,manual));each.configure(state='normal' if by_hand.waiting(manual) else 'disabled')
        waiting=sum(r['status']=='Approved, not sent yet' for r in emails.values())
        note.set(problem or ('The daily run sends these by itself, up to '+str(daily)+' a day.' if by_itself() and any(r['status']==TODO for r in emails.values()) else f'{waiting} approved. Setup checklist sends them.' if waiting else 'None of your saved sites accept email.' if not emails else ''))
        every.configure(state='normal' if len(ready())>1 else 'disabled')
        approve.configure(state='normal' if included else 'disabled',text=f'Approve included ({len(included)})' if included else 'Approve included')
        select()
    def select(_event=None):
        pid=app.selected(mails);read.configure(state='normal' if pid in messages and emails[pid]['status']==TODO else 'disabled',text='Leave out' if pid in included else 'Read and include')
        r=manual.get(app.selected(hand))
        visit.configure(state='normal' if r and r['link'] else 'disabled');mark.configure(state='normal' if r and r['status']==TODO else 'disabled',text=r.get('button','I sent it') if r else 'I sent it')
        if r and r.get('form') and r['status']==TODO:absent.pack(side='left',padx=4,after=mark)
        else:absent.pack_forget()
        detail.set((r['note']+'\n'+r['link']).strip() if r else 'Select a site to see its link.')
    def read_email():
        pid=app.selected(mails)
        if pid not in messages:return
        if included.pop(pid,None):return refresh()
        msg=messages[pid]['message'];digest=messages[pid]['digest']
        if messagebox.askyesno(TITLE,f"To: {msg['To']}\nFrom: {msg['From']}\nSubject: {msg['Subject']}\n\n{msg.get_content()}\nInclude this email?",parent=d):included[pid]=digest
        refresh()
    def approve_included():
        if not included or not messagebox.askyesno(TITLE,f'Approve {len(included)} email(s)?\n\n'+'\n'.join(', '.join(emails[p]['sites'])+': '+emails[p]['address'] for p in included)
            +'\n\nEach is sent once, exactly as you read it, from your saved Gmail within 30 days. Changing your profile or mailbox cancels it.',parent=d):return
        grant(included)
    def grant(digests):
        try:result=auto_send.grant_initial(app.core.root,v,app.core.delivery,store(),profile,dict(digests),confirmed=True)
        except Exception:
            included.clear();refresh();return note.set('Not approved. Something changed, so read the emails again.')
        included.clear();app.refresh_mode();refresh();note.set(f"{result['approved']} approved. Setup checklist sends them.")
    def read_all():
        chosen={p:messages[p]['digest'] for p in ready()}
        if not chosen:return
        w=tk.Toplevel(d);w.title('Read all emails');w.geometry('800x620');w.minsize(640,420);w.transient(d)
        area=ttk.Frame(w,padding=14);area.pack(fill='both',expand=True)
        ttk.Label(area,text=f'{len(chosen)} emails, exactly as they will be sent',font=('Segoe UI',13,'bold')).pack(anchor='w')
        ttk.Label(area,text='Each is sent once from your saved Gmail within 30 days. To leave one out, close this and use Read and include.',wraplength=740).pack(anchor='w',pady=(2,8))
        foot=ttk.Frame(area);foot.pack(side='bottom',fill='x',pady=(10,0))
        scroll=ttk.Scrollbar(area);scroll.pack(side='right',fill='y')
        box=tk.Text(area,wrap='word',yscrollcommand=scroll.set);box.pack(fill='both',expand=True);scroll.configure(command=box.yview)
        for n,p in enumerate(chosen,1):
            m=messages[p]['message']
            box.insert('end',f"{n} of {len(chosen)}: {', '.join(emails[p]['sites'])}\nTo: {m['To']}\nFrom: {m['From']}\nSubject: {m['Subject']}\n\n{m.get_content()}\n{'─'*40}\n")
        box.configure(state='disabled')
        # The button wakes up at the end of the text, so nobody approves an email they have not scrolled past.
        yes=ttk.Button(foot,text=f'Approve all {len(chosen)}',style='Primary.TButton',state='disabled');yes.pack(side='left')
        ttk.Label(foot,text='Scroll to the end to approve.',style='Muted.TLabel').pack(side='left',padx=8)
        ttk.Button(foot,text='Close',command=w.destroy).pack(side='right')
        def moved(first,last):
            scroll.set(first,last)
            if float(last)>=.999:yes.configure(state='normal')
        box.configure(yscrollcommand=moved)
        yes.configure(command=lambda:(w.destroy(),d.grab_set(),grant(chosen)))
        w.bind('<Escape>',lambda _:w.destroy());w.bind('<Destroy>',lambda e:d.grab_set() if e.widget is w and d.winfo_exists() else None)
        w.grab_set();w.focus_set()
    def open_link():
        key=app.selected(hand);r=manual.get(key)
        if not r or not r['link']:return
        if app.core.is_paused():return message.set('External actions are paused. Resume them on Removal plan first.')
        if not messagebox.askyesno(TITLE,'Open this in your normal browser? Fill it in yourself, then come back and click I sent it.\n\n'+r['link'],parent=d):return
        try:open_row(app,v,profile,key,r)
        except Exception:message.set('This link is due for a fresh check, so Centurion did not open it.' if not r['ready'] else 'The link was not opened. Try again.')
    def record():
        key=app.selected(hand);r=manual.get(key)
        if not r or r['status']!=TODO or not messagebox.askyesno(TITLE,r['what']+' ('+', '.join(r['sites'])+'). Did you do this?' if r['kind']=='reply' and not r['form'] else 'Did you send the request to '+', '.join(r['sites'])+'? Only say yes if the site accepted it.',parent=d):return
        try:mark_sent(app,v,profile,key,r)
        except Exception:return message.set('Not recorded. Open Removal tracker and check this site there.')
        refresh()
    def not_there():
        r=manual.get(app.selected(hand))
        if not r or not r.get('form') or not messagebox.askyesno(TITLE,'Did you search for yourself on the site of '+', '.join(r['sites'])+' and find no listing? Centurion will show it as due to check again in two weeks.',parent=d):return
        try:reply_sort.finished(app.core.delivery,v,r['request'],not_listed=True,attested=True)
        except Exception:return message.set('Not recorded. This request changed, so check it again.')
        refresh()
    def sort_reply():
        def saved(text):refresh();note.set(text)
        child=reply_sort.dialog(app,v,profile,saved=saved)
        # Take the focus back only when that window closes, not when one of its own widgets does.
        if child:child.bind('<Destroy>',lambda e:d.after_idle(d.grab_set) if e.widget is child and d.winfo_exists() else None,add='+')
    def one_by_one():
        def closed():
            if d.winfo_exists():refresh();d.grab_set()
        by_hand.dialog(app,v,profile,start=app.selected(hand),closed=closed)
    def leave(action):d.destroy();action()
    def no_search():
        if messagebox.askyesno(TITLE,NO_SEARCH+'\n\nReview those emails one by one now?',parent=d):leave(app.automatic_email_requests)
    read.configure(command=read_email);every.configure(command=read_all);approve.configure(command=approve_included);setup.configure(command=lambda:leave(app.automatic_email_setup))
    each.configure(command=one_by_one);visit.configure(command=open_link);mark.configure(command=record);absent.configure(command=not_there);pasted.configure(command=sort_reply);others.configure(command=no_search)
    for tree in (mails,hand):tree.bind('<<TreeviewSelect>>',select)
    d.bind('<Escape>',lambda _:d.destroy());refresh();d.grab_set();d.focus_set()
    return d

def show(app):
    from .first_listing import own_profile
    def run(v):
        profile=own_profile(app,v,TITLE)
        if profile is not None:dialog(app,v,profile)
    app.with_vault(run)
