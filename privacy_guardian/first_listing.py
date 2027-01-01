"""One-window path for saving a listing, and plain next steps for empty screens.

Local only: nothing here searches, opens a site, sends a request or lifts a pause.
Observed details are matched in memory; the exposure ledger stores no raw details.
"""
import tkinter as tk
from tkinter import messagebox,ttk
from urllib.parse import urlsplit
from .exposure import listing_url,LISTING_QUERY
from .local_storage import connect_local

FIELDS=(('legal_name','Name shown'),('emails','Email shown'),('phones','Phone shown'),
        ('addresses','Address shown'),('birth_date','Birth date shown'))
MATCH_RULE=('A confirmed match needs the name plus two other details that match your profile, '
            'and at least one of them must be an email or phone number.')
HELD={'identity_or_listing_review':'need more matching details. Add the listing again with everything it shows',
      'research_procedure':'have no reviewed removal route yet',
      'revalidate_procedure':'use a removal route that is due for a fresh review',
      'review_existing_email':'already have an email request. See Email requests',
      'review_existing_manual_tracker':'already have a form request. See Removal tracker',
      'reconcile_listing_requests':'have an earlier request to check first',
      'scheduled_listing_recheck':'were last seen as gone',
      'authorization_review':'belong to a profile that is no longer active',
      'external_actions_paused':'wait until external actions are resumed'}

def held_reason(profile,shown):
    """Say what keeps a page with these details from being a confirmed match, or '' when nothing does. Explains discovery.match."""
    from .discovery import normalized_set
    labels={'emails':'email','phones':'phone','addresses':'address','birth_date':'birth date'}
    mine={k:normalized_set(profile['attributes'],k) for k in labels};page={k:normalized_set(shown,k) for k in labels}
    differ=[labels[k] for k in labels if mine[k] and page[k]-mine[k]]
    if differ:return 'The '+' and '.join(differ)+' shown differs from your profile. If it is yours, add it to your profile. If not, this may be someone else.'
    same={k for k in labels if mine[k]&page[k]}
    contact=bool(same&{'emails','phones'})
    if contact and len(same)>1:return ''
    need='one more matching detail' if contact else 'a matching phone or email' if same else 'a matching phone or email and one more matching detail'
    absent=[labels[k] for k in labels if page[k] and not mine[k]]
    return 'It still needs '+need+'.'+(' Your profile has no '+' or '.join(absent)+' to compare with the page.' if absent else '')

def new_alias(profile,name):
    """A name shown on a page that could be another form of the owner's own name, or None. Unrelated names are never offered."""
    from .discovery import normalize,normalized_set,values
    from .name_variants import clean,suggestions
    attrs=profile['attributes'];known=normalized_set(attrs,'legal_name')|normalized_set(attrs,'aliases')
    try:name=clean(name)
    except ValueError:return None
    words=lambda x:{w.strip(".,'-’") for w in x.split() if len(w.strip(".,'-’"))>1}
    if normalize(name) in known or not words(normalize(name))&set().union(*map(words,known)):return None
    aliases=list(values(attrs,'aliases'))+[name]
    try:suggestions({**profile,'attributes':{**attrs,'aliases':aliases}})
    except ValueError:return None
    return name if len(aliases)<=7 else None

def offer_alias(v,profile_id,name,parent):
    """Ask whether an unmatched name is the owner's, and save it as a search alias only on a yes. A name alone confirms nothing."""
    from .discovery import values
    profile=v.get(profile_id);name=new_alias(profile,name)
    if not name or not messagebox.askyesno('Name not in your profile','The page shows this name:\n\n'+name+'\n\nDo you use this name? Yes adds it to your profile as a search alias, '
        'so pages with it can be saved and searched for. Other details must still match before a request is prepared.',parent=parent):return False
    v.set_aliases(profile_id,list(values(profile['attributes'],'aliases'))+[name],confirmed=True)
    return True

def count(root):
    """Saved listings, or None if that cannot be read. Opens no encrypted content."""
    path=root/'exposures.vault'
    if not path.exists():return 0
    try:
        db=connect_local(path,readonly=True)
        try:return db.execute('SELECT COUNT(*) FROM exposures').fetchone()[0]
        finally:db.close()
    except Exception:return None

