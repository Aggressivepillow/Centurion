"""Check back: what happened after each request, when to look again, and one follow-up for a company that has not answered.

Centurion opens a saved page only in the owner's browser and only on a click. It never fetches one here. What the owner saw is
recorded as their own statement, not proof. A follow-up goes through auto_send's exact-message approval, daily limit,
duplicate guard and pause. Nothing is sent from this window.
"""
import tkinter as tk
from datetime import datetime,timedelta,timezone
from tkinter import messagebox,ttk
from . import laws,recheck,reply_sort,search_flow
from .desktop_layout import when
from .exposure import active_self
from .expanded_routes import NO_EMAIL
from .operations import PROCEDURES as FORMS
from .outbound import PROCEDURES as EMAILS
from .planning import PLANNING_ROUTES
from .removal import stamp
from .research_handoff import lead
from .service_cases import ServiceCases

TITLE='Check back'
NOT_LOOKED,STILL,GONE,BACK,UNSURE,NO_PAGE='Not looked yet','Still up','Gone','Back again','Could not tell','No page saved'
WAITING,WORKING,LATE,DONE,NEEDS,UNCLEAR='Waiting for an answer','Working on it','No answer in time','Says it is done','Needs something from you','Unclear if sent'
RESULTS=('gone','still','back','unsure')
SEEN={'gone':GONE,'still':STILL,'back':BACK,'unsure':UNSURE}
LISTING={'operator_observed_absent':GONE,'observed_recurrence':BACK,'review_required':UNSURE}
EMAIL={'smtp_accepted':WAITING,'acknowledged':WORKING,'completion_claimed':DONE,'manual_review':NEEDS,'recurrence':NEEDS,
       'reserved':UNCLEAR,'followup_reserved':UNCLEAR,'delivery_uncertain':UNCLEAR}
FORM={'submitted':WAITING,'acknowledged':WORKING,'completion_claimed':DONE,'manual_review':NEEDS,'recurrence':DONE}
CASE={'submitted':WAITING,'provider_claimed':DONE,'request_scope_reviewed':DONE,'review_required':NEEDS,'recurrence':DONE}
AGAIN=timedelta(days=30);RETRY=timedelta(days=7)

def _after(at,delta):return stamp(datetime.fromisoformat(at)+delta)

def day(at):
    """The date on this PC for a stored time."""
    return (when(at) or '')[:10]

def looks(ledger):
    """The owner's latest look at each page that is not a confirmed match, by listing."""
    with ledger.connect() as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='listing_looks'").fetchone():return {}
        rows=db.execute('SELECT exposure_id,looked,result FROM listing_looks WHERE id IN (SELECT max(id) FROM listing_looks GROUP BY exposure_id)')
        return {r['exposure_id']:dict(r) for r in rows if r['result'] in RESULTS}

