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
KINDS={'vendor_claim':'Vendor reports erasure (verify separately)','suppression':'Suppression confirmed', 'no_match_optout':'No match and suppression confirmed',
       'bounced':'Delivery failed','erasure':'Deletion claimed by company','use_form':'Use our form or website','confirm':'Confirm by link or code','more_info':'Send more information',
       'no_record':'No record found','denied':'They said no','done':'Done, removed or opted out','received':'Received, still working on it',
       'other':'Something else'}
ASKS=('bounced','use_form','confirm','more_info','denied','other')
# What the by-hand list shows: (what to do, button once finished, note).
HAND={'bounced':('Delivery failed. Check the official privacy page','I resolved it','The address rejected delivery. Do not resend to that address.'),
      'use_form':('Fill in their opt-out form','I sent it','They want you to use their form. The link below is one Centurion already knew, not one from their email. If you look and are not there, click Not listed there.'),
      'confirm':('Confirm from their email','I confirmed it','Open their email in your own mailbox. Check that the sender and the link belong to this company, then confirm. Centurion never opens links from emails.'),
      'more_info':('Answer their email','I answered','Reply from your own mailbox with only what they need to find you. Be careful with ID documents and never send a Social Security number by email.'),
      'denied':('Read why they said no','I dealt with it','Read the reason in your own mailbox. If your state has a privacy law, you may be able to appeal.'),
      'no_record':('Send them the page you saved','I answered','They say they have no record, but you saved a page on their site. Check that it is still there, then reply with its address.'),
      'other':('Read their email and decide','I dealt with it','Centurion does not know what this reply asks for. Read it in your own mailbox.')}
OUTCOME={'vendor_claim':'Keeps the third-party claim separate from a direct confirmation.','suppression':'Records an opt-out without assuming deletion.','no_match_optout':'Records no match and an opt-out.',
         'bounced':'Flags delivery for review and blocks automatic follow-up.','erasure':'Records a deletion claim for checking.',
         'use_form':'Moves to Do these yourself, with their opt-out link.','confirm':'Moves to Do these yourself as a link to confirm in your mailbox.',
         'more_info':'Moves to Do these yourself as an email to answer.','denied':'Moves to Do these yourself so you can read the reason.',
         'other':'Moves to Do these yourself so you can read it.','received':'Stays on waiting, with a new date to check back.',
         'done':'Shows as Site says done. That is their claim, not proof.',
         'no_record':'Shows as No record found. If you saved a page there, it moves to Do these yourself instead.'}
NOT_LISTED='not_listed'
STATUS={'vendor_claim':'Vendor claim, verify','suppression':'Opt-out confirmed','no_match_optout':'No match, opted out','erasure':'Deletion claimed','no_record':'No record found',NOT_LISTED:'Not listed when you looked'}

# Wording rules. Each sentence is judged alone, so "nothing was deleted" or "for future requests" cannot count as an answer.
_WHO=r"(?:information|data|details|records?|profiles?|listings?|names?|files?|you|account|entry|entries)"
_MORE=r"(?:additional|more|further|extra|missing|sufficient|enough|the following)"
_INFO=r"(?:[a-z]+ ){0,2}(?:information|details?|identifiers?|data points?)"
_NEED=r"(?:need|needs|requires?|requesting|provide|providing|send|submit|supply|include|gather|let us have|ask you for|(?:respond|reply)(?: to [a-z ]{1,20})? with|waiting for|awaiting)"
_FIELD=(r"(?:full name|first and last name|date of birth|birth ?date|(?:postal|mailing|home|street|current|previous|physical|billing) address(?:es)?|post ?code|zip code|state you live|phone number|"
        r"url|link to (?:your|the|each)|copy of|passport|driver'?s? licen[cs]e|photo id|identification|government[- ]issued|last (?:4|four)|social security|power of attorney|advertising id)")
_FORM=(r"(?:web ?forms?|portal|opt[- ]?out (?:request )?(?:form|page|tool|site|website|cent(?:er|re)|link)|privacy cent(?:er|re)|self[- ]service (?:tool|page|cent(?:er|re))|"
       r"(?:request|removal|deletion|suppression|privacy|online|rights|submission|following|appropriate|this|the|our) (?:[a-z]+ )?form|(?:request|removal|deletion|suppression|privacy choices|privacy rights) (?:page|tool|website))\b")
