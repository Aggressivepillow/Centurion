"""Do these yourself, one site after another: open the form, copy what it asks for, record the result.

Centurion never submits a form here. For forms whose boxes were checked, form_fill can enter the details shown after the
owner approves them; the owner checks the page and sends it. A detail is shown only when the form is known to require it, or when the
owner looked at the form and picked it. Copied details stay out of Windows clipboard history and are cleared afterwards.
"""
import sys
import time
import tkinter as tk
from tkinter import messagebox,ttk
from .address_variants import SUFFIXES,parse
from .desktop_layout import Choice
from .desktop_theme import show_in_row
from .discovery import values
from .exposure import active_self
from .expanded_routes import PRIVACY_REQUEST_SITES
from .form_worksheet import FIELDS
from .operations import PROCEDURES as FORMS

TITLE='Do these one by one'
BATCH=10  # forms filled in one after another before asking again
LABELS={'name':'Name','email':'Email address','page':'Address of your page there','street':'Street address','city':'City','state':'State','zip':'ZIP code','phone':'Phone number'}
ENTRY={'first':'First name','last':'Last name','name':'Full name',**{c:l for c,l in LABELS.items() if c not in ('name','page')}}  # names used by form_fill
PLACE=('street','city','state','zip')
_FULL='name email street city state zip'
# Boxes each form marks as required, from the public pages read December 21 and 22, 2026 (docs/next-steps.md). Optional boxes,
# birth dates, Social Security numbers and ID documents are left out on purpose.
ASKS={k:tuple(v.split()) for k,v in {
    'absolutepeoplesearch-optout':'name phone email street city state','agedsolarleads-assisted':_FULL+' phone','arounddeal-assisted':'name email page',
    'bookyourdata-optout':'email','contactout-removal':'email','coresignal-privacy':'name email','data-axle-privacy':_FULL+' phone','datonics-privacy':'email state',
    'fastbackgroundcheck-optout':'name email','findem-privacy':'name email','gladiknow-optout':'name city state','hunter-claim':'email','l2data-optout':'name street city state zip',
    'leadpost-privacy':_FULL,'locatefamily-removal':'email page','movingleads-optout':'name street city state zip','mylife-deletion':'name city state zip',
    'onpointdatastrategy-assisted':_FULL,'peoplewin-optout':'page email','phonevalidator-assisted':'email phone','publicdatacheck-assisted':'name city state zip email',
    'publicinfoservices-deletion':'name city state zip email','quickpublicrecords-assisted':'name city state zip email','rocketreach-removal':'email','signalhire-assisted':'email page',
    'simiocloud-optout':_FULL,'socialcatfish-optout':'name email page','statsocial-optout':'email state','swordfish-removal':'name email','syncme-remove-info':'name email phone',
    'truecaller-unlisting':'phone','ufind-removal':'page','uplead-deletion':'name email','whitepages-suppression':'page','wiza-directory':'name email page',
    'usrecords-request':_FULL,'uswarrants-request':_FULL,
    'bigdbm-assisted':_FULL+' phone','deepsync-optout':_FULL}.items()}  # the last two mark no box; these are what each asks for to find a person