def next_step(status,held=()):
    """Return (sentence, button label, action) for a review queue status."""
    if status=='external_actions_paused':
        return ('External actions are paused, so nothing is prepared. When you are ready, use Resume external actions on Removal plan.','Go to Removal plan','planning')
    if status=='inspection_recovery':
        return ('A recovery review must be finished before anything is prepared.','Go to Maintenance','maintenance')
    if status=='nothing_planned':
        return ('No listings are saved yet. Add a page you found about yourself and it will appear here.','Add a listing','listing')
    if status=='nothing_ready':
        totals={}
        for row in held:totals[row['reason']]=totals.get(row['reason'],0)+1
        parts=[str(n)+' '+HELD.get(reason,reason.replace('_',' ')) for reason,n in sorted(totals.items())]
        return ('Nothing is ready. Saved listings: '+'; '.join(parts)+'.','Go to Removal plan','planning')
    return ('','','')

def find_broker(brokers,url):
    """The directory entry for a listing address, chosen by host. No network."""
    try:host=(urlsplit(url).hostname or '').casefold()
    except ValueError:return None
    found=[b for b in brokers if host and (host==b.domain or host.endswith('.'+b.domain))]
    return min(found,key=lambda b:(-len(b.domain),b.category!='people_search',b.id)) if found else None

def problem(url,broker):
    """Explain in plain words why an address cannot be saved, or return None."""
    try:p=urlsplit(url)
    except ValueError:return 'That is not a complete web address.'
    if p.scheme!='https' or not p.hostname:return 'Paste the full address, starting with https://'
    if broker is None:return 'That site is not in the Broker directory. Check the address, or use Custom URL removal on Exposure review.'
    reviewed=LISTING_QUERY.get(broker.domain,(None,None))
    if p.path==reviewed[0] and not p.fragment:
        try:listing_url(url,broker)
        except ValueError:return 'Copy the full address of your listing again. It must include '+reviewed[1]+'= and its code.'
        return None
    if p.query or p.fragment:return 'Use the address of your own listing page, without anything from a ? or # onwards. If the page only opens with that part, it cannot be saved here.'
    if p.path in ('','/'):return 'Use the address of your own listing, not the site’s home page.'
    try:listing_url(url,broker)
    except ValueError:return 'That address cannot be used. Copy it again from your browser.'
    return None

def own_profile(app,v,title):
    """The selected or only active self profile, or None after explaining what to do."""
    profiles=sorted(v.active_self_ids())
    chosen=app.selected(app.pt)
    profile=chosen if chosen in profiles else profiles[0] if len(profiles)==1 and not chosen else None
    if profile is None:
        app.navigate('profiles')
        if app.overview.hidden:app.overview.toggle_details()  # The profile table is where the choice is made.
        app.show_info(title,'Add your own profile on Home / Identity vault first, then come back to '+title+'.' if not profiles
              else 'Choose your own profile on Home / Identity vault first (Show names shows the names), then come back to '+title+'.')
    return profile

def originals(core,v,profile,method,procedure):
    from .planning import PLANNING_ROUTES
    from .exposure import active_self
    active_self(v,profile)
    domains={domain for domain,route in PLANNING_ROUTES.items() if route==(method,procedure)}
    brokers={b.id:b for b in core.registry.list() if b.domain in domains}
    pages=[]
    if brokers and (core.root/'exposures.vault').exists():
        pages=[r for r in core.exposure_ledger(v).list(v,profile_id=profile) if r['broker_id'] in brokers]
    return brokers,pages

def before_request(app,v,profile,method,procedure,parent):
    """Offer a local baseline before disclosing anything. Never approve a request here."""
    brokers,pages=originals(app.core,v,profile,method,procedure)
    if not brokers or any(r['confidence']=='high_confidence' for r in pages):return True
    sites=', '.join(sorted({b.domain for b in brokers.values()}))
    prompt=('Saved page still needs matching details. ' if pages else 'No original page saved. ')
    choice=messagebox.askyesnocancel('Save a page before requesting removal?',
        sites+'\n\n'+prompt+'If you have a public listing, save it now so Centurion can check it later. '
        'Some companies have only private records.\n\nYes — add the page now\nNo — continue without a confirmed page\nCancel — return without proceeding',parent=parent)
    if choice is not True:return choice is False
    child=dialog(app,vault=v,profile=profile,allowed=brokers)
    if child is None:return False
    parent.wait_window(child)
    if parent!=app.w and parent.winfo_exists():parent.grab_set()
    _,pages=originals(app.core,v,profile,method,procedure)
    return any(r['confidence']=='high_confidence' for r in pages)

