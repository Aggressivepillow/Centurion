"""Sort a broker's emailed reply into the right next step. The owner pastes the reply; no mailbox access is needed.

Reply text is untrusted: it is read in memory, never saved, its links are never opened and nothing is sent. The suggestion
is a guess from common wording. The owner picks the company and the meaning, and only that choice is recorded.
"""
import re
import tkinter as tk
from tkinter import messagebox,ttk
from .desktop_layout import Choice
from .exposure import active_self
from .outbound import PROCEDURES as EMAILS
from .reply_detail import MANUAL,MAX_TEXT,PHRASES,clean,hint_text

TITLE='Sort a reply'
# Order matters: a reply that asks for something wins over one that also says "done" or "received".
KINDS={'use_form':'Use our form or website','confirm':'Confirm by link or code','more_info':'Send more information',
       'no_record':'No record found','denied':'They said no','done':'Done, removed or opted out','received':'Received, still working on it',
       'other':'Something else'}
ASKS=('use_form','confirm','more_info','denied','other')
# What the by-hand list shows: (what to do, button once finished, note).
HAND={'use_form':('Fill in their opt-out form','I sent it','They want you to use their form. The link below is one Centurion already knew, not one from their email. If you look and are not there, click Not listed there.'),
      'confirm':('Confirm from their email','I confirmed it','Open their email in your own mailbox. Check that the sender and the link belong to this company, then confirm. Centurion never opens links from emails.'),
      'more_info':('Answer their email','I answered','Reply from your own mailbox with only what they need to find you. Be careful with ID documents and never send a Social Security number by email.'),
      'denied':('Read why they said no','I dealt with it','Read the reason in your own mailbox. If your state has a privacy law, you may be able to appeal.'),
      'no_record':('Send them the page you saved','I answered','They say they have no record, but you saved a page on their site. Check that it is still there, then reply with its address.'),
      'other':('Read their email and decide','I dealt with it','Centurion does not know what this reply asks for. Read it in your own mailbox.')}
OUTCOME={'use_form':'Moves to Do these yourself, with their opt-out link.','confirm':'Moves to Do these yourself as a link to confirm in your mailbox.',
         'more_info':'Moves to Do these yourself as an email to answer.','denied':'Moves to Do these yourself so you can read the reason.',
         'other':'Moves to Do these yourself so you can read it.','received':'Stays on waiting, with a new date to check back.',
         'done':'Shows as Site says done. That is their claim, not proof.',
         'no_record':'Shows as No record found. If you saved a page there, it moves to Do these yourself instead.'}
NOT_LISTED='not_listed'
STATUS={'no_record':'No record found',NOT_LISTED:'Not listed when you looked'}

def _any(phrases):return '|'.join(re.escape(p) for p in phrases)
FORM=r'(?:form|page|portal|tool|cent(?:er|re)|website|web site)\b'
PATTERNS={
 'use_form':(r"\bopt[- ]?out (?:request )?"+FORM,r"\b(?:visit|use|using|go to|complete|fill (?:out|in)|submit|through|via|follow)\b.{0,80}\b(?:opt[- ]?out|removal|suppression|privacy|deletion|online|web|request) (?:request )?"+FORM,r"\bself[- ]service\b"),
 'confirm':(_any([p for p in PHRASES['confirmation_requested'] if p!='confirm your request']+['confirmation link','validate your email']),
            r"\b(?:please|must|need to|have to|required to) (?:confirm|verify) your (?:opt[- ]?out |removal |deletion |privacy )?request\b",
            r"\b(?:click|follow|use|tap|open)\b.{0,60}\b(?:link|button)\b.{0,60}\b(?:confirm|verify|complete|finali[sz]e)\b",r"\b(?:confirm|verify|complete|finali[sz]e)\b.{0,60}\b(?:by )?(?:clicking|following)\b"),
 'more_info':(_any(PHRASES['information_requested']+('confirm your identity','proof of identity','verify ownership','confirm ownership')),
              r"\b(?:need|require|provide|send|supply|reply with|include)\b.{0,50}\b(?:additional|more|further|the following) (?:information|details)\b",
              r"\b(?:please|need you to|must|could you|can you) (?:provide|send|supply|include|reply with)\b.{0,80}\b(?:full name|date of birth|address(?:es)?|phone|url|link to|copy of|identification|id)\b"),
 'no_record':(r"\b(?:unable to|could not|couldn't|cannot|can't|can not|did not|didn't|not able to) (?:find|locate|identify|match)\b",
              r"\bno (?:matching |such )?(?:records?|results?|information|data|listings?|match(?:es)?|profiles?)\b.{0,40}\b(?:found|about you|on file|associated|matching|for you|in our)\b",
              r"\b(?:do not|don't) (?:currently )?(?:have|hold|maintain|store|possess) any (?:personal |of your )?(?:records?|information|data)\b",r"\bnot (?:found )?in our (?:database|systems?|records)\b"),
 'denied':(_any(PHRASES['possible_denial']+MANUAL['review_refusal']),r"\bnot (?:required|obligated) to (?:comply|delete|remove|honou?r)\b",r"\b(?:does|do) not apply to (?:you|your request|residents)\b",r"\bnot eligible\b"),
 'done':(_any(PHRASES['possible_completion_claim']),r"\b(?:has|have) been (?:successfully |permanently )?(?:removed|deleted|suppressed|opted[- ]out|completed)\b",
         r"\b(?:we|we've|we have) (?:have )?(?:successfully |permanently )?(?:removed|deleted|suppressed|opted you out|completed)\b"),
 'received':(_any(PHRASES['possible_acknowledgment']),r"\b(?:received|receipt of) your\b",r"\bthank you for (?:contacting|your (?:request|email|message|inquiry))\b",r"\bbeing (?:processed|reviewed)\b",r"\bwithin \d+ (?:business |calendar |working )?days\b"),
}
PATTERNS={k:re.compile('|'.join(v)) for k,v in PATTERNS.items()}
# "Once your data has been removed" is a promise, and "if we cannot find you" is a warning. Neither is an answer yet.
MAYBE=re.compile(r"\b(?:if|once|after|when|until|unless|should you)\b")