ASKS|={p:tuple(_FULL.split()) for p in FORMS if p.endswith('arrests-request')}
ASKS|={p+'-optout':('name','street','city','state','phone') for p in ('courtrec','publicrecordsinfo','publicrecordsus','propertyrec','propertyrecord','propertyrecs')}
# Registry companies (docs/registry-companies.md), read December 22 and 23, 2026. Three are not listed here: two show their boxes one page
# at a time and Retention.com does not mark which it requires.
ASKS|={d.split('.')[0]+'-privacy':('name','city','state','zip','email') for d in PRIVACY_REQUEST_SITES}  # "Remove My Information"
ASKS|={k:tuple(v.split()) for k,v in {
    'searchpublicrecords-privacy':'name city state zip email','kidslivesafe-privacy':'name city state zip email','enformion-privacy':'name email',
    'dealmachine-removal':'name email','tracerfy-privacy':'name street city state','focus-usa-optout':_FULL,'agrmarketing-optout':_FULL+' phone',
    'speedeon-optout':_FULL,'audienceacuity-optout':_FULL,'idm-optout':_FULL,'dataline-optout':_FULL,'achcoop-optout':'name street city state zip',
    'milestonemarketing-optout':'name street city state zip','postie-optout':'name street city state zip','alliant-optout':'name email',
    'rrd-optout':'name street city','faraday-optout':'name email','5x5data-optout':'name email','trueblueanalytics-optout':'name email state',
    'usdatacorporation-optout':'email','realintent-optout':'email','fourleaf-privacy':'email','haines-optout':'email',
    'realeflow-removal':'name street city state zip phone','tunnl-removal':'name street city state zip','deeproot-removal':'name street city state zip',
    'i360-optout':'name email state','targetsmart-optout':_FULL,'statara-deletion':_FULL+' phone','giantpartners-optout':_FULL,'claritas-optout':_FULL+' phone',
    'merkle-optout':_FULL,'resonate-optout':'name email state','webbula-optout':_FULL,'wealthfeed-optout':_FULL,'m1data-optout':'name','xcelerated-optout':_FULL+' phone',
    'telephonelists-optout':_FULL+' phone','decisionlinks-optout':'name street city state zip','datapartners-deletion':'name email state',
    'idatabasesolutions-optout':_FULL,'nfocus-optout':_FULL,'everleads-removal':'name',
    'thatsthem-optout':_FULL+' phone','spokeo-optout':'page email','freepeopledirectory-optout':'page','coloradoresidentdirectory-optout':'page',
    'callersmart-optout':'email phone','rooftopdigital-optout':'name email state','healthwisedata-optout':'name email',
    'homeownersmarketingservices-removal':_FULL,'4legalleads-removal':'name phone email','heartbeat-optout':'name email',
    'radaris-removal':'page email','unpan-optout':'page email','thisnation-removal':'page email',
    'aeroleads-removal':'page name email','relpro-optout':'name email','datafy-optout':'name email state'}.items()}
# These ask for an email address first and send a link to the real form, whose boxes were not seen.
FIRST=('usapeoplesearch-optout','searchpeoplefree-optout','peoplesearchnow-optout','advancedbackgroundchecks-optout','fastpeoplesearch-optout','usphonebook-optout',
       'spydialer-optout','checkpeople-suppression','information-assisted','unmask-optout')
# Reported by independent guides only (research_handoff.LEADS).
REPORTED={'spokeo.com':('page','email'),'nuwber.com':('page','email'),**dict.fromkeys(('clustal.org','nictusa.com','menstoppingviolence.org'),('page','email'))}
SUFFIX_NAMES={'jr','sr','ii','iii','iv','v'}
KNOWN='The form requires these. Leave optional boxes empty.'
STEP='The first step asks for this. The site then emails you a link to the real form.'
GUIDES='Other guides say the form asks for these. Check before pasting.'
UNKNOWN='Centurion does not know what this form requires. Look at it first, then pick only what it needs.'
MAILBOX='Pick a detail only if they need it.'

def form_id(key,row):
    """The reviewed form behind a row, or None."""
    from .planning import PLANNING_ROUTES
    kind,pid=PLANNING_ROUTES.get(row.get('domain'),(None,None))
    return key if row['kind']=='form' else pid if kind=='form' else None

def asks(key,row):
    """What to offer for one row: (details, sentence about them). Nothing is guessed for a form nobody has read."""
    pid=form_id(key,row)
    page=('page',) if row.get('pages') else ()
    if row['kind']=='reply' and not row.get('form') or row.get('to'):return page,MAILBOX
    if pid in FIRST:return ('email',),STEP
    known=ASKS.get(pid)
    if known:return known,KNOWN
    if pid in FIELDS:return tuple('name' if f=='legal_name' else f for f in FIELDS[pid]),'The form asks for this. If it requires more, pick only that.'
    if row.get('domain') in REPORTED:return REPORTED[row['domain']],GUIDES
    return page,UNKNOWN