_GO=r"(?:visit|use|using|utili[sz]e|go to|complete|completing|fill(?:ing)? (?:out|in)|submit|submitted|submitting|resubmit|through|via|follow|access|send it)"
_ASKED=r"(?:opt[- ]?out|opt you out|remov(?:e|ed|al)|delet(?:e|ed|ion)|(?:submit|make|file|exercise)\b.{0,30}\b(?:requests?|rights))"
_OURS=r"(?:in|on|within|from|by) (?:our|the|any of our) (?:[a-z]+ ){0,2}(?:databases?|systems?|records|files|sites?|websites?|platforms?|network)"
_FINISHED=r"(?:removed|deleted|erased|expunged|purged|suppressed|opted[- ]out|unsubscribed|blocked|excluded)"
_CLOSED=r"(?:completed|processed|fulfilled|honou?red|actioned)"
_HOW=r"(?:now |already |just |successfully |permanently |fully |also |been )*"
_BYMAIL=r"(?:e-?mail|mailbox|inbox|this address)"

def _rx(*parts):return re.compile('|'.join(r'(?:'+p+')' for p in parts))
PATTERNS={
 'use_form':_rx(r"\bsubmit\b.{0,40}\brequests?\b.{0,15}\b(?:at|using|via|through)\b.{0,20}\blinks?\b",r"\b"+_ASKED+r"\b.{0,40}\b(?:do so|done) (?:at|on|using|via|through|here)\b",r"\b(?:click|use|follow)\b.{0,40}\b(?:links?|here|button)\b.{0,10}\bto "+_ASKED,_GO+r"\b.{0,100}\b"+_FORM,_ASKED+r"\b.{0,70}\b(?:visit|click|go to|use|follow)\b.{0,50}\b(?:links?|here|site|website|page|methods)\b",r"\b(?:visit|go to|use)\b.{0,40}\b(?:site|website|links?|page)\b.{0,30}\bto .{0,25}"+_ASKED,
   r"\b(?:do|does|can) ?not accept\b.{0,60}\b(?:requests?\b.{0,40}\b"+_BYMAIL+"|"+_BYMAIL+r"\b.{0,60}\brequests?)",r"\brequests? (?:sent|submitted|made)\b.{0,40}\b"+_BYMAIL+r"\b.{0,20}\b(?:are not|cannot be|will not be) (?:processed|accepted|reviewed)",
   r"\b"+_BYMAIL+r"\b.{0,60}\bnot (?:an? |intended |monitored |being )?.{0,40}\b(?:requests?|dsrs?)\b"),
 'confirm':_rx(r"\b(?:verification|confirmation) link\b",r"\b(?:verification|one-time|confirmation) code\b",r"\b(?:please|must|need to|have to|required to) (?:confirm|verify|validate) (?:your (?:e-?mail|(?:opt[- ]?out |removal |deletion |privacy |data )*request)|that you)\b",
   r"\b(?:click|follow|use|tap|open|press)\b.{0,60}\b(?:link|button|here|below)\b.{0,60}\b(?:confirm|verify|validate|finish|finali[sz]e|complete your|continue)\b",r"\bclick to (?:confirm|verify)\b",
   r"\b(?:confirm|verify|validate|finish|finali[sz]e|complete your)\b.{0,70}\b(?:click(?:ing)?|following|using|tap|press)\b.{0,40}\b(?:link|button|here|below)\b",r"\bconfirmation (?:is )?required\b"),
 'more_info':_rx(r"\b"+_NEED+r"\b.{0,60}\b"+_MORE+r" "+_INFO+r"\b",r"\b"+_NEED+r"\b.{0,30}\binformation (?:below|listed)\b",r"\b"+_MORE+r" "+_INFO+r" (?:is |are )?(?:still )?(?:required|needed|necessary)\b",r"\bwithout "+_MORE+r" "+_INFO,
   r"\b(?:"+_NEED+r"|confirm|need is)\b.{0,90}\b"+_FIELD+r"\b",r"\b(?:verify|confirm|validate|prove|establish) (?:your|the requester's) identity\b",r"\bproof of (?:identity|residency|address)\b",r"\bidentity verification\b",r"\b(?:verify|confirm) ownership\b",
   r"\b(?:verify|confirm|provide)\b.{0,20}\blast (?:4|four)\b"),
 'no_record':_rx(r"\b(?:unable to|could not|couldn't|cannot|can't|can not|did not|didn't|do not|don't|does not|doesn't|not able to|not been able to|have not|haven't|were not)\b (?:currently |presently |actually |appear to )?(?:find|found|locate|located|identify|identified|match|see|have|hold|possess|maintain|store|contain)\b (?:on file )?(?:.{0,45}\b)?"+_WHO+r"\b",
   r"\bno (?:longer (?:possess|hold|have|maintain|store)\b.{0,40}\b(?:information|data|records?)|(?:matching |such |active |personal |relevant )*(?:records?|results?|information|data|listings?|match(?:es)?|profiles?|files?)\b.{0,70}\b(?:found|about you|on file|associated|matching|match|for you|in our|on you|linked|stored|on this person|of you|relating to you))\b",
   r"\b(?:have|has|hold|holds|maintain|maintains|possess) (?:no|none of the) (?:matching |such |personal )*(?:records?|information|data|files?)\b",
   r"\b(?:not|cannot|can't|couldn't|never|wasn't|weren't)\b(?: be| been)? (?:found|located|identified|existed|exist|present|listed|match\w*)\b.{0,30}\b"+_OURS,r"\b(?:does|did|do) not (?:exist|appear)\b.{0,30}\b"+_OURS,
   r"\bnot (?:present )?"+_OURS,r"\bnothing (?:for us )?to (?:delete|erase|remove)\b",r"\bnothing (?:was )?(?:matched|found|on file)\b",r"\b(?:returned|provided|yielded|showed) no (?:results?|match(?:es)?|records?)\b"),
 'denied':_rx(r"\b(?:unable|not able) to (?:process|honou?r|fulfil+|complete|comply|delete|remove|act on)\b",r"\b(?:cannot|can't|can not|will not|won't|could not|couldn't) (?:be )?(?:process|honou?r|fulfil+|complete|comply|delete|remove|act on)(?:e?d)?\b",
   r"\b(?:declin(?:e|es|ed|ing)|reject(?:s|ed|ing)?|refus(?:e|es|ed|ing)|den(?:y|ies|ied|ying))\b",r"\bnot (?:be )?(?:required|obligated|obliged|taking action|eligible)\b(?! to (?:provide|submit|send|do|have|create))",
   r"\bnot (?:subject to|covered by)\b",r"\bnot been (?:completed|processed) (?:due|because)\b",r"\b(?:does|do) not (?:apply|cover)\b",r"\bapply only to\b",r"\b(?:is|are|be) exempt\b",r"\b(?:unable to|could not|couldn't|cannot|can't|not able to|failed to) (?:verify|confirm|validate) (?:your|the|you)\b(?! e-?mail)",
   r"\bclosed (?:it |your request |the request )?(?:without|because)\b",r"\b(?:has|have) not (?:been )?"+_FINISHED+r"\b(?! yet)",r"\b(?:required|entitled|obligated|need|must|will) (?:to |continue to )?(?:keep|retain)\b(?!.{0,40}\b(?:record of|record that|suppress|your request|copy of this))",r"\bwe retain your\b"),
 'done':_rx(r"\b(?:has|have|was|were|is|are)(?:n't)? "+_HOW+_FINISHED+r"\b",r"\b(?:we|we've|has|have) (?:have )?"+_HOW+r"(?:"+_FINISHED+r"\b(?!.{0,15}\brequest)|opted you out|applied your opt[- ]?out|added (?:you|your|them|it)\b.{0,50}\bsuppression)",
   r"\badded to our suppression\b",r"\b(?:deletion|removal|opt[- ]?out) (?:is |was )?(?:completed?|success(?:ful)?)\b"),
 'received':_rx(r"\b(?:received|receipt of|got|logged|have) your\b.{0,30}\b(?:requests?|message|e-?mail|inquiry|enquiry|submission|ticket)\b",r"\brequests? (?:has been |was |is )?(?:successfully )?(?:received|submitted|approved|logged|on file)\b",r"\b(?:being|be) (?:processed|reviewed|handled|worked on)\b",
   r"\bunder review\b",r"\b(?:working on|begun processing|currently processing)\b",r"\bwithin (?:\d+|[a-z-]+) (?:\(\d+\) )?(?:business |calendar |working )?(?:days|hours)\b",r"\b(?:we|team|you|specialists?)(?:'ll| will| aim to)\b.{0,40}\b(?:review|get back|be in touch|respond|reply|contact|reach out|process|e-?mail|write|let you know|delete|remove|fulfil+|complete|hear)\b",
   r"\bticket (?:has been|number|request|#)",r"\bout of (?:the )?office\b",r"\bauto(?:matic|mated)?[- ]?(?:reply|response|acknowledge?ment)\b",r"\bnot (?:yet )?been (?:completed|processed)\b"),
}
CLOSING=re.compile(r"\brequests?\b.{0,50}\b(?:has|have|was|were|is) "+_HOW+r"(?:marked as )?"+_CLOSED+r"\b|\b(?:we|we've) (?:have )?"+_HOW+r"(?:marked\b.{0,30}\bas )?"+_CLOSED+r"\b.{0,40}\brequests?\b|\brequest types we (?:have )?processed\b|\b(?:this|it) (?:was|has been) actioned\b|\bmarked\b.{0,30}\bas "+_CLOSED+r"\b")
# "Once your data has been removed" is a promise and "if we cannot find you" is a warning. Neither is an answer yet.
MAYBE=re.compile(r"\b(?:if|once|after|when|until|unless|should you|whether)\b")
DOUBT=re.compile(r"\b(?:not|never|nothing|no (?:data|records?|information)|cannot|can't|\w+n't|may|might|will|would|partially|constitute)\b")
# Offers and small talk that name a form or more details without asking for anything.
SMALL=re.compile(r"\b(?:(?:for|with|any) (?:future|other|general|additional|further|more|billing)\b.{0,20}\b(?:requests?|questions?|matters?|inquiries|enquiries|complaints)|if (?:you|there) (?:have|are|need|require)\b.{0,30}\b(?:questions?|assistance|help|information|details)"
                 r"|(?:do|does|did|are|is) not (?:need|require|have|asking|required)\b.{0,20}\b(?:to|you)|no (?:further|additional|need)\b.{0,40}\b(?:required|needed|necessary|to)|need not|already|previous request|(?:you|have|was|were|been) submitted|requests submitted|track|passwords?|billing|support|we also|thank you for|thanks for)\b")