def suggest(text):
    """Every meaning the wording could have, most likely first. Untrusted hints only."""
    if not isinstance(text,str):return []
    content=hint_text(clean(text,MAX_TEXT).replace('\u2019',"'"));found=set()
    for sentence in re.split(r'(?<=[.!?:;])\s+',content):
        for kind,pattern in PATTERNS.items():
            if kind in ('done','no_record','denied') and MAYBE.search(sentence):continue
            if pattern.search(sentence):found.add(kind)
    return [k for k in KINDS if k in found]

def domain_of(pid):
    from .planning import PLANNING_ROUTES
    return next((d for d,route in PLANNING_ROUTES.items() if route==('email',pid)),EMAILS[pid]['sender_domain'])

def requests(app,profile):
    """This profile's email requests: {procedure: (company name, tracker row)}."""
    names={b.domain:b.name for b in app.core.registry.list()}
    return {r['procedure_id']:(names.get(domain_of(r['procedure_id']),EMAILS[r['procedure_id']]['target']),r)
            for r in app.core.delivery.list() if r['profile_id']==profile and r['procedure_id'] in EMAILS}

def company(text,sent):
    """The one emailed company the reply names, or None. A name in an email proves nothing, so the owner still picks."""
    text=clean(text,MAX_TEXT).casefold()
    hits=[p for p in sent if re.search(r'(?<![a-z0-9-])'+re.escape(EMAILS[p]['sender_domain'])+r'(?![a-z0-9-]|\.[a-z0-9])',text)]
    return hits[0] if len(hits)==1 else None

def notes(ledger):
    """Saved meanings by request. 'current' is False once anything else changed the request afterwards."""
    with ledger.connect() as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='reply_notes'").fetchone():return {}
        rows=db.execute('SELECT n.request_id,n.kind,n.request_updated=d.updated AS current FROM reply_notes n JOIN delivery d ON d.id=n.request_id').fetchall()
    return {r['request_id']:{'kind':r['kind'],'current':bool(r['current'])} for r in rows if r['kind'] in KINDS or r['kind']==NOT_LISTED}

def note(ledger,request_id,kind):
    """Remember what the latest reply meant: a fixed code only, never any text from the reply."""
    if kind not in KINDS and kind!=NOT_LISTED:raise ValueError('Unknown reply meaning')
    with ledger.connect() as db:
        db.execute('CREATE TABLE IF NOT EXISTS reply_notes(request_id TEXT PRIMARY KEY REFERENCES delivery(id), kind TEXT NOT NULL, request_updated TEXT NOT NULL)')
        if db.execute('INSERT OR REPLACE INTO reply_notes SELECT id,?,updated FROM delivery WHERE id=?',(kind,request_id)).rowcount!=1:raise ValueError('Request unavailable')

# The tracker has no direct step for these, so they pass through the one it does allow.
VIA={'delivery_uncertain':'acknowledged','reserved':'acknowledged','followup_reserved':'manual_review','completion_claimed':'manual_review','recurrence':'manual_review'}

def _move(ledger,v,row,event):
    active_self(v,row['profile_id'])
    current=lambda:next((r for r in ledger.list() if r['id']==row['id']),None)
    if current()!=row:raise ValueError('Request changed')
    for step in ([VIA[row['state']]] if row['state'] in VIA else [])+[event]:
        now=current()
        if now['state']!=step:ledger.review(row['id'],step,attested=True,expected=now,vault=v)

def record(ledger,v,row,kind,*,attested=False,has_page=False):
    """Save the owner's reading of a reply to one request. Contacts nobody."""
    if attested is not True:raise ValueError('Confirm the reply first')
    if kind not in KINDS:raise ValueError('Unknown reply meaning')
    event='manual_review' if kind in ASKS or kind=='no_record' and has_page else 'acknowledged' if kind=='received' else 'completion_claimed'
    if row['state']!=event:_move(ledger,v,row,event)
    else:active_self(v,row['profile_id'])
    note(ledger,row['id'],kind)
    return event