def details(profile,row,wanted,place=0):
    """[(label, choices)] for the wanted details only. No choices means the profile does not hold it."""
    a=profile['attributes'];result=[];homes=values(a,'addresses');home=homes[place] if place<len(homes) else None;parsed=parse(home) if home else None
    for code in wanted:
        if code=='name':
            names=[*values(a,'legal_name'),*values(a,'aliases')];words=names[0].split() if names else []
            if len(words)>2 and words[-1].strip('.').casefold() in SUFFIX_NAMES:words=words[:-1]
            if len(words)>1:result+=[('First name',[words[0]]),('Last name',[words[-1].strip(',')])]
            result.append(('Full name',names))
        elif code in PLACE:
            if parsed:
                street,suffix,kind,unit,city,state,z,_=parsed
                line=street+' '+SUFFIXES[suffix]+(f", {'Ste' if kind=='suite' else 'Unit'} {unit}" if unit else '')
                found=[{'street':line,'city':city,'state':state,'zip':z}[code]]
            else:found=[home] if home and code=='street' else []
            result.append((LABELS[code],found))
        else:result.append((LABELS[code],list(row.get('pages',())) if code=='page' else values(a,{'email':'emails','phone':'phones'}[code])))
    return result

def entries(person,row,pid,place=0):
    """{form_fill detail: text} for a checked form from the profile, or {} when something it needs is missing."""
    from .form_fill import READY,wanted
    codes=READY.get(pid)
    if not codes:return {}
    need=set().union(*wanted(codes));shown=dict(details(person,row,codes,place));found={c:shown[l][0] for c,l in ENTRY.items() if c in need and shown.get(l)}
    return found if all(c in found for c in codes) else {}

def _windows():
    import ctypes
    from ctypes import wintypes as w
    user=ctypes.WinDLL('user32');kernel=ctypes.WinDLL('kernel32')
    user.OpenClipboard.argtypes=[w.HWND];user.SetClipboardData.argtypes=[w.UINT,w.HANDLE];user.SetClipboardData.restype=w.HANDLE
    user.RegisterClipboardFormatW.argtypes=[w.LPCWSTR];user.RegisterClipboardFormatW.restype=w.UINT
    kernel.GlobalAlloc.argtypes=[w.UINT,ctypes.c_size_t];kernel.GlobalAlloc.restype=w.HGLOBAL
    kernel.GlobalLock.argtypes=[w.HGLOBAL];kernel.GlobalLock.restype=ctypes.c_void_p
    kernel.GlobalUnlock.argtypes=[w.HGLOBAL];kernel.GlobalFree.argtypes=[w.HGLOBAL]
    return ctypes,user,kernel

def _open(user,window):
    """Other programs hold the clipboard for a moment after each copy, so try again briefly."""
    for _ in range(10):
        if user.OpenClipboard(window):return True
        time.sleep(.02)
    return False

def _copy_windows(window,text):
    ctypes,user,kernel=_windows()
    # The last three tell Windows and clipboard managers not to keep or sync this copy.
    items=[(13,text.encode('utf-16-le')+b'\0\0')]+[(user.RegisterClipboardFormatW(n),bytes(4)) for n in
        ('ExcludeClipboardContentFromMonitorProcessing','CanIncludeInClipboardHistory','CanUploadToCloudClipboard')]
    if not _open(user,window):raise OSError('Clipboard busy')
    try:
        if not user.EmptyClipboard():raise OSError('Clipboard unavailable')
        for kind,data in reversed(items):  # the text goes last, so it is never there without the markers
            handle=kernel.GlobalAlloc(2,len(data));target=kernel.GlobalLock(handle) if handle else None
            if not target:raise OSError('Clipboard unavailable')
            ctypes.memmove(target,data,len(data));kernel.GlobalUnlock(handle)
            if not user.SetClipboardData(kind,handle):
                kernel.GlobalFree(handle);raise OSError('Clipboard unavailable')
    finally:user.CloseClipboard()
    return user.GetClipboardSequenceNumber()

