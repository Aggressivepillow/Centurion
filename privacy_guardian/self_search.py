"""Search for me: one owner-started pass over the sites that publish pages about people.

Uses the optional Brave Search API once per site. Broker sites are never contacted, nothing is submitted, and
results stay in memory until the window closes. A result is a lead, not proof, and no result is not proof of absence.
"""
import re
import time
import tkinter as tk
from datetime import datetime,timezone
from queue import Empty,SimpleQueue
from threading import Event,Thread
from tkinter import messagebox,ttk
from urllib.parse import urlsplit
from .address_variants import parse
from .discovery import normalize,values
from .exposure import ExposureLedger,active_self,listing_url
from .search_api import MAX_MONTHLY,RUN_GAP,SearchBudget,SearchRefused,search

TITLE='Search for me'
# Only these kinds of site publish pages about individuals. Marketing and risk companies have nothing to search.
PUBLIC={'people_search':0,'People Search':0,'professional':1}
LABELS={'likely':'Likely you','possible':'Possible','none':'Nothing found','unchecked':"Couldn't check"}
ORDER=tuple(LABELS)
MAX_FAILURES=3
STATE_NAMES=dict(zip('AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC'.split(),
    'alabama,alaska,arizona,arkansas,california,colorado,connecticut,delaware,florida,georgia,hawaii,idaho,illinois,indiana,iowa,kansas,kentucky,louisiana,maine,maryland,massachusetts,michigan,minnesota,mississippi,missouri,montana,nebraska,nevada,new hampshire,new jersey,new mexico,new york,north carolina,north dakota,ohio,oklahoma,oregon,pennsylvania,rhode island,south carolina,south dakota,tennessee,texas,utah,vermont,virginia,washington,west virginia,wisconsin,wyoming,district of columbia'.split(',')))

def site_state(domain):
    """The state a one-state court or arrest site covers, or None for a national site."""
    m=re.fullmatch(r'([a-z]+)(?:arrests\.org|courtrecords\.us)',domain)
    return next((code for code,name in STATE_NAMES.items() if m and m[1] in (code.casefold(),name.replace(' ',''))),None)

def sites(registry,*,today=None,states=()):
    """Searchable sites, likeliest first: (broker, has a removal route in Centurion).

    One-state sites come last, and with states given only those states' sites are kept.
    """
    from .discovery_workbench import routes
    from .planning import PLANNING_ROUTES
    found={b.domain:b for b in routes(registry,today=today,include_research=True)}
    for b in registry.list():
        if b.domain in PLANNING_ROUTES:found.setdefault(b.domain,b)
    rows=[(b,b.domain in PLANNING_ROUTES) for b in found.values() if b.category in PUBLIC]
    if states:rows=[r for r in rows if site_state(r[0].domain) in (None,*states)]
    return sorted(rows,key=lambda r:(site_state(r[0].domain) is not None,PUBLIC[r[0].category],r[0].priority!='high',not r[1],r[0].name.casefold(),r[0].id))

def places(profile):
    """Distinct "City ST" from the profile's own complete US addresses."""
    result=[]
    for value in values(profile['attributes'],'addresses'):
        parsed=parse(value)
        if parsed and (place:=parsed[4]+' '+parsed[5]) not in result:result.append(place)
    return tuple(result)

def _name_shown(profile,text):
    for field in ('legal_name','aliases'):
        for name in values(profile['attributes'],field):
            parts=[re.escape(p) for p in normalize(name).split()]
            if not parts:continue
            first,last=parts[0],parts[-1]
            forms=[r'\W+'.join(parts)]
            if len(parts)>1:forms+=[first+r'\W+(?:\w+\W+)?'+last,last+r',\s*'+first]
            if any(re.search(r'(?<!\w)'+f+r'(?!\w)',text) for f in forms):return True
    return False

def _place_shown(profile,text):
    for place in places(profile):
        city,state=place.rsplit(' ',1)
        if re.search(r'(?<!\w)'+re.escape(normalize(city))+r'\W+(?:'+state.casefold()+'|'+STATE_NAMES[state]+r')(?!\w)',text):return True
    return False

