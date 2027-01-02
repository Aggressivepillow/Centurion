"""Search for me: one owner-started pass over the sites that publish pages about people.

Free ways: grouped searches in the owner's browser that the owner copies back (search_browser), or a results file made
outside Centurion (search_import). With the owner's own Brave Search API key the pass runs by itself, one search per site.
Centurion never contacts broker sites here, nothing is submitted, and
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
from .desktop_theme import show_in_row
from .local_storage import reading
from . import search_api
from .search_api import MAX_MONTHLY,RUN_GAP,SearchBudget,SearchRefused,search

TITLE='Search for me'
# Only these kinds of site publish pages about individuals. Marketing and risk companies have nothing to search.
PUBLIC={'people_search':0,'People Search':0,'professional':1}
LABELS={'likely':'Likely you','possible':'Possible','none':'Nothing found','unchecked':"Couldn't check"}
ORDER=tuple(LABELS)
MAX_FAILURES=3
# "495 people found", "70,572 matches", "80,365 John Smith's profiles"
MANY=re.compile(r"\((?!1\s)\d[\d,]*\s+found\)|(?<![\d,.-])(?!1\s)\d[\d,]*\s+(?:people\b|matches\b|records for\b)|\bfound\s+(?!1\s)\d[\d,]*\s+(?:[^\W\d][\w.'’-]*\s+){0,4}profiles\b",re.I)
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
    from .planning import PLANNING_ROUTES,first_rank
    found={b.domain:b for b in routes(registry,today=today,include_research=True)}
    for b in registry.list():
        if b.domain in PLANNING_ROUTES:found.setdefault(b.domain,b)
    rows=[(b,b.domain in PLANNING_ROUTES) for b in found.values() if b.category in PUBLIC]
    if states:rows=[r for r in rows if site_state(r[0].domain) in (None,*states)]
    return sorted(rows,key=lambda r:(site_state(r[0].domain) is not None,PUBLIC[r[0].category],first_rank(r[0].domain),r[0].priority!='high',not r[1],r[0].name.casefold(),r[0].id))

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
    many=bool(MANY.search(raw))
    # Another person's phone or email, or a list of many people, outweighs a shared city, never a matching contact.
    likely=bool(contact) or place and not facts['conflicting_contacts'] and not many
    return 'likely' if likely else 'possible','Matches: '+', '.join(matched)+('. Looks like a list of people with this name' if many and not contact else '')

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
        from .search_browser import shown
        fields=shown(profile,item)
        if not all(k in fields for k in ('legal_name','phones','emails')):fields={}
        leads.append({'shown':fields,'result':result,'why':why,'title':title,'url':url,'save_url':save})
    return sorted(leads,key=lambda x:ORDER.index(x['result']))[:10]

def run(root,vault,registry,profile_id,key,broker_ids,*,confirmed=False,billing_confirmed=False,place='',transport=None,
        clock=lambda:datetime.now(timezone.utc),sleep=time.sleep,stop=None,emit=None):
    """Search each chosen site once. Emits a row per site; returns why the pass ended."""
    if confirmed is not True or billing_confirmed is not True:raise ValueError('Explicit search and billing confirmation required')
    allowed={b.id:b for b,_ in sites(registry,today=clock().date())}
    if not broker_ids or len(set(broker_ids))!=len(broker_ids) or any(i not in allowed for i in broker_ids):raise ValueError('Choose sites from the search list')
    vault.require_external_actions();profile=active_self(vault,profile_id)
    from .search_browser import previewed
    stop=stop or Event();emit=emit or (lambda row:None);ended='';failures=0;asked=0
    def send(payload,secret):
        # Preparing a search takes a moment. If the owner stops or closes the window meanwhile, the name is not sent.
        if stop.is_set():raise ValueError('Stopped')
        return (transport or search_api.request_api)(payload,secret)
    shorter=bool(search_api.short_name(profile))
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
            look=lambda **short:search(root,vault,profile_id,allowed[i],key,confirmed=True,billing_confirmed=True,transport=send,
                                       now=clock(),gap=RUN_GAP,place=place,inspect=previewed,**short)['leads']
            leads=look()
            if not leads and shorter:
                # Nothing under the full name is not an answer yet: most sites leave the middle name out.
                sleep(RUN_GAP+0.1);leads=look(short=True)
            failures=0
            emit({'broker_id':i,'result':leads[0]['result'] if leads else 'none','leads':leads})
        except Exception as error:
            failures+=1
            if isinstance(error,SearchRefused):ended='refused'
            elif stop.is_set():ended='stopped'
            elif failures>=MAX_FAILURES:ended='unavailable'
            emit({'broker_id':i,'result':'unchecked','leads':[]})
    return ended or 'complete'

ENDINGS={'complete':'Finished.',
         'stopped':'Stopped. Start again to check the remaining sites.',
         'limit':f'Centurion’s limit of {MAX_MONTHLY} searches a month is used up. The remaining sites can be checked next month.',
         'refused':'Brave refused the search. Your free searches for this month may be used up, or the key is wrong. Check both on the Brave website.',
         'unavailable':'Brave could not be reached several times in a row, so the search stopped. Try again later.',
         'changed':'External actions were paused or your profile changed, so the search stopped.'}
HELP=('Click Search all sites. Centurion then searches by itself if you saved a Brave key, or asks you to copy each results page. Tick a page only if it is about you (Open page shows it), save them, then click Next steps. '
      '"Nothing found" only means the search showed no page. The site may still list you.')

@reading()
def saved_urls(app,v,profile):
    """Saved page addresses of this profile: {address: is it a confirmed match}."""
    if not (app.core.root/'exposures.vault').is_file():return {}
    ledger=app.core.exposure_ledger(v)
    return {d['url']:d['confidence']=='high_confidence' for d in (ledger.get(r['id']) for r in ledger.list(v)) if d['profile_id']==profile}

SETUP=('Centurion can search every site by itself with a free Brave account. Brave gives $5 of searches a month, about 1,000. Centurion uses 400 at most.\n'
       '1. Open Brave. Create an account and pick the Search plan, prepaid. Set the prepaid amount to $0 and leave auto-reload off. Brave says searches then pause instead of '
       'costing money. It asks for a card and may place a hold of up to $1, which it refunds.\n'
       '2. Create an API key there, paste it here and click Start search.')
BRAVE='https://api-dashboard.search.brave.com/app/plans'

class DueSearch:
    """A supervised public search over eligible due watches, five per session."""
    def __init__(self,core,v,profile):
        from .autopilot import guard
        from .discovery_session import Session
        guard(v,'Discovery')
        self.watch=core.discovery_watch(v)
        self.session=Session(core.root,v,core.registry,profile,confirmed=True)
        self.tasks={}
        for item in self.session.items()[:self.session.limit]:
            i=item['id']
            b=self.session.guard(i,datetime.now(timezone.utc))
            self.tasks[b.id]=(i,b)

    def check(self,brokers):
        from .autopilot import guard
        guard(self.session.vault,'Discovery')
        for b in brokers:
            i,expected=self.tasks[b.id]
            if b!=expected or self.session.guard(i,datetime.now(timezone.utc))!=b:
                raise ValueError('Search changed')

    def record(self,broker_id,outcome):
        i,b=self.tasks[broker_id]
        self.check([b])
        self.watch.record_public(i,self.session.profile_id,self.session.registry,outcome,
                                 expected=self.session.tasks[i][0],confirmed=True)
        del self.tasks[broker_id]

def dialog(app,transport=None,*,due_only=False):
    def show(v):
        from . import search_browser as browser,search_import as files,search_key,search_memory
        from .first_listing import dialog as add_dialog,held_reason,offer_alias,own_profile
        from .planning import PLANNING_ROUTES
        profile=own_profile(app,v,TITLE)
        if profile is None:return
        person=active_self(v,profile);area=places(person)
        forms={b:pid for b,(method,pid) in PLANNING_ROUTES.items() if method=='form' and pid in app.procedure_rows}
        from . import options
        chosen=options.load(v);rows=[r for r in sites(app.core.registry,states={p[-2:] for p in area}) if not options.skips_site(chosen,r[0].domain)];known={b.id:b for b,_ in rows}
        due=None
        if due_only:
            try:due=DueSearch(app.core,v,profile)
            except Exception:return app.show_info(TITLE,'Check the Discovery mode, pause setting and watch dates before searching.')
            known={i:b for i,(_,b) in due.tasks.items() if not options.skips_site(chosen,b.domain)}
            if not known:return app.show_info(TITLE,'No eligible watches are due. Manage watches shows upcoming dates and sites needing review.')
        searchable=set(known);status={i:None for i in known};leads={};ticked=set();agreed_terms=set()
        state={'stop':Event(),'poll':None,'saved':saved_urls(app,v,profile),'steps':None,'listen':None,'number':None,'key':None if due else search_key.load(app.core.root,v)}
        def search_terms():
            try:return files.terms(person)
            except ValueError:return {}
        terms=search_terms()
        d=tk.Toplevel(app.w);d.title(TITLE);d.geometry('1040x680');d.minsize(1000,580);d.transient(app.w)
        frame=ttk.Frame(d,padding=16);frame.pack(fill='both',expand=True)
        # Packed from the bottom first so the buttons stay visible when the display scale leaves less room.
        bar=ttk.Frame(frame);bar.pack(side='bottom',fill='x',pady=(8,0))
        head=ttk.Frame(frame);head.pack(fill='x')
        ttk.Label(head,text='Find sites that may list you',font=('Segoe UI',15,'bold')).pack(side='left')
        more=ttk.Button(head,text='Search by itself');more.pack(side='right',padx=4)
        ttk.Label(frame,text=HELP,wraplength=980).pack(anchor='w',pady=6)
        message=tk.StringVar(d);detail=tk.StringVar(d);key=tk.StringVar(d);agreed=tk.BooleanVar(d);near=tk.BooleanVar(d)
        opener=ttk.Button(head,text='Open results file');opener.pack(side='right',padx=4)
        by_copy=ttk.Button(head,text='Copy pages myself');by_copy.pack(side='right',padx=4)  # shown once Search all sites works by itself
        if due:
            opener.pack_forget();more.pack_forget();by_copy.pack_forget()
        only=tk.BooleanVar(d);newest=ttk.Checkbutton(head,text='Only new',variable=only);newest.pack(side='right',padx=8)
        top=ttk.Frame(frame);top.pack(fill='x',pady=2)
        every=ttk.Button(top,text='Search all sites',style='Primary.TButton');every.pack(side='left',padx=(0,12))
        term=tk.StringVar(d,value=next(iter(terms),''));engine=tk.StringVar(d,value='Google')
        seek=ttk.Button(top,text='Search selected site');whole=ttk.Button(top,text='Search whole web')
        whole.pack(side='right',padx=4);seek.pack(side='right',padx=4)
        ttk.Combobox(top,textvariable=engine,values=tuple(files.ENGINES),state='readonly',width=11).pack(side='right',padx=4)
        terms_box=ttk.Combobox(top,textvariable=term,values=tuple(terms),state='readonly',width=20);terms_box.pack(side='right',fill='x',expand=True,padx=4)
        seek.lift();whole.lift()
        if due:
            seek.pack_forget();whole.pack_forget()
            every.configure(text='Search due sites')
        # Shown only while a grouped search is open. It stays above the browser, which covers the search window itself.
        guide=tk.Toplevel(d);guide.withdraw();guide.title('Centurion search');guide.resizable(False,False);guide.attributes('-topmost',True);guide.corner=True
        step=tk.StringVar(d);note=tk.StringVar(d);panel=ttk.Frame(guide,padding=12);panel.pack(fill='both',expand=True)
        ttk.Label(panel,textvariable=step,font=('Segoe UI',11,'bold'),wraplength=400).pack(anchor='w')
        ttk.Label(panel,textvariable=note,style='Warning.TLabel',wraplength=400).pack(anchor='w',pady=8)
        controls=ttk.Frame(panel);controls.pack(fill='x')
        again=ttk.Button(controls,text='Open it again');again.pack(side='left',padx=(0,8))
        skip=ttk.Button(controls,text='Skip this page');skip.pack(side='left')
        end=ttk.Button(controls,text='End search');end.pack(side='right')
        # Searching by itself needs the owner's own Brave account, so it is hidden until asked for.
        extra=ttk.Frame(frame)
        steps=ttk.Frame(extra)  # shown until a key is saved
        ttk.Label(steps,text=SETUP,wraplength=980,justify='left').pack(anchor='w',pady=(0,4))
        line=ttk.Frame(steps);line.pack(fill='x')
        site=ttk.Button(line,text='Open Brave');site.pack(side='left',padx=(0,12))
        ttk.Label(line,text='Brave Search API key').pack(side='left')
        entry=ttk.Entry(line,textvariable=key,show='*',width=24);entry.pack(side='left',padx=8,fill='x',expand=True)
        start=ttk.Button(line,text='Start search');start.pack(side='left',padx=4)
        consent=ttk.Checkbutton(steps,text='Send my name and each site to Brave, which keeps searches up to 90 days. My prepaid amount is $0 and auto-reload is off.',variable=agreed);consent.pack(anchor='w',pady=2)
        keep=tk.BooleanVar(d,True);remember_key=ttk.Checkbutton(steps,text='Keep my key on this PC, locked with my Centurion passphrase',variable=keep);remember_key.pack(anchor='w',pady=2)
        nearby=ttk.Checkbutton(extra,text='Also send my city and state, which helps if my name is common',variable=near)
        if area:nearby.pack(anchor='w',pady=2)
        running=ttk.Frame(extra);running.pack(fill='x',pady=2)
        halt=ttk.Button(running,text='Stop',state='disabled',command=lambda:(state['stop'].set(),message.set('Stopping after the current site...')));halt.pack(side='left',padx=(0,4))
        drop=ttk.Button(running,text='Forget my key');drop.pack(side='left',padx=4)
        notice=ttk.Label(frame,textvariable=message,style='Warning.TLabel',wraplength=980);notice.pack(anchor='w',pady=4)
        tree=app.tree(frame,[('Mine',80),('Result',170),('Site',190),('Page',330),('Route',90)])
        ttk.Label(bar,textvariable=detail,wraplength=980).pack(anchor='w',pady=(0,6))
        view=ttk.Button(bar,text='Open page',state='disabled');view.pack(side='left',padx=4)
        mark=ttk.Button(bar,text='Tick as mine',state='disabled');mark.pack(side='left',padx=4)
        save=ttk.Button(bar,text='Save ticked',state='disabled');save.pack(side='left',padx=4)
        add=ttk.Button(bar,text='Add a listing');add.pack(side='left',padx=4)
        form=ttk.Button(bar,text='Opt-out form',state='disabled');form.pack(side='left',padx=4)
        ttk.Button(bar,text='Close',command=d.destroy).pack(side='right',padx=4)
        onward=ttk.Button(bar,text='Next steps');onward.pack(side='right',padx=4)
        bar.lift()
        def pending():return [i for i in status if i in searchable and (status[i] is None or status[i]['result']=='unchecked')]
        def is_saved(lead):return lead['save_url'] in state['saved']
        def is_new(lead):return bool(lead.get('new')) and not is_saved(lead)
        def remember(i,row):
            """Mark the pages an earlier search did not show. A failure here never costs the search results."""
            if row['result']=='unchecked':return
            tags={x['save_url'] or x['url']:x for x in row['leads']}
            try:new=search_memory.note(app.core.delivery,v.key,profile,i,tags)
            except Exception:return
            for url,lead in tags.items():lead['new']=url in new
        def is_confirmed(lead):return state['saved'].get(lead['save_url'],False)
        def can_tick(lead):return bool(lead and lead['save_url'] and not is_confirmed(lead) and lead.get('shown',{}).get('legal_name'))
        def render():
            chosen=app.selected(tree);tree.delete(*tree.get_children());leads.clear();lines=[]
            for n,i in enumerate(status):
                row=status[i];route='Yes' if known[i].domain in PLANNING_ROUTES else 'Not yet'
                for k,lead in enumerate(row['leads'] if row else ()):
                    iid=f'{i}/{k}';leads[iid]=lead
                    label=('Already saved' if is_confirmed(lead) else 'Saved, held') if is_saved(lead) else LABELS[lead['result']]
                    if is_new(lead):label='New: '+label
                    elif only.get():continue
                    lines.append((ORDER.index(lead['result'])-(len(ORDER) if is_new(lead) else 0),n,iid,('✓' if lead['url'] in ticked else '',label,known[i].name,lead['title'] or lead['url'],route)))
                if (not row or not row['leads']) and not only.get():
                    result=row['result'] if row else None
                    lines.append((ORDER.index(result) if result else len(ORDER),n,i,('',LABELS.get(result,'Not checked'),known[i].name,'—',route)))
            for _,_,iid,cells in sorted(lines):tree.insert('','end',iid=iid,values=cells)
            if chosen and tree.exists(chosen):tree.selection_set(chosen)
            save.configure(state='normal' if ticked else 'disabled',text=f'Save ticked ({len(ticked)})' if ticked else 'Save ticked')
            select()
        def summary():
            counts={k:sum(bool(s) and s['result']==k for s in status.values()) for k in ORDER}
            new=sum(is_new(x) for s in status.values() if s for x in s['leads'])
            return ', '.join(f'{LABELS[k]}: {counts[k]}' for k in ORDER)+'.'+(f' New since your earlier searches: {new}.' if new else '')
        def select(_event=None):
            lead=leads.get(app.selected(tree))
            view.configure(state='normal' if app.selected(tree) else 'disabled',text='Open page' if lead or not app.selected(tree) else 'Open site')
            mark.configure(state='normal' if can_tick(lead) else 'disabled',text='Untick' if lead and lead['url'] in ticked else 'Tick as mine')
            add.configure(text='Add details' if lead and is_saved(lead) and not is_confirmed(lead) else 'Add a listing')
            chosen=app.selected(tree);form.configure(state='normal' if chosen and known[chosen.split('/')[0]].domain in forms else 'disabled')
            if not lead:return detail.set('')
            text=lead['why']+'. '+lead['url']
            if not lead['save_url']:text+=' This address cannot be saved here. Open the page, then use Custom URL removal on Exposure review.'
            elif not is_saved(lead) and not can_tick(lead):text+=' Open the page, then use Add a listing to enter what it shows.'
            elif not is_confirmed(lead) and (reason:=held_reason(person,lead.get('shown',{}))):
                text+=('\nHeld: ' if is_saved(lead) else '\nSaving holds it for now: ')+reason
                if known[chosen.split('/')[0]].domain in forms:text+=' If the page shows nothing more, Opt-out form takes you to the site’s own form to fill in yourself.'
            detail.set(text)
        def merge(i,row):
            remember(i,row);old=status.get(i)
            if old and old['leads']:
                have={x['save_url'] or x['url'] for x in row['leads']}
                row['leads']+=[x for x in old['leads'] if (x['save_url'] or x['url']) not in have]
                row['leads'].sort(key=lambda x:ORDER.index(x['result']));row['result']=row['leads'][0]['result']
            status[i]=row
        def agree(text,name,where):
            """Ask once per search text and engine. True when the search may open now."""
            if app.core.is_paused():message.set('External actions are paused. Use Resume external actions on Removal plan first.');return False
            if not text:message.set('Your profile has no name that can be searched.');return False
            if (text,name) not in agreed_terms and not messagebox.askyesno(TITLE,where+f' It sends this to {name} and may stay in your browser history:\n\n{text}',parent=d):return False
            agreed_terms.add((text,name));v.require_external_actions()
            if active_self(v,profile)!=person:message.set('Your profile changed. Close this window and open it again.');return False
            return True
        def search_all():
            if state['key']:return begin(state['key'])
            copy_all()
        def copy_all():
            todo=[known[i] for i in pending()]
            if not todo:return message.set('Every site has a result. Tick the pages that are yours, or close and reopen this window to start over.')
            text,name=term.get(),browser.GROUP_ENGINE
            if state['number'] is None:state['number']=browser.clipboard_number()
            if state['number'] is None:return message.set('This works on Windows only. Use a results file or search one site at a time.')
            batches=browser.groups(person,text,todo) if text else []
            if not agree(text,name,f'Search {len(todo)} sites with {len(batches)} or more {name} pages, one after another in your browser? Centurion reads a page only after you copy it, and only while this search is running.'):return
            state['steps']={'batches':batches,'at':0,'term':text,'engine':name,'page':1,'left':len(todo),'skipped':set()}
            for w in (every,by_copy,start,more):w.configure(state='disabled')
            open_step()
            if state['steps'] is not None:guide.deiconify();guide.lift();listen()
        def relabel():
            left=len(pending());every.configure(text=f'Search {left} more sites' if 0<left<len(searchable) else 'Search all sites');return left
        def tell(text):message.set(text);note.set(text)
        def open_step(text='Waiting for you to copy the page.'):
            s=state['steps']
            if s is None:return
            try:
                v.require_external_actions()
                if active_self(v,profile)!=person:raise ValueError('Profile changed')
                if due:due.check(s['batches'][s['at']])
            except Exception:return finish('External actions were paused or your profile changed, so the search stopped.')
            state['number']=browser.clipboard_number();s['query']=browser.query(person,s['term'],s['batches'][s['at']])
            step.set(f"Page {s['page']}, {len(pending())} sites left: click an empty part of the results page, not the search box. Press Ctrl+A, then Ctrl+C. The next page opens by itself.")
            tell(text)
            import webbrowser
            webbrowser.open(browser.link(s['query'],s['engine']))
        def advance(text='Skipped. Waiting for you to copy this page.'):
            s=state['steps'];s['at']+=1;s['page']+=1
            if s['at']<len(s['batches']):return open_step(text)
            # Sites a full results page left out are asked for again, as long as each round settles some.
            left=len(pending());todo=[known[i] for i in pending() if i not in s['skipped']]
            if todo and left<s['left']:
                s.update(batches=browser.groups(person,s['term'],todo),at=0,left=left);return open_step(text)
            finish('Search finished.')
        def skip_step():
            s=state['steps'];s['skipped'].update(b.id for b in s['batches'][s['at']]);advance()
        def finish(text):
            state['steps']=None;guide.withdraw()
            for w in (every,by_copy,start,more):w.configure(state='normal')
            if state['listen'] is not None:d.after_cancel(state['listen']);state['listen']=None
            left=relabel()
            message.set(text+' '+summary()+(f' {left} sites still have no answer. Search them again, or select one and click Open site to look by hand.' if left else '')+' Tick the pages that are yours.')
            # The browser covers this window, so bring it forward whatever ended the search.
            d.attributes('-topmost',True);d.lift();d.attributes('-topmost',False);d.focus_force()
        def listen():
            state['listen']=None
            if state['steps'] is None:return
            if app.core.is_paused():return finish('External actions were paused, so the search stopped.')
            number=browser.clipboard_number()
            if number!=state['number']:
                try:raw=browser.clipboard_html()
                except OSError:tell('Another program is using the clipboard. Trying again...')
                else:
                    state['number']=number
                    # One page that cannot be read must not end the listening without a word.
                    try:take(raw)
                    except Exception as error:tell(f'Centurion could not use that page ({type(error).__name__}). Copy it again, or click Skip this page.')
            if state['steps'] is not None:state['listen']=d.after(400,listen)
        def take(raw):
            s=state['steps']
            if raw is None:return tell('Only plain text was copied, usually from the search box. Click an empty part of the results page, then press Ctrl+A and Ctrl+C.')
            found=browser.page(raw,s['query'],s['batches'][s['at']])
            if found is None or found['engine']!=s['engine'] or not browser.same(found['query'],s['query']):
                return tell('That copy is not the search page Centurion opened, so it was not used. Click Open it again, then copy that page.')
            if due:
                try:due.check(s['batches'][s['at']])
                except Exception:return finish('Watch or permissions changed. Reopen due sites.')
            rows=browser.collect(person,s['batches'][s['at']],found)
            if browser.elsewhere(s['batches'][s['at']],found):return finish(f"{s['engine']} ignored the list of sites and showed other pages, so nothing on that page was used.")
            if not rows and not found['items']:return tell('The copy worked, but it has no results Centurion can read. If the page asks you to prove you are human, do that and copy it again. If it shows no results, click Skip this page.')
            from .autopilot import rank_import
            for i,row in rows.items():
                rank_import(person,i,row)
                merge(i,row)
            if due and rows:
                outcomes={i:'potential_match' if r['leads'] else 'no_results' for i,r in rows.items()}
                report='\n'.join(known[i].domain+' — '+('possible page' if x=='potential_match' else 'no indexed results') for i,x in outcomes.items())
                if messagebox.askyesno(TITLE,'Save these watch results and schedule the next review? This does not confirm a match or removal.\n\n'+report,parent=guide):
                    try:
                        for i,outcome in outcomes.items():due.record(i,outcome)
                    except Exception:
                        render()
                        return finish('A watch changed. Reopen due sites to resume.')
            render();advance('Got it. That page was read. Waiting for you to copy this one.')
        def open_file():
            from tkinter import filedialog
            path=filedialog.askopenfilename(parent=d,title='Open results file',filetypes=[('Results files','*.json *.csv *.txt')])
            if not path:return
            try:result=files.load(path,app.core.registry.list())
            except Exception:return message.set('That file could not be read. Use a results file ending in .json, .csv or .txt.')
            from .autopilot import rank_import
            for i,row in result['sites'].items():
                known.setdefault(i,result['brokers'][i])
                rank_import(person,i,row)
                merge(i,row)
            render()
            message.set(f"Opened results for {len(result['sites'])} sites. "+summary()+(f" {result['skipped']} rows were skipped because the site or address is not usable." if result['skipped'] else '')
                        +' The file holds personal details, so delete it when you are done.')
        def search_link(site):
            chosen=app.selected(tree);broker=known[chosen.split('/')[0]] if site and chosen else None
            if site and not broker and not app.core.is_paused():return message.set('Select a site in the list first.')
            if not agree(term.get(),engine.get(),f'Open a {engine.get()} search in your browser?'):return
            import webbrowser
            webbrowser.open(files.link(person,term.get(),engine.get(),broker.domain if broker else None))
        def key_state():
            """Show the setup steps, or only the controls once a key is saved."""
            saved=bool(state['key']);more.configure(text='Brave key' if saved else 'Search by itself')
            show_in_row(by_copy,saved);show_in_row(drop,saved)
            if saved:steps.pack_forget()
            else:steps.pack(fill='x',before=nearby if area else running)
        def open_brave():
            if app.core.is_paused():return message.set('External actions are paused. Use Resume external actions on Removal plan first.')
            import webbrowser
            webbrowser.open(BRAVE)
        def forget_key():
            if not messagebox.askyesno(TITLE,'Remove the saved Brave key from this PC? The key keeps working until you delete it on the Brave website.',parent=d):return
            search_key.forget(app.core.root);state['key']=None;key_state();message.set('The key was removed. Search all sites asks you to copy pages again.')
        def busy(on):
            halt.configure(state='normal' if on else 'disabled')
            for w in (start,every,by_copy,drop,entry,consent,remember_key,nearby,opener,add,more):w.configure(state='disabled' if on else 'normal')
        def begin(saved=None):
            secret=saved or key.get().strip()
            if app.core.is_paused():return message.set('External actions are paused. Use Resume external actions on Removal plan first.')
            if not search_key.valid(secret):return message.set('Paste the whole Brave Search API key, or use Search all sites and copy the pages.')
            if not saved and not agreed.get():return message.set('Tick the first box to agree to what is sent.')
            todo=pending()
            if not todo:return message.set('Every site has a result. Close and reopen this window to start over.')
            try:left=SearchBudget(app.core.root).remaining()
            except Exception:left=0
            if left<1:return message.set(ENDINGS['limit'])
            if saved and not messagebox.askyesno(TITLE,f'Search {len(todo)} sites by itself? This takes about {max(1,round(len(todo)*RUN_GAP/50))} minutes{', or up to twice that, because a site without an answer is asked again without your middle name' if search_api.short_name(person) else ''}.\n\nCenturion sends your legal name'+
                    (' with your city and state' if near.get() and area else '')+f' and each site’s address to Brave, one{' or two searches' if search_api.short_name(person) else ' search'} per site. {left} of {MAX_MONTHLY} searches are left this month.\n\n'
                    'This uses your free Brave credit. Go on only if your prepaid amount there is still $0 and auto-reload is off.',parent=d):return
            if not extra.winfo_manager():paid()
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
                    if not saved and keep.get() and event['result']!='unchecked' and not state['key']:
                        # Kept only once Brave has accepted it.
                        try:search_key.save(app.core.root,v,secret,confirmed=True);state['key']=secret
                        except Exception:keep.set(False)
                    remember(event['broker_id'],event);status[event['broker_id']]=event;done[0]+=1;changed=True
                if changed:render()
                if ended:
                    busy(False);relabel()
                    if state['key']:key.set('');key_state()
                    return message.set(ENDINGS[ended]+' '+summary()+(' Your key is saved, so Search all sites now works by itself.' if state['key'] and not saved else ''))
                if changed:message.set(f'Checked {done[0]} of {total} sites. '+summary())
                state['poll']=d.after(150,poll)
            busy(True);message.set(f'Checking {total} sites, about two to three seconds each...')
            Thread(target=work,daemon=True).start();poll()
        def paid():
            if extra.winfo_manager():return extra.pack_forget()
            extra.pack(fill='x',before=notice,pady=4);extra.lift(top)
            if not state['key']:entry.focus_set()
            try:left=SearchBudget(app.core.root).remaining()
            except Exception:left=0
            message.set(f'{left} of {MAX_MONTHLY} searches left this month.')
        def open_page():
            chosen=app.selected(tree);lead=leads.get(chosen)
            if not chosen:return
            url=lead['url'] if lead else 'https://'+known[chosen].domain+'/'
            if app.core.is_paused():return message.set('External actions are paused. Use Resume external actions on Removal plan first.')
            if messagebox.askyesno(TITLE,('Open this page' if lead else 'Open this site')+' in your normal browser? The site may record your visit.\n\n'+url,parent=d):
                import webbrowser
                webbrowser.open(url)
        def toggle(_event=None):
            lead=leads.get(app.selected(tree))
            if can_tick(lead):ticked.symmetric_difference_update({lead['url']});render()
        def reload_person():
            nonlocal person,terms
            person=active_self(v,profile);terms=search_terms();terms_box.configure(values=tuple(terms))
        def save_ticked():
            chosen=[(iid.split('/')[0],lead) for iid,lead in leads.items() if lead['url'] in ticked and can_tick(lead)]
            if not chosen or not messagebox.askyesno(TITLE,f'Save {len(chosen)} page(s)?\n\nConfirm that you looked at each one and it is about you. Nothing is sent to any site.',parent=d):return
            for name in dict.fromkeys(lead['shown']['legal_name'] for _,lead in chosen):
                try:offer_alias(v,profile,name,d)
                except Exception:pass
            reload_person();confirmed=held=failed=0
            for i,lead in chosen:
                try:
                    saved=app.core.add_listing(v,profile,i,lead['save_url'],lead['shown'],confirmed=True)
                    if app.core.exposure_ledger(v).get(saved)['confidence']=='high_confidence':confirmed+=1
                    else:held+=1
                    ticked.discard(lead['url'])
                except Exception:failed+=1
            state['saved']=saved_urls(app,v,profile);render();app.render_exposures(v);app.render_plan(v)
            text=f'Confirmed matches: {confirmed}. Held until more details match: {held}.'
            if failed:text+=f' Not saved: {failed}, because the name on the page does not match your profile or an alias.'
            message.set(text+(' Select a held page to see what it needs.' if held else '')+(' Click Next steps to ask these sites to remove you.' if confirmed or held else ''))
        def add_page():
            lead=leads.get(app.selected(tree))
            child=add_dialog(app,lead['save_url'] if lead and lead['save_url'] and not is_confirmed(lead) else '',v,profile,
                             lead.get('shown') if lead and not is_confirmed(lead) else None)
            def back(event):
                if event.widget is not child or not d.winfo_exists():return
                reload_person();state['saved']=saved_urls(app,v,profile)
                ticked.difference_update({x['url'] for x in leads.values() if is_confirmed(x)});render();d.grab_set()
            child.bind('<Destroy>',back,add='+')
        def open_form():
            chosen=app.selected(tree);pid=forms.get(known[chosen.split('/')[0]].domain) if chosen else None
            if not pid:return
            if state['poll'] is not None:return message.set('Stop the search first.')
            if ticked and not messagebox.askyesno(TITLE,'Leave this window without saving the ticked pages?',parent=d):return
            d.destroy();app.navigate('requests');app.show_all_requests();app.rt.selection_set(pid);app.rt.see(pid);app.rt.focus(pid)
        def go_on():
            if state['poll'] is not None:return message.set('Stop the search first.')
            if ticked and not messagebox.askyesno(TITLE,'Leave this window without saving the ticked pages?',parent=d):return
            from .search_flow import dialog as next_steps
            d.destroy();next_steps(app,v,profile)
        def closed(event):
            if event.widget is not d:return
            state['steps']=None
            if due:due.session.close()
            if state['listen'] is not None:d.after_cancel(state['listen'])
            state['stop'].set()
            if state['poll'] is not None:d.after_cancel(state['poll'])
        newest.configure(command=render);every.configure(command=search_all);by_copy.configure(command=copy_all);drop.configure(command=forget_key);site.configure(command=open_brave);skip.configure(command=skip_step);again.configure(command=lambda:open_step());onward.configure(command=go_on)
        end.configure(command=lambda:finish('Search ended.'));guide.protocol('WM_DELETE_WINDOW',end.invoke)
        opener.configure(command=open_file);seek.configure(command=lambda:search_link(True));whole.configure(command=lambda:search_link(False))
        start.configure(command=lambda:begin());more.configure(command=paid);view.configure(command=open_page);mark.configure(command=toggle)
        save.configure(command=save_ticked);form.configure(command=open_form);add.configure(command=add_page)
        tree.bind('<<TreeviewSelect>>',select);tree.bind('<space>',toggle)
        d.bind('<Destroy>',closed,add='+');d.bind('<Escape>',lambda _:d.destroy())
        key_state();render();message.set(f'{len(known)} due sites. Copy each results page and confirm outcomes. Skipped sites stay due.' if due else f'{len(rows)} sites publish pages about people. None are checked yet.')
        d.grab_set();every.focus_set()
    app.with_vault(show)