def _requests(core,v,profile,now):
    """This profile's requests in one shape, by (kind, key)."""
    from .mail_evidence import receipts
    from .inbox_auto import pending_reviews
    verified=receipts(core.delivery)
    reply_cases={item['request_id'] for item in pending_reviews(core.delivery,v)
                 if item['profile_id']==profile}
    out={};replaced={};replies=reply_sort.notes(core.delivery)
    law=core.delivery.jurisdiction(profile);limit=timedelta(days=laws.JURISDICTIONS[law]['deadline_days'] if law else 45)
    def add(kind,key,pid,state,status,asked,updated,due):
        # A company that has written back gets the usual legal time to finish. One that has not is late at its check-back date.
        if status==WORKING and due and asked:due=max(due,_after(asked,limit))
        if status in (WAITING,WORKING) and due and due<=stamp(now):status=LATE
        out[(kind,key)]={'kind':kind,'key':key,'pid':pid,'state':state,'status':status,'asked':asked,'updated':updated,'due':due}
    for r in core.delivery.list():
        if r['profile_id']!=profile or r['procedure_id'] not in EMAILS:continue
        add('email',r['id'],r['procedure_id'],r['state'],EMAIL.get(r['state'],NEEDS),r['created'],r['updated'],r['next_review'])
        out[('email',r['id'])]['sent_copy']=r['id'] in verified
        out[('email',r['id'])]['unreviewed_reply']=r['id'] in reply_cases
        meaning=replies.get(r['id'])
        if meaning and meaning['current'] and meaning['kind']=='bounced' and r['state']=='manual_review':
            out[('email',r['id'])].update(failure=True,status='Delivery failed')
        if meaning and meaning['current'] and meaning['kind']=='denied':out[('email',r['id'])]['denied']=True
        if meaning and meaning['current'] and r['state']=='completion_claimed':
            out[('email',r['id'])]['status']=reply_sort.STATUS.get(meaning['kind'],DONE)
            if meaning['kind']=='vendor_claim':out[('email',r['id'])]['vendor']=True
        if r['procedure_id'] in NO_EMAIL or meaning and meaning['current'] and meaning['kind']=='use_form':
            replaced[('email',r['id'])]=PLANNING_ROUTES.get(reply_sort.domain_of(r['procedure_id']))
    sent={};manual_email=set()
    for h in core.operations.history():
        if h['action'] in ('record_submitted','manual_email_sent'):
            sent[h['procedure_id']]=h['at']
            if h['action']=='manual_email_sent':manual_email.add(h['procedure_id'])
            else:manual_email.discard(h['procedure_id'])
    for c in core.operations.status(now=now)['cases']:
        if c['state'] in FORM and c['procedure_id'] in FORMS:
            add('form',c['procedure_id'],c['procedure_id'],c['state'],FORM[c['state']],sent.get(c['procedure_id'],c['updated']),c['updated'],c['due'])
            if c['procedure_id'] in manual_email:out[('form',c['procedure_id'])]['manual_email']=True
    if (core.root/'exposures.vault').is_file():
        service=ServiceCases(core.root,v)
        for r in service.list(now,profile_id=profile):
            if r['service_id']!='broker-form' or r['state'] not in CASE:continue
            c=service.get(r['id']);asked=next((h['at'] for h in reversed(c['history']) if h['state']=='submitted'),c['updated'])
            add('case',c['target'],None,c['state'],CASE[c['state']],asked,c['updated'],c['next_review']);out[('case',c['target'])]['case']=r['id']
    # The company takes this request only by form and the owner sent that form, so the form is the one to follow.
    for email,form in replaced.items():
        if form in out:del out[email]
    return out

def _find(requests,by_pid,broker,data):
    kind,pid=PLANNING_ROUTES.get(broker.domain,(None,None))
    return by_pid.get((kind,pid)) or requests.get(('case',data['url'].split('?')[0]))

def _seen(i,data,request,seen,hints):
    """(what the page last showed, when), from the owner's own look."""
    if data['confidence']=='high_confidence':
        status=LISTING.get(data['state'],STILL if data['updated']>request['asked'] else NOT_LOOKED);at=data['updated']
    else:
        look=seen.get(i);status=SEEN[look['result']] if look else NOT_LOOKED;at=look['looked'] if look else ''
    hint=hints.get(i)
    return status,at,bool(hint and hint['result']=='may_be_back' and hint['checked']>at)