WILL=re.compile(r"\b(?:we|team|you|someone|specialists?)(?:'ll| will| may)\b.{0,40}\b(?:contact|reach|reply|e-?mail|let you|be in touch|send you|verify|write|notify|receive)\b|\bwill (?:send|contact|reach|let)\b|\bif (?:we|any|additional|more|further)\b")
OPTIONAL=re.compile(r"\b(?:if you (?:believe|think|feel|would|wish|want|have|received|need)|should you|based on other|another e-?mail)\b")
RECHECK=re.compile(r"\bif you (?:would|wish|want)\b")
OPEN=re.compile(r"\b(?:remains? open|still (?:checking|working|reviewing|open)|not (?:yet )?(?:been )?(?:completed|processed)(?: yet)?|(?:we|team)(?:'ll| will)\b.{0,30}\b(?:review|check|search|delete|remove|process|suppress)|will be (?:deleted|removed|suppressed|processed)|cannot confirm|can't confirm|in progress|under review|next update|yet)\b")
LIMITED=re.compile(r"\b(?:beyond|longer than|for longer|other than|except|exception|under these terms|marketing database|outside|your request|record of receiving|receiv|so far|at this stage|newsletter|in our inbox)\b")
WEAK_THANKS=re.compile(r"\b(?:thank you|thanks) for\b")