def judge(profile,title,description):
    """Compare one result's text with the profile, locally. Returns (likely or possible, what matched)."""
    from .evidence import assess
    raw=' . '.join(x[:2000] for x in (title,description) if isinstance(x,str) and x.strip())
    text=normalize(raw)
    if not text or not _name_shown(profile,text):return 'possible','Name not shown in the preview'
    facts=assess(profile,raw)
    contact=[label for key,label in (('email_match','email'),('phone_match','phone')) if facts[key]]
    place=_place_shown(profile,text)
    matched=['name']+(['city'] if place else [])+contact
    # Another person's phone or email in the preview outweighs a shared city, never a matching contact.
    likely=bool(contact) or place and not facts['conflicting_contacts']
    return 'likely' if likely else 'possible','Matches: '+', '.join(matched)

def read(profile,broker,items):
    """Turn provider results into in-memory leads on this broker's own pages."""
    leads=[];seen=set()
    for item in items:
        url=item.get('url') if isinstance(item,dict) else None
        if not isinstance(url,str) or len(url)>2048 or any(ord(c)<33 or ord(c)==127 for c in url) or '\\' in url:continue
        try:
            p=urlsplit(url)
            if p.scheme!='https' or not p.hostname or p.username or p.password or p.port not in (None,443):continue
        except ValueError:continue
        if p.hostname!=broker.domain and not p.hostname.endswith('.'+broker.domain) or p.path in ('','/') and not p.query:continue
        try:save=listing_url(url,broker)
        except ValueError:save=None
        if (save or url) in seen:continue
        seen.add(save or url)
        result,why=judge(profile,item.get('title'),item.get('description'))
        title=item.get('title') if isinstance(item.get('title'),str) else ''
        title=' '.join(''.join(c if c.isprintable() else ' ' for c in title).split())[:150]
        leads.append({'result':result,'why':why,'title':title,'url':url,'save_url':save})
    return sorted(leads,key=lambda x:ORDER.index(x['result']))[:10]

def run(root,vault,registry,profile_id,key,broker_ids,*,confirmed=False,billing_confirmed=False,place='',transport=None,
        clock=lambda:datetime.now(timezone.utc),sleep=time.sleep,stop=None,emit=None):
    """Search each chosen site once. Emits a row per site; returns why the pass ended."""
    if confirmed is not True or billing_confirmed is not True:raise ValueError('Explicit search and billing confirmation required')
    allowed={b.id:b for b,_ in sites(registry,today=clock().date())}
    if not broker_ids or len(set(broker_ids))!=len(broker_ids) or any(i not in allowed for i in broker_ids):raise ValueError('Choose sites from the search list')
    vault.require_external_actions();profile=active_self(vault,profile_id)
    stop=stop or Event();emit=emit or (lambda row:None);ended='';failures=0;asked=0
    for i in broker_ids:
        if not ended:
            if stop.is_set():ended='stopped'
            elif SearchBudget(root).remaining(clock())<1:ended='limit'
            else:
                if asked:sleep(RUN_GAP+0.1)
                try:
                    vault.require_external_actions()
                    if active_self(vault,profile_id)!=profile:raise ValueError('Profile changed')
                except Exception:ended='changed'
                if stop.is_set():ended='stopped'
        if ended:
            emit({'broker_id':i,'result':'unchecked','leads':[]});continue
        asked+=1
        try:
            leads=search(root,vault,profile_id,allowed[i],key,confirmed=True,billing_confirmed=True,transport=transport,
                         now=clock(),gap=RUN_GAP,place=place,inspect=read)['leads']
            failures=0
            emit({'broker_id':i,'result':leads[0]['result'] if leads else 'none','leads':leads})
        except Exception as error:
            failures+=1
            if isinstance(error,SearchRefused):ended='refused'
            elif failures>=MAX_FAILURES:ended='unavailable'
            emit({'broker_id':i,'result':'unchecked','leads':[]})
    return ended or 'complete'

ENDINGS={'complete':'Finished.',
         'stopped':'Stopped. Click Start search to check the remaining sites.',
         'limit':f'Centurion’s limit of {MAX_MONTHLY} searches a month is used up. The remaining sites can be checked next month.',
         'refused':'Brave refused the search. Check your key, your plan and your spending limit, then try again.',
         'unavailable':'Brave could not be reached several times in a row, so the search stopped. Try again later.',
         'changed':'External actions were paused or your profile changed, so the search stopped.'}