def copy(widget,text):
    """Copy one detail. Returns a marker for clear()."""
    if sys.platform=='win32':return _copy_windows(widget.winfo_id(),text)
    widget.clipboard_clear();widget.clipboard_append(text)
    return text

def clear(widget,marker):
    """Empty the clipboard, but only while it still holds the detail copied here."""
    if marker is None:return
    if sys.platform=='win32':
        _,user,_=_windows()
        if user.GetClipboardSequenceNumber()==marker and _open(user,None):
            try:
                if user.GetClipboardSequenceNumber()==marker:user.EmptyClipboard()
            finally:user.CloseClipboard()
        return
    try:
        if widget.clipboard_get()==marker:widget.clipboard_clear()
    except tk.TclError:pass

def attend(parent,title,text,answers,watch):
    """A small window above the browser while the owner works there. Returns their answer, or True as soon as watch() does.
    Closing it gives the last answer."""
    w=tk.Toplevel(parent);w.title(title);w.transient(parent);w.resizable(False,False);given=[]
    frame=ttk.Frame(w,padding=16);frame.pack(fill='both',expand=True)
    ttk.Label(frame,text=text,wraplength=420,justify='left').pack(anchor='w',pady=(6,12))
    bar=ttk.Frame(frame);bar.pack(anchor='w')
    for n,(label,value) in enumerate(answers):
        ttk.Button(bar,text=label,command=lambda x=value:given.append(x),**({} if n else {'style':'Primary.TButton'})).pack(side='left',padx=(0,6))
    w.protocol('WM_DELETE_WINDOW',lambda:given.append(answers[-1][1]));w.attributes('-topmost',True)
    try:
        w.update_idletasks();w.grab_set()
        while not given and w.winfo_exists():
            w.update()
            if not given and w.winfo_exists() and watch():given.append(True)
    except tk.TclError:pass  # Centurion is closing
    finally:
        try:
            if w.winfo_exists():w.destroy()
            if parent.winfo_exists():parent.grab_set()
        except tk.TclError:pass
    return given[0] if given else answers[-1][1]

YOUR_TURN='The details are entered. Check each one in the browser, answer anything else it asks, do any human check, then send the form.'
WATCHING='\n\nIf the site clearly says it accepted the form, Centurion notices, records it and closes the page. Otherwise tell it here. Any button closes that page.'
PICK='. Nothing has been entered yet.\n\nCenturion fills in the boxes as soon as they show. Click Continue if nothing happens.'

def waiting(manual):
    """Rows still to do whose link may be opened today."""
    from .search_flow import TODO
    return [k for k,r in manual.items() if r['status']==TODO and r['ready']]