def _plan(row,now):
    """Fill in when to act and what to do. One next step per row, most useful first."""
    from .auto_send import DESTINATIONS
    from .auto_followup import GRACE
    patience=GRACE+row.get('wait',timedelta(0))
    r=row['request'];listing=row['listing'];late=r['status']==LATE;fresh=bool(row['seen']) and row['seen']>=r['updated']
    open_request=r['status'] in (WAITING,WORKING,LATE)
    def step(text,due,**more):row.update(next=text,due=due,**more)
    ask=lambda text:step(text,stamp(now),ask=True)
    look='Open the page and say what you see.'
    if r.get('failure'):step('Delivery failed. Check the official privacy page before trying another route.',stamp(now))
    elif r.get('unreviewed_reply'):step('Review the matched Gmail reply.',stamp(now))
    elif r.get('vendor') and listing==NO_PAGE:step('Third-party erasure claim. Confirm the sender with the company.',stamp(now))
    elif row.get('blocked') and listing==NOT_LOOKED:step('Automated check blocked. Inspect the original page manually.',stamp(now))
    elif row['hint'] and listing!=BACK:step('It may be back. '+look,stamp(now))
    elif listing==GONE:step('Nothing now. Look again on this date.' if _after(row['seen'],AGAIN)>stamp(now) else 'Make sure it is still gone. '+look,_after(row['seen'],AGAIN))
    elif r['status']==UNCLEAR:
        if r.get('sent_copy'):step('Centurion found the message in Gmail Sent. Review the delivery record.',stamp(now))
        else:step('Look for this message in Gmail Sent before considering another request.',stamp(now))
    elif r['status']==NEEDS:step('Open Next steps to see what they asked for.',stamp(now))
    # A form request cannot be recorded again before its check-back date.
    elif listing==BACK and (not open_request or fresh and (late or r['kind']!='form')):ask('It came back. Ask them again.')
    elif not open_request:
        if listing==NO_PAGE:step('No saved listing. Track an original page if available. A reply alone cannot verify removal.',None)
        elif listing==STILL and fresh:ask('It is still there. Ask them again.')
        elif listing==UNSURE and fresh:step('Try again. '+look,_after(row['seen'],RETRY))
        else:step('Check it yourself. '+look,r['updated'])
    elif not late and row.get('emailed')=='owner':step('They may have emailed a link to confirm. Look in your opt-out Gmail.',r['due'])
    elif not late:step('Nothing now. Wait for them until this date.',r['due'])
    elif row.get('auto') and not row['followed_up'] and listing!=BACK and r['kind']=='email' and r['pid'] in DESTINATIONS and _after(r['due'],patience)>stamp(now):
        step('Centurion sends the follow-up by itself.',_after(r['due'],patience))
    elif row['approved']:step('Your follow-up is approved. Setup checklist sends it.',None)
    elif listing!=NO_PAGE and not (row['seen'] and row['seen']>=r['due']):step('They are late. '+look,r['due'])
    elif listing==UNSURE:step('Try again. '+look,_after(row['seen'],RETRY))
    elif r['kind']=='email' and r['pid'] in DESTINATIONS and not row['followed_up']:step('They are late. Read the follow-up email.',r['due'],followup=True)
    else:ask('They have not answered your follow-up. Ask another way.' if row['followed_up'] else 'They are late. Ask them again.')
    row['now']=bool(row['due'] and row['due']<=stamp(now))
    return row