def dialog(app,url='',vault=None,profile=None,shown=None,*,allowed=None,parent=None):
    """Add one listing. Asks for the vault once and picks the broker from the address.

    Search for me passes its address, open vault, profile and any details already known, and gets the window back. The owner still attests.
    """
    def show(v,profile=profile):
        profile=profile or own_profile(app,v,'Add a listing')
        if profile is None:return
        brokers=app.core.registry.list()
        owner=parent or app.w
        d=tk.Toplevel(owner);d.title('Add a listing — local only');d.geometry('760x540');d.transient(owner)
        frame=ttk.Frame(d,padding=16);frame.pack(fill='both',expand=True);frame.columnconfigure(1,weight=1)
        ttk.Label(frame,text='Add a page that shows your information',font=('Segoe UI',15,'bold')).grid(row=0,column=0,columnspan=2,sticky='w')
        ttk.Label(frame,text='Copy the address from your browser, then enter only what that page shows about you. Leave the rest blank and separate several with ;. '
                  'Nothing is sent, and the details are used only for matching. '+MATCH_RULE,wraplength=710).grid(row=1,column=0,columnspan=2,sticky='w',pady=8)
        values={k:tk.StringVar(d) for k in ('url',)+tuple(k for k,_ in FIELDS)};entries=[]
        site=tk.StringVar(d);message=tk.StringVar(d);reveal=tk.BooleanVar(d);attested=tk.BooleanVar(d)
        for row,(key,label) in enumerate((('url','Listing address'),)+FIELDS,2):
            ttk.Label(frame,text=label).grid(row=row+(row>2),column=0,sticky='w',padx=(0,12),pady=4)
            entry=ttk.Entry(frame,textvariable=values[key],show='*');entry.grid(row=row+(row>2),column=1,sticky='ew',pady=4);entries.append(entry)
        ttk.Label(frame,textvariable=site).grid(row=3,column=1,sticky='w')
        def update_site(*_):
            url=values['url'].get().strip();broker=find_broker(brokers,url) if url else None
            site.set('Site: '+broker.name if broker else 'Site not recognized yet' if url else 'The site is recognized from the address')
        for k,x in (shown or {}).items():
            if k in values:values[k].set(x if isinstance(x,str) else '; '.join(x))
        values['url'].set(url);values['url'].trace_add('write',update_site);update_site()
        ttk.Checkbutton(frame,text='Show what I type',variable=reveal,command=lambda:[e.configure(show='' if reveal.get() else '*') for e in entries]).grid(row=9,column=1,sticky='w',pady=4)
        ttk.Checkbutton(frame,text='I looked at this page and it is about me',variable=attested).grid(row=10,column=1,sticky='w',pady=4)
        ttk.Label(frame,textvariable=message,style='Warning.TLabel',wraplength=710).grid(row=11,column=0,columnspan=2,sticky='w',pady=6)
        def save():
            url=values['url'].get().strip();broker=find_broker(brokers,url)
            attrs={k:values[k].get().strip() for k,_ in FIELDS if values[k].get().strip()}
            for k in ('emails','phones','addresses'):
                if k in attrs:attrs[k]=[x.strip() for x in attrs[k].split(';') if x.strip()]
            issue=problem(url,broker)
            if not issue and allowed is not None and broker.id not in allowed:
                issue='Use a listing from '+', '.join(sorted({b.domain for b in allowed.values()}))
            if not issue and 'legal_name' not in attrs:issue='Enter the name as the page shows it.'
            if not issue and not attested.get():issue='Confirm that you looked at the page and it is about you.'
            if issue:return message.set(issue)
            try:
                offer_alias(v,profile,attrs['legal_name'],d)
                saved=app.core.add_listing(v,profile,broker.id,url,attrs,confirmed=True)
                confidence=app.core.exposure_ledger(v).get(saved)['confidence']
                reason=held_reason(v.get(profile),attrs)
            except Exception:
                return message.set('Not saved. Check that the name matches your profile or one of its aliases, then try again.')
            for value in values.values():value.set('')
            d.destroy();app.render_exposures(v);app.render_plan(v);app.navigate('planning')
            if app.plan_tree.exists(saved):app.plan_tree.selection_set(saved);app.plan_tree.see(saved)
            if confidence=='high_confidence':text='Saved as a confirmed match. The What to do next column shows what comes next. Nothing has been sent.'
            else:text='Saved, but not yet a confirmed match, so no request is prepared. '+reason+' To update it, add the same address again.'
            app.show_info('Add a listing',text+' For proof later, take a before picture now: Jump to (Ctrl+K), Before and after screenshots.')
        bar=ttk.Frame(frame);bar.grid(row=12,column=0,columnspan=2,sticky='e',pady=8)
        ttk.Button(bar,text='Save listing',command=save,style='Primary.TButton').pack(side='left',padx=4)
        ttk.Button(bar,text='Cancel',command=d.destroy).pack(side='left',padx=4)
        d.bind('<Escape>',lambda _:d.destroy());d.grab_set();entries[1 if url else 0].focus_set()
        return d
    return show(vault) if vault is not None else app.with_vault(show)