def dialog(app,v,profile,*,start=None,closed=None):
    """Step through the by-hand list. `closed` runs as the window goes away."""
    from . import reply_sort,search_flow as flow
    queue=waiting(flow.steps(app,v,profile)[1])
    if not queue:return None
    if start in queue:queue=queue[(at:=queue.index(start)):]+queue[:at]  # begin at the selected site, then come round to the rest
    state={'at':0,'row':None,'manual':{},'extra':[],'place':0,'copied':None};opened=set();recorded=set()
    d=tk.Toplevel(app.w);d.title(TITLE);d.geometry('820x680');d.minsize(780,640);d.keep_height=True;d.transient(app.w)
    frame=ttk.Frame(d,padding=16);frame.pack(fill='both',expand=True)
    bar=ttk.Frame(frame);bar.pack(side='bottom',fill='x',pady=(10,0))
    message=tk.StringVar(d);ttk.Label(frame,textvariable=message,style='Warning.TLabel',wraplength=770).pack(side='bottom',anchor='w',pady=(6,0))
    count=tk.StringVar(d);site=tk.StringVar(d);what=tk.StringVar(d);note=tk.StringVar(d);hint=tk.StringVar(d);more=tk.StringVar(d);top=tk.BooleanVar(d,False)
    head=ttk.Frame(frame);head.pack(fill='x')
    ttk.Label(head,textvariable=count,style='Muted.TLabel').pack(side='left')
    ttk.Checkbutton(head,text='Keep this window on top',variable=top,command=lambda:d.attributes('-topmost',top.get())).pack(side='right')
    ttk.Label(frame,textvariable=site,font=('Segoe UI',15,'bold'),wraplength=770).pack(anchor='w',pady=(4,0))
    ttk.Label(frame,textvariable=what,wraplength=770).pack(anchor='w',pady=(2,4))
    links=ttk.Frame(frame);links.pack(anchor='w',pady=(0,4))
    visit=ttk.Button(links,text='Open the form');visit.pack(side='left')
    helper=ttk.Button(links,text='Fill it in for me');helper.pack(side='left',padx=6)
    series=ttk.Button(links,text='Fill in all');series.pack(side='left')
    ttk.Label(frame,textvariable=note,style='Muted.TLabel',wraplength=770).pack(anchor='w',pady=(0,8))
    ttk.Label(frame,text='A picture puzzle or a code sent to you is normal: do it yourself and carry on. If a site wants a photo ID and you would rather not, click Skip for now.',
              style='Muted.TLabel',wraplength=770).pack(anchor='w',pady=(0,6))
    ttk.Label(frame,textvariable=hint,wraplength=770).pack(anchor='w')
    grid=ttk.Frame(frame);grid.pack(fill='x',pady=4)
    pick=ttk.Frame(frame);pick.pack(fill='x',pady=4)
    ttk.Label(pick,text='It also requires').pack(side='left',padx=(0,8))
    adder=Choice(pick,more,(),LABELS,width=28);adder.pack(side='left')
    sent=ttk.Button(bar);sent.pack(side='left',padx=(0,4))
    absent=ttk.Button(bar,text='Not listed there');absent.pack(side='left',padx=4)
    skip=ttk.Button(bar,text='Skip for now');skip.pack(side='left',padx=4)
    back=ttk.Button(bar,text='Back');back.pack(side='left',padx=4)
    ttk.Button(bar,text='Close',command=d.destroy).pack(side='right',padx=4)
    def forget():
        try:clear(d,state['copied'])
        except OSError:pass
        state['copied']=None
    def take(label,text):
        try:state['copied']=copy(d,text)
        except (OSError,tk.TclError):return message.set('Another program is using the clipboard. Click Copy again.')
        message.set(label+' copied. Paste it into the form.')
    def fill():
        for w in grid.winfo_children():w.destroy()
        row=state['row'];wanted,text=asks(queue[state['at']],row);hint.set(text)
        wanted=[*wanted,*(c for c in state['extra'] if c not in wanted)]
        try:person=active_self(v,profile)
        except Exception:hint.set('Your profile is not available. Close this window and unlock Centurion again.');person=None
        shown=details(person,row,wanted,state['place']) if person else [];state['cells']={}
        if row.get('to'):shown.insert(0,('Their email address',[row['to']]))
        for i,(label,choices) in enumerate(shown):
            cell=ttk.Frame(grid);cell.grid(row=i//2,column=i%2,sticky='ew',padx=(0,12),pady=3);grid.columnconfigure(i%2,weight=1,uniform='cell')
            ttk.Label(cell,text=label).pack(anchor='w')
            value=tk.StringVar(cell,choices[0] if choices else 'Not in your profile')
            button=ttk.Button(cell,text='Copy',state='normal' if choices else 'disabled',command=lambda l=label,x=value:take(l,x.get()));button.pack(side='right',padx=(6,0))
            box=ttk.Combobox(cell,textvariable=value,values=choices,state='readonly') if len(choices)>1 else ttk.Entry(cell,textvariable=value,state='readonly')
            box.pack(side='left',fill='x',expand=True);cell.value=value;state['cells'][label]=(value,bool(choices))
        homes=values(person['attributes'],'addresses') if person else []
        if len(homes)>1 and any(c in PLACE for c in wanted):
            cell=ttk.Frame(grid);cell.grid(row=len(shown),column=0,columnspan=2,sticky='ew',pady=3)
            ttk.Label(cell,text='Use this address').pack(side='left',padx=(0,8));box=ttk.Combobox(cell,values=homes,state='readonly');box.current(state['place']);box.pack(side='left',fill='x',expand=True)
            def moved(_event,b=box):state['place']=b.current();fill()
            box.bind('<<ComboboxSelected>>',moved)
        left=[c for c in LABELS if c not in wanted and (c!='page' or row.get('pages'))]
        more.set('');adder.set_values(left if person else ())
    def add(*_):
        code=more.get()
        if code in LABELS and state['row'] and code not in state['extra']:
            state['extra'].append(code);d.after_idle(lambda:fill() if d.winfo_exists() else None)
    def buttons():
        row=state['row'];key=queue[state['at']] if row else None
        sent.configure(text=row.get('button','I sent it') if row else 'I sent it',state='normal' if row and (key in opened or not row['link']) else 'disabled')
        visit.configure(state='normal' if row and row['link'] else 'disabled',text='Open their privacy page' if row and (row.get('to') or row.get('bounce')) else 'Open the form' if not row or row['link'] else 'No link to open')
        absent.configure(state='normal' if key in opened else 'disabled')
        show_in_row(absent,bool(row and row.get('form')));show_in_row(helper,fillable(key,row))
        n=len(batch()) if row else 0;series.configure(text=f'Fill in {n}, one after another');show_in_row(series,n>1)
        ready=bool(row) and (key in opened or not row['link'])  # purple marks the next click: open the form, then record it
        sent.configure(style='Primary.TButton' if ready else 'TButton');visit.configure(style='TButton' if ready else 'Primary.TButton')
        skip.configure(state='normal' if row else 'disabled')
        back.configure(state='normal' if any(k not in recorded for k in queue[:state['at']]) else 'disabled')
    def show(step=0):
        """Go to the next (or previous) row that is still to do."""
        forget();state.update(row=None,extra=[],place=0);manual=state['manual']=flow.steps(app,v,profile)[1];open_rows=set(waiting(manual))
        recorded.update(k for k in queue if k not in open_rows)
        at=state['at']+step
        while 0<=at<len(queue) and queue[at] in recorded:at+=step or 1
        if at<0:at=next((i for i,k in enumerate(queue) if k not in recorded),len(queue))
        state['at']=at
        if state['at']<len(queue):
            row=state['row']=manual[queue[state['at']]];count.set(f"{state['at']+1} of {len(queue)}. {len(recorded)} recorded.")
            site.set(', '.join(row['sites']));what.set(row['what']+('\n'+row['link'] if row['link'] else ''));note.set(row['note']);pick.pack(fill='x',pady=4,after=grid);fill()
        else:
            left=len(queue)-len(recorded);count.set(f'{len(recorded)} of {len(queue)} recorded.');site.set('End of the list')
            what.set(f'You skipped {left}. Click Back to return to them, or do them another day.' if left else 'Everything on this list is recorded. Check back for replies.')
            note.set('');hint.set('');pick.pack_forget()
            for w in grid.winfo_children():w.destroy()
        buttons()
    def go(step):message.set('');show(step)
    def open_form():
        key,row=queue[state['at']],state['row']
        if app.core.is_paused():return message.set('External actions are paused. Resume them on Removal plan first.')
        try:flow.open_row(app,v,profile,key,row)
        except Exception:return message.set('The link was not opened. Try again.')
        opened.add(key);buttons()
        if row.get('bounce'):return message.set('Check the official page for a working route. Do not resend to the failed address.')
        message.set('Opened in your browser. Complete any human check yourself and send the form, then click '+row.get('button','I sent it')+' only if the site accepted it.')
    def fillable(key,row):
        from .form_fill import available
        return bool(row and row['link'] and not row.get('to') and not row.get('bounce')) and available(form_id(key,row))
    def before(key):
        from . import auto_forms
        return auto_forms.attempts(app.core.delivery,profile).get(key,{}).get('outcome')
    def auto_send(key):
        """What form_fill.session needs to press send itself, or nothing when the owner has not turned that on."""
        from . import auto_forms,standing
        from .autopilot import permitted
        from .playwright_assist import SUBMITTED
        if not (standing.allowed(app.core.root,v,'forms') and permitted(v.pilot(),'Forms')) or state['row']['kind']!='form':return {},[]
        # Sent before with an unclear answer: only the owner may send it again.
        if before(key) in auto_forms.SENT:return {},[]
        heard=[]
        def sending(outcome):
            heard.append(outcome)
            kept='sent' if outcome in SUBMITTED else 'sending' if outcome=='sending' else 'unconfirmed' if outcome in ('handed_over_unconfirmed','handed_over_challenge_after_click') else None
            if kept:auto_forms.mark(app.core.delivery,key,profile,kept)
        return {'sending':sending},heard
    def accepted(heard):
        from .playwright_assist import SUBMITTED
        return bool(heard) and heard[-1] in SUBMITTED
    def told(sends):
        return ('Centurion sends a form itself when it asks nothing else. It waits for you at robot checks and at questions it does not know.' if sends else
                'Centurion does not send it, tick any boxes or do any human check. Those are yours.')
    def fill_form():
        """Show exactly what will be entered, then fill the form in a temporary browser for the owner to finish."""
        from . import form_fill
        key,row=queue[state['at']],state['row'];pid=form_id(key,row)
        if app.core.is_paused():return message.set('External actions are paused. Resume them on Removal plan first.')
        labels=ENTRY
        need=set().union(*form_fill.wanted(form_fill.READY[pid]))
        values={c:state['cells'][l][0].get() for c,l in labels.items() if c in need and state['cells'].get(l,(None,False))[1]}
        missing=[LABELS[c] for c in form_fill.READY[pid] if c not in values]
        if missing:return message.set('Not in your profile: '+', '.join(missing)+'. Add it first, or open the form and fill it in yourself.')
        listed='\n'.join(f'{labels[c]}: {values[c]}' for c in labels if c in values);sends,heard=auto_send(key)
        if not messagebox.askyesno('Fill it in for me','Open '+row['link']+' and enter these details?\n\n'+listed+'\n\nThe site may see them before the form is sent. '+told(sends),parent=d):return
        answer=[]
        def finish(problem,watch=None):
            opened.add(key)
            answer.append(attend(d,'Your turn',(problem or YOUR_TURN)+WATCHING,(('The site accepted it',True),('Not yet',False)),watch))
        def choose(what,ready=None):
            opened.add(key)
            attend(d,'One step first','In the browser, '+what+PICK,(('Continue',True),),ready)
        forget();d.update_idletasks()
        try:done=form_fill.session(v,profile,pid,values,approved=True,finish=finish,choose=choose,channel='msedge' if sys.platform=='win32' else None,**sends)
        except ValueError as e:return message.set(str(e))
        except Exception:return message.set('The browser could not open this form. Use Open the form instead.')
        finally:
            if d.winfo_exists():buttons()
        if not d.winfo_exists():return
        if accepted(heard) or answer and answer[-1]:return record()
        message.set('If the site accepted the form, click '+row.get('button','I sent it')+'.' if done else 'Nothing was entered. Use Open the form instead, or click '+row.get('button','I sent it')+' if you sent it yourself.')
    def batch():
        """[(key, details to enter)] from here on, for checked forms the profile can fill completely."""
        try:person=active_self(v,profile)
        except Exception:return []
        from .auto_forms import SENT
        found=[]
        for key in queue[state['at']:]:
            row=state['manual'].get(key)
            # One that may have arrived already is looked at on its own, with its note, never in a row.
            if not row or key in recorded or not fillable(key,row) or before(key) in SENT:continue
            values=entries(person,row,form_id(key,row))
            if values:found.append((key,values))
        return found[:BATCH]
    def fill_all():
        """One agreement for the listed sites, then each form in turn. The owner still checks and sends every one."""
        from . import form_fill
        if app.core.is_paused():return message.set('External actions are paused. Resume them on Removal plan first.')
        plan=batch()
        if not plan:return
        listed='\n'.join(', '.join(state['manual'][k]['sites'])+': '+', '.join(ENTRY[c].lower() for c in ENTRY if c in x) for k,x in plan)
        every={c:x[c] for c in ENTRY for _,x in plan if c in x}
        if not messagebox.askyesno('Fill in several forms','Open these one after another and enter your details?\n\n'+listed+'\n\n'+'\n'.join(f'{ENTRY[c]}: {t}' for c,t in every.items())+
                                   '\n\nEach site gets only the details on its line, and may see them before the form is sent. '+told(auto_send(plan[0][0])[0]),parent=d):return
        forget();missed=[];done=0
        for n,(key,values) in enumerate(plan,1):
            state['at']=queue.index(key);show()
            if state['at']>=len(queue) or queue[state['at']]!=key:continue  # recorded elsewhere meanwhile
            row=state['row'];name=', '.join(row['sites']);answer=[]
            def finish(problem,watch=None):
                opened.add(key)
                answer.append(attend(d,f'{n} of {len(plan)}: {name}',(problem or YOUR_TURN)+WATCHING,(('The site accepted it',True),('Not yet, next one',False),('Stop here',None)),watch))
            def choose(what,ready=None):
                opened.add(key)
                attend(d,f'{n} of {len(plan)}: {name}','In the browser, '+what+PICK,(('Continue',True),),ready)
            sends,heard=auto_send(key);d.update_idletasks()
            try:form_fill.session(v,profile,form_id(key,row),values,approved=True,finish=finish,choose=choose,channel='msedge' if sys.platform=='win32' else None,**sends)
            except Exception:
                # A yes still counts when only closing the browser failed.
                if app.core.is_paused() and not answer:missed.append(name);break
            if not d.winfo_exists():return
            if accepted(heard) or answer and answer[-1]:
                record()
                if key in recorded:done+=1
                else:missed.append(name)
            else:missed.append(name)
            if answer and answer[-1] is None:break
        buttons();message.set(f'{done} recorded.'+(' Still to do: '+', '.join(missed)+'.' if missed else ''))
    def record(not_listed=False):
        key,row=queue[state['at']],state['row'];now=flow.steps(app,v,profile)[1].get(key)
        try:
            if now is None or now['status']!=row['status'] or now['kind']!=row['kind']:raise ValueError('Changed')
            if not_listed:reply_sort.finished(app.core.delivery,v,row['request'],not_listed=True,attested=True)
            else:flow.mark_sent(app,v,profile,key,row)
        except Exception:return message.set('Not recorded. Open Removal tracker and check this site there.')
        show();message.set(', '.join(row['sites'])+': recorded.')
    def gone(event):
        if event.widget is not d:return
        forget()
        if closed:closed()
    visit.configure(command=open_form);helper.configure(command=fill_form);series.configure(command=fill_all);sent.configure(command=record);absent.configure(command=lambda:record(True))
    skip.configure(command=lambda:go(1));back.configure(command=lambda:go(-1));more.trace_add('write',add)
    d.bind('<Destroy>',gone,add='+');d.bind('<Escape>',lambda _:d.destroy())
    show();d.grab_set();d.focus_set()
    return d