def rows(core,v,profile,*,now=None):
    """Every request of this profile and each page it covers, what needs the owner first."""
    from . import auto_followup,auto_send
    active_self(v,profile);now=(now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    requests=_requests(core,v,profile,now);by_pid={(r['kind'],r['pid']):r for r in requests.values() if r['pid']}
    try:approved={a['request_id'] for a in auto_send.pending(core.root,v,now=now) if a.get('kind')=='followup'}
    except ValueError:approved=set()
    names={b.domain:b.name for b in core.registry.list()};out={};covered=set();auto=auto_followup.active(core.root,v,now)
    from . import confirm_links,options
    try:chosen=options.load(v)
    except ValueError:chosen=options.checked({});auto=False
    emailed=confirm_links.notes(core.delivery,(now-confirm_links.WINDOW).isoformat())
    def base(r,site):return {'emailed':emailed.get(r['pid']) if r['kind']=='form' else None,'site':site,'request':r,'exposure':None,'data':None,'listing':NO_PAGE,'seen':'','hint':False,'ask':False,'followup':False,
                             'approved':r['key'] in approved,'auto':auto and not options.skips(chosen,r['kind'],r['pid']),'wait':options.wait(chosen),'followed_up':r['kind']=='email' and core.delivery.followup_used(r['key'])}
    if (core.root/'exposures.vault').is_file():
        brokers={b.id:b for b in core.registry.list()};seen=looks(core.delivery);hints=recheck._last(core.delivery);blocked=recheck.blocked(core.delivery)
        for i,data in core.exposure_ledger(v).active_snapshot(v):
            broker=brokers.get(data['broker_id'])
            if data['profile_id']!=profile or broker is None:continue
            r=_find(requests,by_pid,broker,data)
            if r is None:continue
            covered.add((r['kind'],r['key']));status,at,hint=_seen(i,data,r,seen,hints)
            prior=hints.get(i)
            evidence=recheck.url_evidence(data,prior)
            out[i]=_plan(dict(base(r,broker.name),exposure=i,data=data,blocked=i in blocked,domain=broker.domain,listing=status,seen=at,hint=hint,url_evidence=evidence),now)
            if evidence and not r.get('failure') and r['status']!=NEEDS:
                delay=AGAIN if evidence=='url_confirmed' else timedelta(days=1)
                due=_after(prior['checked'],delay)
                out[i].update(next=recheck.LABELS[evidence]+'. Check the original page.',due=due,
                              now=due<=stamp(now),followup=False,ask=False)
    for (kind,key),r in requests.items():
        if (kind,key) in covered or kind=='case':continue
        site=names.get(reply_sort.domain_of(r['pid']),EMAILS[r['pid']]['target']) if kind=='email' else FORMS[r['pid']]['broker']
        out[kind+':'+key]=_plan(base(r,site),now)
    from .complaint import mark
    mark(core,profile,out,now=now)
    return dict(sorted(out.items(),key=lambda x:(not x[1]['now'],x[1]['due'] is None,x[1]['due'] or '',x[1]['site'].casefold())))

def summary(found):
    if not found:return 'No requests yet. Send one from Next steps, then come back here.'
    count=lambda status:sum(r['listing']==status for r in found.values());n=sum(r['now'] for r in found.values())
    pages=[f'{count(s)} {text}' for s,text in ((GONE,'gone'),(STILL,'still up'),(BACK,'back again')) if count(s)]
    return (f'{n} need'+('s' if n==1 else '')+' you now. ' if n else 'Nothing needs you today. ')+('Pages: '+', '.join(pages)+'.' if pages else 'No pages checked yet.')

def record_look(core,v,exposure_id,result,*,expected,attested=False,now=None):
    """Save what the owner saw on the saved page. Contacts nobody and proves nothing about the company's own records."""
    if attested is not True or result not in ('gone','still','unsure'):raise ValueError('Look at the page first')
    now=now or datetime.now(timezone.utc);ledger=core.exposure_ledger(v);data=ledger.get(exposure_id)
    if data!=expected:raise ValueError('Listing changed')
    active_self(v,data['profile_id'])
    if data['confidence']=='high_confidence':
        if result=='still':return ledger.record(v,exposure_id,'present',attested=True,now=now,expected=expected)
        from .listing_verification import record
        return record(core.root,v,core.registry,core.delivery,exposure_id,data['url'],'explicit_listing_not_found' if result=='gone' else 'inconclusive',
                      expected=expected,attested=True,now=now)
    # The encrypted listing record accepts a verdict only for a confirmed match, so an unconfirmed page keeps the owner's word here.
    prior=looks(core.delivery).get(exposure_id)
    if prior and stamp(now)<prior['looked']:raise ValueError('Look predates the saved one')
    with core.delivery.connect() as db:
        db.execute('CREATE TABLE IF NOT EXISTS listing_looks(id INTEGER PRIMARY KEY, exposure_id TEXT NOT NULL, looked TEXT NOT NULL, result TEXT NOT NULL)')
        was=[r[0] for r in db.execute("SELECT result FROM listing_looks WHERE exposure_id=? AND result!='unsure' ORDER BY id DESC LIMIT 1",(exposure_id,))]
        if result=='still' and was and was[0] in ('gone','back'):result='back'
        db.execute('INSERT INTO listing_looks(exposure_id,looked,result) VALUES (?,?,?)',(exposure_id,stamp(now),result))
    return result

def link(row,today):
    """Where to ask again: a page Centurion already knows, never one from a reply."""
    r=row['request']
    if r['kind']=='form':return FORMS[r['pid']]['form']
    if r['kind']=='email':return search_flow.form_link(r['pid'],today)[0]
    found=lead(row['domain'])
    return found['form'] if found and search_flow._fresh(found['research_date'],today) else row['data']['url']

def asked_again(core,v,profile,row,*,attested=False,now=None):
    """Record that the owner asked the company again themself, which starts a new wait. Contacts nobody."""
    if attested is not True or not row['ask']:raise ValueError('Ask them first')
    active_self(v,profile);r=row['request'];now=now or datetime.now(timezone.utc)
    if r['kind']=='form':
        for action in {'submitted':('record_followup',),'acknowledged':('record_followup',),'completion_claimed':('record_recurrence','record_submitted'),
                       'recurrence':('record_submitted',)}[r['state']]:core.operations.record(r['key'],action,attested=True,now=now)
    elif r['kind']=='case':
        service=ServiceCases(core.root,v)
        for state in ('review_required','submitted'):service.record(r['case'],state,attested=True,now=now)
    else:
        current=next(x for x in core.delivery.list() if x['id']==r['key'])
        if (current['state'],current['updated'])!=(r['state'],r['updated']):raise ValueError('Request changed')
        for event in ('manual_review','acknowledged'):core.delivery.review(r['key'],event,attested=True,now=now,vault=v)

def dialog(app,v,profile,*,start=None):
    from . import auto_send
    from .oauth_store import OAuthStore
    core=app.core;found={}
    # Opened only when needed: the saved mailbox is unavailable while external actions are paused.
    args=lambda:(core.root,v,core.registry,core.delivery,core.operations,OAuthStore(core.root,v))
    d=tk.Toplevel(app.w);d.title(TITLE);d.geometry('1040x620');d.minsize(960,520);d.transient(app.w)
    frame=ttk.Frame(d,padding=16);frame.pack(fill='both',expand=True)
    bar=ttk.Frame(frame);bar.pack(side='bottom',fill='x',pady=(8,0))
    head=tk.StringVar(d);detail=tk.StringVar(d);note=tk.StringVar(d)
    ttk.Label(frame,text='What happened after you asked',font=('Segoe UI',15,'bold')).pack(anchor='w')
    ttk.Label(frame,textvariable=head,wraplength=960).pack(anchor='w',pady=(4,2))
    ttk.Label(frame,textvariable=note,style='Warning.TLabel',wraplength=960).pack(anchor='w',pady=(0,4))
    tree=app.tree(frame,[('Site',190),('Your page',120),('The company',180),('When',100),('What to do',400)]);tree.configure(height=12);tree.say('No requests yet. Send one from Next steps first.')
    ttk.Label(bar,textvariable=detail,wraplength=960).pack(anchor='w',pady=(0,6))
    first=ttk.Frame(bar);first.pack(fill='x');second=ttk.Frame(bar);second.pack(fill='x',pady=(6,0))
    def button(parent,text,command,side='left'):
        b=ttk.Button(parent,text=text,command=command);b.pack(side=side,padx=(0,6) if side=='left' else 0);return b
    needs_you=tk.BooleanVar(d, value=False)
    def refresh(text=''):
        chosen=app.selected(tree) or start;found.clear();found.update(rows(core,v,profile));tree.delete(*tree.get_children())
        for key,r in found.items():
            if needs_you.get() and not r['now']:continue
            label={'url_confirmed':'Missing twice','url_missing':'Missing once'}.get(r.get('url_evidence'),r['listing'])
            tree.insert('','end',iid=key,values=(r['site'],label,'Follow-up approved' if r['approved'] else r['request']['status'],'Now' if r['now'] else day(r['due']),r['next']))
        if chosen in found and tree.exists(chosen):tree.selection_set(chosen);tree.see(chosen)
        elif tree.get_children():tree.selection_set(tree.get_children()[0])
        head.set(summary(found));note.set(text);select()
    def current():return found.get(app.selected(tree))
    def select(_event=None):
        r=current();on=lambda b,yes:b.configure(state='normal' if yes else 'disabled')
        on(track,r and r['request']['kind'] in ('email','form'))
        on(reply,r and r['request'].get('unreviewed_reply'))
        on(find,r and r['request']['kind'] in ('email','form'))
        on(verify,r and r['exposure'] and (not r.get('blocked') or r['data'].get('verify_since')))
        verify.configure(text='Stop URL checks' if r and (r['data'] or {}).get('verify_since') else 'Verify URL')
        for b in (page,gone,still,unsure):on(b,r and r['exposure'])
        still.configure(text='It is back' if r and r['listing'] in (GONE,BACK) else 'Still there')
        on(follow,r and (r['followup'] or r['approved']));follow.configure(text='Cancel follow-up' if r and r['approved'] else 'Read follow-up')
        failure=bool(r and r['request'].get('failure'))
        on(again,r and (r['ask'] or failure));again.configure(text='Privacy page' if failure else 'Ask again')
        on(asked,r and r['ask']);on(complain,r and r['complain'])
        if not r:return detail.set('')
        x=r['request'];parts=['Asked '+day(x['asked'])+(' by email.' if x['kind']=='email' or x.get('manual_email') else ' with their form.')]
        if r['data'] and r['data']['confidence']!='high_confidence':parts.append('Identity unverified. Check the original before recording a result.')
        if x.get('sent_copy'):parts.append('Matched in Gmail Sent.')
        if r['seen'] and r['listing'] not in (NO_PAGE,NOT_LOOKED):parts.append('You last looked '+day(r['seen'])+'.')
        if r.get('blocked'):parts.append('Site blocked automated checks. Review manually.')
        if r.get('url_evidence'):parts.append('The URL returned 404 or 410. This cannot prove database deletion.')
        if r['followed_up']:parts.append('You already sent the one follow-up.')
        if r['filed']:parts.append('You filed a complaint '+day(r['filed'])+'.')
        elif r['complain']:parts.append({'silent':'Their time to answer is up. Send the follow-up first, then complain if they stay silent.' if r['followup'] else 'Their time to answer is up, so you can complain.','denied':'They said no, so you can complain.','still':'They said it was done but you still see it, so you can complain.'}[r['complain']])
        detail.set(' '.join(parts))
    def running():
        if not core.is_paused():return True
        note.set('External actions are paused. Resume them on Removal plan first.');return False
    def find_page():
        from .exposure import launch_search
        r=current()
        if not r or not running():return
        req=r['request']
        brokers=[b for b in core.registry.list() if PLANNING_ROUTES.get(b.domain)==(req['kind'],req['pid'])]
        broker=next((b for b in brokers if b.domain==r.get('domain')),None) or next(iter(brokers),None)
        if not broker:return note.set('No mapped site. Use Search for me.')
        if not messagebox.askyesno(TITLE,'Search Google for your saved name on '+broker.domain+'? Google will receive both. Use Track page to save only your own original listing.',parent=d):return
        try:launch_search(v,profile,broker,confirmed=True)
        except (ValueError,OSError):note.set('Search unavailable. Check your profile or pause settings.')
    def verify_page():
        from .listing_tracking import allow_checks
        from tkinter import simpledialog
        r=current()
        if not r or not r['exposure']:return
        i=r['exposure'];data=r['data'];allow=not data.get('verify_since')
        if allow and not running():return
        try:
            if allow and data['confidence']!='high_confidence':
                text=simpledialog.askstring(TITLE,'Paste the visible text of your own single listing, including your name, email and phone. Matching happens locally. No excerpt is saved.\n\n'+data['url'],parent=d)
                if not text or not messagebox.askyesno(TITLE,'Did you just see this exact record on the saved page?',parent=d):return
                broker=next(b for b in core.registry.list() if b.id==data['broker_id'])
                result=core.exposure_ledger(v).record_excerpt(v,i,broker,data['url'],text,expected=data,attested=True)
                refresh()
                if result['classification']!='corroborated_presence':return note.set('Identity inconclusive. Keep checking this listing manually.')
                data=found[i]['data']
            question=('Allow scheduled HTTPS status checks on this exact public URL? Confirm the site permits them. The site sees each visit. Checks run monthly and repeat a missing result after at least 24 hours. No redirects or sign-ins.' if allow else
                      'Stop extra URL verification? Standard monthly checks remain enabled for previously eligible sites.')
            if not messagebox.askyesno(TITLE,question+'\n\n'+data['url'],parent=d):return
            allow_checks(core,v,i,data,allow=allow,confirmed=True)
            refresh('URL verification enabled for the next scheduled run.' if allow else 'Extra verification stopped.')
        except (ValueError,KeyError,StopIteration) as e:refresh(str(e) or 'Refresh your saved page first.')
    def track_page():
        from tkinter import simpledialog
        from .listing_tracking import track
        row=current()
        if not row:return
        req=row['request']
        url=simpledialog.askstring(TITLE,'Paste the original public listing for '+row['site']+'. This saves it for review without visiting it.',parent=d)
        if not url:return
        try:i=track(core,v,profile,req['kind'],req['pid'],url.strip(),confirmed=True)
        except ValueError as e:return note.set(str(e))
        refresh('Page saved for review. A blocked page cannot confirm removal.')
        if i in found:tree.selection_set(i);tree.see(i);select()
    def open_page():
        r=current()
        if not r or not r['exposure'] or not running():return
        if not messagebox.askyesno(TITLE,'Open your saved page in your normal browser? The site can see the visit.\n\n'+r['data']['url'],parent=d):return
        from .listing_verification import open_original
        try:open_original(core.root,v,core.registry,core.delivery,r['exposure'],confirmed=True)
        except Exception:return note.set('The page was not opened. Try again.')
        note.set('To keep a picture as proof, press Windows+Shift+S on the page, then click Screenshots.')
    def saw(result):
        r=current()
        if not r or not r['exposure']:return
        question={'gone':'Did you open your saved page on '+r['site']+', and is your listing gone?\n\nOnly say yes if the page loaded and you are not on it. A sign-in page, a robot check or an error is not an answer.',
                  'still':'Did you open your saved page on '+r['site']+' and see yourself there?',
                  'unsure':'Could you not tell, for example because of a sign-in page, a robot check or an error? Centurion will ask you to try again in a week.'}[result]
        if not messagebox.askyesno(TITLE,question,parent=d):return
        try:record_look(core,v,r['exposure'],result,expected=r['data'],attested=True)
        except Exception:return refresh('Not saved. This page changed meanwhile, so check it again.')
        refresh('Saved. '+r['site']+': '+found[r['exposure']]['next']+(' Click Screenshots to keep an after picture.' if result=='gone' else ''))
    def follow_up():
        r=current()
        if not r:return
        if r['approved']:
            try:auto_send.revoke_followup(core.root,v,r['request']['key'])
            except Exception:return note.set('Not cancelled. Use Revoke standing approvals on Removal plan.')
            app.refresh_mode();return refresh('Follow-up cancelled. Nothing was sent.')
        if not r['followup'] or not running():return
        try:msg,digest=auto_send.preview_followup(*args(),r['request']['key'])
        except LookupError:return note.set('No follow-up can be sent for this request. A reply may be waiting in Inbox queue, or the company needs a fresh check.')
        except Exception:return note.set('Finish Setup checklist first, then come back here.')
        if not messagebox.askyesno(TITLE,'First check your mailbox. Only say yes if '+r['site']+' has not answered.\n\n'
            f"To: {msg['To']}\nFrom: {msg['From']}\nSubject: {msg['Subject']}\n\n{msg.get_content()}\nApprove this one follow-up? Setup checklist sends it once, exactly as shown, within 30 days.",parent=d):return
        try:auto_send.grant_followup(*args(),r['request']['key'],digest,confirmed=True,mailbox_reviewed=True)
        except Exception:return refresh('Not approved. Something changed, so read it again.')
        app.refresh_mode();refresh('Follow-up approved. It counts toward the same daily limit as your other emails.')
    def ask_again():
        r=current()
        if r and r['request'].get('failure') and running():
            try:
                import webbrowser
                req=r['request']
                if req['kind']!='email' or not search_flow._fresh(EMAILS[req['pid']]['reviewed'],datetime.now(timezone.utc).date()):raise ValueError
                url=EMAILS[req['pid']]['source']
                if not url.startswith('https://'):raise ValueError
                if not messagebox.askyesno(TITLE,'Open the reviewed privacy page to find another route? No email will be resent.\n\n'+url,parent=d):return
                v.require_external_actions();active_self(v,profile)
                webbrowser.open(url)
            except Exception:note.set('Check the current official instructions manually.')
            return
        if not r or not r['ask'] or not running():return
        url=link(r,datetime.now(timezone.utc).date())
        if not messagebox.askyesno(TITLE,'Open this in your normal browser? Ask them again there yourself, then come back and click I asked again.\n\n'+url,parent=d):return
        try:
            v.require_external_actions();active_self(v,profile)
            if r['request']['kind']=='form':core.launch(r['request']['key'],confirmed=True)
            else:
                import webbrowser
                webbrowser.open(url)
        except Exception:note.set('This link is due for a fresh check, so Centurion did not open it.')
    def done():
        r=current()
        if not r or not r['ask'] or not messagebox.askyesno(TITLE,'Did you ask '+r['site']+' again, and did they accept it?',parent=d):return
        try:asked_again(core,v,profile,r,attested=True)
        except Exception:return refresh('Not saved. This request changed meanwhile, so check it again.')
        refresh('Saved. Centurion will remind you to check back in two weeks.')
    def next_steps():d.destroy();app.next_steps()
    def google():
        from . import google_cleanup
        d.destroy();google_cleanup.dialog(app,v,profile)
    def screenshots():
        from . import page_screenshots
        r=current();d.destroy();page_screenshots.dialog(app,v,profile,start=r['exposure'] if r else None)
    find=button(first,'Find page',find_page)
    track=button(first,'Track page',track_page)
    verify=button(first,'Verify URL',verify_page)
    page=button(first,'Open page',open_page);gone=button(first,'It is gone',lambda:saw('gone'));still=button(first,'Still there',lambda:saw('still'))
    unsure=button(first,'Could not tell',lambda:saw('unsure'))
    follow=button(second,'Read follow-up',follow_up);again=button(second,'Ask again',ask_again);asked=button(second,'I asked again',done)
    button(second,'Close',d.destroy,'right');button(second,'Next steps',next_steps);button(second,'Clear from Google',google)
    third=ttk.Frame(bar);third.pack(fill='x',pady=(6,0))
    ttk.Checkbutton(third,text='Needs you only',variable=needs_you,command=refresh).pack(side='left',padx=(0,6))
    def file_complaint():
        from . import complaint
        r=current()
        if not r or not r['complain']:return
        try:complaint.dialog(app,v,profile,r,parent=d,after=lambda text:(d.grab_set(),refresh(text)))
        except ValueError:note.set('The complaint pages are due for a fresh check, so Centurion did not open this.')
    def recover_originals():
        from .original_discovery_ui import show
        d.destroy()
        show(app,v,profile)
    button(third,'Recover original listings',recover_originals)
    button(third,'Screenshots',screenshots)
    complain=button(third,'File a complaint',file_complaint)
    def review_reply():
        d.destroy()
        app.automatic_inbox_handling()
    reply=button(third,'Review replies',review_reply)
    tree.bind('<<TreeviewSelect>>',select);d.bind('<Escape>',lambda _:d.destroy())
    refresh();d.grab_set();d.focus_set()
    return d

def show(app):
    from .first_listing import own_profile
    def run(v):
        profile=own_profile(app,v,TITLE)
        if profile is not None:dialog(app,v,profile)
    app.with_vault(run)