def _read(text):
    """(meanings most likely first, the one it is sure about or '')."""
    if not isinstance(text,str):return [],''
    text=re.sub(r'https?://\S+?(?=[.,;:!?)]*(?:\s|$))','link',clean(text,MAX_TEXT).replace('\u2019',"'"));text=re.sub(r'\n[ \t]*\n','\n.\n',text)
    found,offered,closing,still,recheck=set(),set(),False,False,False
    for sentence in re.split(r'(?<=[.!?:;])\s+',hint_text(text)):
        sentence=re.sub(r"^(?:.{0,30}, )?after (?:(?!\bwill\b)[^,]){1,80}, ",'',re.sub(r"\bfor (?:more|further|additional) (?:information|details)(?: (?:about|on) (?!your)[^,]{1,60})?, ",'',sentence))
        sentence=re.sub(r'\bafter (?:[a-z]+ ){1,5}(?:search|review|check|investigation)\b','',sentence)
        if OPEN.search(sentence):still=True
        if WEAK_THANKS.search(sentence):offered.add('received')
        small=SMALL.search(sentence);maybe=MAYBE.search(sentence)
        def early(pattern):
            m=pattern.search(sentence);return m and not DOUBT.search(sentence[:m.end()])
        for kind,pattern in PATTERNS.items():
            if not pattern.search(sentence):continue
            if kind in ('done','no_record','denied') and maybe:continue
            if kind=='done' and not early(pattern):continue
            if kind=='no_record' and (LIMITED.search(sentence) or re.search(r'\b(?:without|sufficient|enough|problems?)\b',sentence)):
                still=True;continue
            if kind=='denied' and re.search(r'\bnot (?:yet )?(?:been )?(?:declined|refused|rejected|denied)\b|\brequests (?:sent|submitted)\b|\byet\b(?!,)|\bwithin \d+',sentence):continue
            if kind in ('use_form','confirm','more_info'):
                if small or WILL.search(sentence):continue
                if kind=='more_info' and PATTERNS['denied'].search(sentence) and not re.search(r'\b(?:please|need|require)\b',sentence):continue
                if kind=='use_form' and re.search(r'\b(?:received|status|we process|review of)\b',sentence):continue
                if OPTIONAL.search(sentence):offered.add(kind);recheck=recheck or bool(RECHECK.search(sentence));continue
            found.add(kind)
        if early(CLOSING) and not maybe:closing=True
    if closing:found.add('received' if still else 'done')
    settled=found&{'done','no_record','denied'}
    if not settled:found|=offered-{'received'}
    main=found-{'received'}
    if main=={'use_form','no_record'} or main=={'more_info','no_record'}:sure=(main-{'no_record'}).pop()  # an ask can wait on their list; a wrong "no record" would close the request
    elif len(main)==1:sure=next(iter(main))
    else:sure='received' if found=={'received'} else ''
    if sure=='no_record' and still or sure in ('no_record','done') and recheck:sure=''  # they offer to look again
    if not found:found=offered
    return [k for k in KINDS if k in found],sure