HELP=('Centurion asks Brave Search about each site and compares the answers with your profile on this PC. The sites themselves are not '
      'visited and nothing is submitted. "Nothing found" only means Brave showed no page. The site may still list you.')

def saved_urls(app,v,profile):
    if not (app.core.root/'exposures.vault').is_file():return set()
    ledger=app.core.exposure_ledger(v)
    return {d['url'] for d in (ledger.get(r['id']) for r in ledger.list(v)) if d['profile_id']==profile}

def dialog(app,transport=None):
    def show(v):
        from .first_listing import dialog as add_dialog,own_profile
        profile=own_profile(app,v,TITLE)
        if profile is None:return
        if app.core.is_paused():
            return app.show_info(TITLE,'External actions are paused, and a search sends your name to Brave. Use Resume external actions on Removal plan first.')
        area=places(active_self(v,profile));lived={p[-2:] for p in area}
        rows=sites(app.core.registry,states=lived);skipped=len(sites(app.core.registry))-len(rows);routes={b.id:r for b,r in rows};names={b.id:b.name for b,_ in rows}
        status={i:None for i in names};leads={};state={'thread':None,'stop':Event(),'poll':None,'saved':saved_urls(app,v,profile)}
        d=tk.Toplevel(app.w);d.title(TITLE);d.geometry('980x640');d.minsize(860,560);d.transient(app.w)
        frame=ttk.Frame(d,padding=16);frame.pack(fill='both',expand=True)
        # Packed from the bottom first so the buttons stay visible when the display scale leaves less room.
        bar=ttk.Frame(frame);bar.pack(side='bottom',fill='x',pady=(8,0))
        ttk.Label(frame,text='Find sites that may list you',font=('Segoe UI',15,'bold')).pack(anchor='w')
        ttk.Label(frame,text=HELP,wraplength=920).pack(anchor='w',pady=6)
        top=ttk.Frame(frame);top.pack(fill='x',pady=2);actions=ttk.Frame(frame)
        key=tk.StringVar(d);agreed=tk.BooleanVar(d);near=tk.BooleanVar(d);message=tk.StringVar(d);detail=tk.StringVar(d)
        ttk.Label(top,text='Brave Search API key (not saved)').pack(side='left')
        entry=ttk.Entry(top,textvariable=key,show='*',width=30);entry.pack(side='left',padx=8,fill='x',expand=True)
        start=ttk.Button(actions,text='Start search');start.pack(side='left',padx=4)
        halt=ttk.Button(actions,text='Stop',state='disabled',command=lambda:(state['stop'].set(),message.set('Stopping after the current site...')));halt.pack(side='left',padx=4)
        free=ttk.Button(actions,text='Search without a key',command=lambda:(d.destroy(),app.guided_review_session()));free.pack(side='right')
        consent=ttk.Checkbutton(frame,text='Send my name and each site to Brave. I set a spending limit there.',variable=agreed);consent.pack(anchor='w',pady=2)
        nearby=ttk.Checkbutton(frame,text='Also send my city and state, which helps if my name is common',variable=near)
        if area:nearby.pack(anchor='w',pady=2)
        actions.pack(fill='x',pady=2);actions.lift()  # keep Tab order top to bottom
        ttk.Label(frame,textvariable=message,style='Warning.TLabel',wraplength=920).pack(anchor='w',pady=4)
        tree=app.tree(frame,[('Result',150),('Site',180),('Page',350),('Removal route',160)])
        ttk.Label(bar,textvariable=detail,wraplength=920).pack(anchor='w',pady=(0,6))
        view=ttk.Button(bar,text='Open page',state='disabled');view.pack(side='left',padx=4)
        add=ttk.Button(bar,text='Add as listing',state='disabled');add.pack(side='left',padx=4)
        ttk.Button(bar,text='Close',command=d.destroy).pack(side='right',padx=4)
        bar.lift()
        def pending():return [i for i in status if status[i] in (None,'unchecked')]
        def is_saved(lead):return lead['save_url'] in state['saved']
        def render():
            chosen=app.selected(tree);tree.delete(*tree.get_children());leads.clear();lines=[]
            for n,i in enumerate(status):
                row=status[i] if isinstance(status[i],dict) else None
                route='Yes' if routes[i] else 'Not yet'
                if row and row['leads']:
                    for k,lead in enumerate(row['leads']):
                        leads[f'{i}/{k}']=lead
                        lines.append((ORDER.index(lead['result']),n,f'{i}/{k}',('Already saved' if is_saved(lead) else LABELS[lead['result']],names[i],lead['title'] or lead['url'],route)))
                elif status[i]:
                    result=row['result'] if row else status[i]
                    lines.append((ORDER.index(result),n,i,(LABELS[result],names[i],'—',route)))
            for _,_,iid,cells in sorted(lines):tree.insert('','end',iid=iid,values=cells)
            if chosen and tree.exists(chosen):tree.selection_set(chosen)
            select()
        def summary():
            counts={k:0 for k in ORDER}
            for s in status.values():
                if s:counts[s['result'] if isinstance(s,dict) else s]+=1
            return ', '.join(f'{LABELS[k]}: {counts[k]}' for k in ORDER)
        def select(_event=None):
            lead=leads.get(app.selected(tree))
            view.configure(state='normal' if lead else 'disabled')
            add.configure(state='normal' if lead and lead['save_url'] and not is_saved(lead) else 'disabled')
            if not lead:return detail.set('')
            extra='' if lead['save_url'] else ' This address cannot be saved with Add a listing. Open the page, then use Custom URL removal on Exposure review.'
            detail.set(lead['why']+'. '+lead['url']+extra)
        def busy(on):
            start.configure(state='disabled' if on else 'normal');halt.configure(state='normal' if on else 'disabled')
            for w in (entry,consent,nearby,free):w.configure(state='disabled' if on else 'normal')
        def begin():
            secret=key.get().strip()
            if not secret:return message.set('Paste your Brave Search API key, or use Search without a key.')
            if not agreed.get():return message.set('Tick the first box to agree to what is sent.')
            todo=pending()
            if not todo:
                for i in status:status[i]=None
                todo=pending()
            events=SimpleQueue();state['stop']=Event();total=len(todo);done=[0]
            place=area[0] if area and near.get() else ''
            def work():
                try:ended=run(app.core.root,v,app.core.registry,profile,secret,todo,confirmed=True,billing_confirmed=True,place=place,transport=transport,stop=state['stop'],emit=events.put)
                except Exception:ended='changed'
                events.put(ended)
            def poll():
                state['poll']=None;changed=False;ended=None
                while True:
                    try:event=events.get_nowait()
                    except Empty:break
                    if isinstance(event,str):ended=event;break
                    status[event['broker_id']]=event if event['leads'] else event['result'];done[0]+=1;changed=True
                if changed:render()
                if ended:
                    busy(False);return message.set(ENDINGS[ended]+' '+summary())
                if changed:message.set(f'Checked {done[0]} of {total} sites. '+summary())
                state['poll']=d.after(150,poll)
            busy(True);message.set(f'Checking {total} sites, about two to three seconds each...')
            state['thread']=Thread(target=work,daemon=True);state['thread'].start();poll()
        def open_page():
            lead=leads.get(app.selected(tree))
            if lead and messagebox.askyesno(TITLE,'Open this page in your normal browser? The site may record your visit.',parent=d):
                import webbrowser
                webbrowser.open(lead['url'])
        def add_page():
            lead=leads.get(app.selected(tree))
            if not lead or not lead['save_url']:return
            child=add_dialog(app,lead['save_url'],v,profile)
            def back(event):
                if event.widget is not child or not d.winfo_exists():return
                state['saved']=saved_urls(app,v,profile);render();d.grab_set()
            child.bind('<Destroy>',back,add='+')
        def closed(event):
            if event.widget is not d:return
            state['stop'].set()
            if state['poll'] is not None:d.after_cancel(state['poll'])
        start.configure(command=begin);view.configure(command=open_page);add.configure(command=add_page)
        tree.bind('<<TreeviewSelect>>',select);d.bind('<Destroy>',closed,add='+');d.bind('<Escape>',lambda _:d.destroy())
        try:left=SearchBudget(app.core.root).remaining()
        except Exception:left=0
        message.set(f'{len(rows)} sites to check.'+(f' {skipped} court and arrest sites for states not in your profile are skipped.' if skipped else '')+f' {left} of {MAX_MONTHLY} searches left this month.'
                    +(' The likeliest sites are checked first.' if left<len(rows) else ''))
        d.grab_set();entry.focus_set()
    app.with_vault(show)