def finished(ledger,v,request_id,*,not_listed=False,attested=False):
    """The owner did what the reply asked, or looked on the site and was not there."""
    if attested is not True:raise ValueError('Confirm the step first')
    row=next((r for r in ledger.list() if r['id']==request_id),None);saved=notes(ledger).get(request_id)
    if not row or not saved or not saved['current'] or row['state']!='manual_review':raise ValueError('Request changed')
    _move(ledger,v,row,'acknowledged');note(ledger,request_id,NOT_LISTED if not_listed else saved['kind'])

def dialog(app,v,profile,*,text='',procedure=None,saved=None):
    """Paste a reply, check the suggestion, save. `saved` runs with a short message once something was recorded."""
    from .search_flow import saved as pages
    sent=requests(app,profile)
    if not sent:return messagebox.showinfo(TITLE,'Centurion has not sent any emails for you yet, so there is no reply to sort.',parent=app.w)
    d=tk.Toplevel(app.w);d.title(TITLE);d.geometry('760x600');d.minsize(700,540);d.transient(app.w)
    frame=ttk.Frame(d,padding=16);frame.pack(fill='both',expand=True)
    bar=ttk.Frame(frame);bar.pack(side='bottom',fill='x',pady=(10,0))
    who=tk.StringVar(d,procedure if procedure in sent else '');kind=tk.StringVar(d);message=tk.StringVar(d);picked={'who':bool(who.get()),'kind':False,'busy':False}
    ttk.Label(frame,text='What did they write back?',font=('Segoe UI',15,'bold')).pack(anchor='w')
    ttk.Label(frame,text='Copy the email and paste it here. Centurion reads it on this PC, does not save it and never opens its links.',wraplength=700).pack(anchor='w',pady=(4,8))
    box=tk.Text(frame,wrap='word',height=10,undo=False)
    low=ttk.Frame(frame);low.pack(side='bottom',fill='x',pady=(10,0));low.columnconfigure(1,weight=1)
    box.pack(fill='both',expand=True)
    names={p:n for p,(n,_) in sent.items()}
    if len(set(names.values()))<len(names):names={p:n+' ('+EMAILS[p]['recipient']+')' for p,n in names.items()}
    ttk.Label(low,text='Company').grid(row=0,column=0,sticky='w',padx=(0,10),pady=3)
    Choice(low,who,sorted(sent,key=lambda p:names[p].casefold()),names,width=44).grid(row=0,column=1,sticky='w',pady=3)
    ttk.Label(low,text='What it says').grid(row=1,column=0,sticky='w',padx=(0,10),pady=3)
    Choice(low,kind,tuple(KINDS),KINDS,width=44).grid(row=1,column=1,sticky='w',pady=3)
    ttk.Label(low,textvariable=message,wraplength=700).grid(row=2,column=0,columnspan=2,sticky='w',pady=(6,0))
    save=ttk.Button(bar,text='Save',state='disabled',style='Primary.TButton');save.pack(side='left',padx=(0,4))
    ttk.Button(bar,text='Close',command=d.destroy).pack(side='right',padx=4)
    def content():return box.get('1.0','end-1c')
    def show(*_):
        found=suggest(content());code=kind.get();text=OUTCOME.get(code,'')
        if not picked['kind']:
            asks=[k for k in found if k!='received']
            if len(asks)>1:text='This could mean more than one thing: '+', '.join(KINDS[k] for k in asks)+'. Check before saving. '+text
            elif not found and content().strip():text='Centurion does not recognize this wording. Read it and choose what it says.'
        message.set(text);save.configure(state='normal' if code and who.get() else 'disabled')
    def read(_event=None):
        if not box.edit_modified():return
        box.edit_modified(False);picked['busy']=True
        try:
            if not picked['who']:who.set(company(content(),sent) or (next(iter(sent)) if len(sent)==1 else ''))
            if not picked['kind']:kind.set((suggest(content()) or [''])[0])
        finally:picked['busy']=False
        show()
    def chose(name):
        if not picked['busy']:picked[name]=True
        show()
    def store():
        pid,code=who.get(),kind.get()
        if pid not in sent or code not in KINDS:return
        name,row=sent[pid]
        if not messagebox.askyesno(TITLE,f'Save this for {name}?\n\n{KINDS[code]}. {OUTCOME[code]}\n\nOnly say yes if you checked that the email really came from {name} and answers your request.',parent=d):return
        try:event=record(app.core.delivery,v,row,code,attested=True,has_page=any(b.domain==domain_of(pid) for b,_ in pages(app,v,profile)))
        except Exception:
            sent.update(requests(app,profile));return message.set('Not saved. This request changed meanwhile. Check it and click Save again.')
        d.destroy();app.refresh_delivery();app.refresh_due()
        if saved:saved(f'{name}: '+('added to Do these yourself.' if event=='manual_review' else STATUS.get(code,KINDS[code])+'.'))
    who.trace_add('write',lambda *_:chose('who'));kind.trace_add('write',lambda *_:chose('kind'))
    save.configure(command=store);box.bind('<<Modified>>',read);d.bind('<Escape>',lambda _:d.destroy())
    if text:box.insert('1.0',clean(text,MAX_TEXT))
    d.grab_set();box.focus_set()
    return d