def suggest(text):
    """Every meaning the wording could have, most likely first. Untrusted hints only."""
    return _read(text)[0]

def guess(text):
    """The one meaning the wording clearly has, or '' when it is unclear or points two ways."""
    return _read(text)[1]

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
    if not sent:
        messagebox.showinfo(TITLE,'Centurion has not sent any emails for you yet, so there is no reply to sort.',parent=app.w)
        return None  # Callers wait for the window this returns.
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
        found,sure=_read(content());code=kind.get();text=OUTCOME.get(code,'')
        if not picked['kind']:
            asks=[k for k in found if k!='received']
            if len(asks)>1 and sure:text='It also mentions: '+', '.join(KINDS[k] for k in asks if k!=sure)+'. Check before saving. '+text
            elif found and not sure:text='Not sure what this one means. It mentions: '+', '.join(KINDS[k] for k in found)+'. Read it and choose what it says.'
            elif not found and content().strip():text='Centurion does not recognize this wording. Read it and choose what it says.'
        message.set(text);save.configure(state='normal' if code and who.get() else 'disabled')
    def read(_event=None):
        if not box.edit_modified():return
        box.edit_modified(False);picked['busy']=True
        try:
            if not picked['who']:who.set(company(content(),sent) or (next(iter(sent)) if len(sent)==1 else ''))
            if not picked['kind']:kind.set(guess(content()))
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
