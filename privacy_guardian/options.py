"""Choices about how the automatic runs work: how many, on which days, when, and who to leave alone. See docs/options.md.

An option can limit or pace what the owner already allowed. It never turns anything on. The choices are kept inside the
encrypted vault, so they are backed up with it and another program cannot quietly change them. Without any choice, every run
works as it did before this module existed. Choices that cannot be read raise ValueError, so a run stops instead of guessing.
"""
import re
import tkinter as tk
from datetime import timedelta
from tkinter import messagebox,ttk

TITLE='Options'
DEFAULTS={'emails':3,'forms':5,'days':[0,1,2,3,4,5,6],'start':'','followup_wait':0,'recheck_days':30,'hold':[],'skip':[]}
EMAILS=(1,2,3,5,10)
FORMS=(1,2,3,5,10)
WAITS={0:'As soon as they are late',7:'One week after that',14:'Two weeks after that',30:'A month after that'}
RECHECKS={14:'Every two weeks',30:'Every month',60:'Every two months',90:'Every three months'}
HOLDS={'phone':'phone number','street':'street address'}  # details an automatic form may be told to do without
DAYS=('Mon','Tue','Wed','Thu','Fri','Sat','Sun')
STARTS=('',*(f'{h:02d}:15' for h in range(6,22)))
USUAL='Usual times'
STEP=30  # minutes between the daily jobs when the owner picks a start time
ORDER=('AutoSend','Inbox','Recheck','Forms')
DOMAIN=re.compile(r'[a-z0-9.-]{3,253}')

def checked(data):
    """A complete, valid copy, or ValueError."""
    if not isinstance(data,dict) or not set(data)<=set(DEFAULTS):raise ValueError('Invalid options')
    o={**DEFAULTS,**data}
    def some(name,allowed):
        value=o[name]
        if not isinstance(value,(list,tuple)) or any(type(x) not in (int,str) or x not in allowed for x in value):raise ValueError('Invalid options')
        return [x for x in allowed if x in value]
    for name,allowed in (('emails',EMAILS),('forms',FORMS),('followup_wait',WAITS),('recheck_days',RECHECKS)):
        if type(o[name]) is not int or o[name] not in allowed:raise ValueError('Invalid options')
    if type(o['start']) is not str or o['start'] not in STARTS:raise ValueError('Invalid options')
    o['days']=some('days',range(7));o['hold']=some('hold',tuple(HOLDS))
    if not o['days']:raise ValueError('Choose at least one day')
    skip=o['skip']
    if not isinstance(skip,(list,tuple)) or len(skip)>1000 or any(type(d) is not str or not DOMAIN.fullmatch(d) for d in skip):raise ValueError('Invalid options')
    o['skip']=sorted(set(skip))
    return o

def load(vault):return checked(vault.options() or {})

def save(root,vault,data):
    """Keep the choices and drop emails already approved for a company that is now left alone. Returns how many were dropped."""
    from . import auto_send
    o=checked(data);vault.options(o);rows=auto_send._read(root,vault.key)
    keep=[a for a in rows if not skips(o,'email',a['procedure_id'])]
    if keep!=rows:auto_send._write(root,vault.key,keep)
    return len(rows)-len(keep)

def sends_today(o,now):
    """Whether emails and forms may go out on this PC's current day of the week."""
    return now.astimezone().weekday() in o['days']

def skips(o,kind,pid):
    """True when this request reaches a company the owner leaves alone. One request can cover several sites, so any of them counts."""
    if not o['skip']:return False
    from .planning import PLANNING_ROUTES
    from .reply_sort import domain_of
    return any(PLANNING_ROUTES.get(d)==(kind,pid) for d in o['skip']) or kind=='email' and domain_of(pid) in o['skip']

def skips_site(o,domain):
    from .planning import PLANNING_ROUTES
    return domain in o['skip'] or domain in PLANNING_ROUTES and skips(o,*PLANNING_ROUTES[domain])

def wait(o):return timedelta(days=o['followup_wait'])

def job_time(o,job):
    """When one daily job starts, or None for its usual time."""
    if not o['start']:return None
    hour,minute=map(int,o['start'].split(':'));total=hour*60+minute+STEP*ORDER.index(job)
    return f'{total//60:02d}:{total%60:02d}'

def often(o):return RECHECKS[o['recheck_days']]

def on_days(o):
    return '' if len(o['days'])==7 else ', on weekdays' if o['days']==[0,1,2,3,4] else ', on '+', '.join(DAYS[d] for d in o['days'])

def companies(registry):
    """{domain: name} of every company Centurion can search or ask, by name."""
    from .auto_send import DESTINATIONS
    from .planning import PLANNING_ROUTES
    from .reply_sort import domain_of
    from .self_search import sites
    names={b.domain:b.name for b in registry.list()}
    found={b.domain for b,_ in sites(registry)}|set(PLANNING_ROUTES)|{domain_of(p) for p in DESTINATIONS}
    return dict(sorted(((d,names.get(d,d)) for d in found),key=lambda x:x[1].casefold()))

def dialog(app,v,*,closed=None):
    """One page of choices. Returns the window."""
    root=app.core.root
    try:now=load(v);note_text=''
    except ValueError:now=checked({});note_text='Your saved options could not be read, so the daily runs are stopped. Check these and click Save.'
    d=tk.Toplevel(app.w);d.title(TITLE);d.transient(app.w)
    frame=ttk.Frame(d,padding=16);frame.pack(fill='both',expand=True)
    ttk.Label(frame,text='How Centurion works by itself',font=('Segoe UI',15,'bold')).pack(anchor='w')
    ttk.Label(frame,text='You do not have to change anything here. These only shape what you turned on in Automate everything.',style='Muted.TLabel',wraplength=680).pack(anchor='w',pady=(2,10))
    grid=ttk.Frame(frame);grid.pack(fill='x');grid.columnconfigure(1,weight=1)
    picks={}
    def row(text):
        n=grid.grid_size()[1];ttk.Label(grid,text=text).grid(row=n,column=0,sticky='w',pady=4,padx=(0,16));cell=ttk.Frame(grid);cell.grid(row=n,column=1,sticky='w',pady=4);return cell
    def pick(name,text,labels):
        """labels maps each value to its wording."""
        cell=row(text);box=ttk.Combobox(cell,values=list(labels.values()),state='readonly',width=30);box.set(labels[now[name]]);box.pack(side='left')
        picks[name]=lambda:next(k for k,l in labels.items() if l==box.get())
        box.option=name;return box
    def number(n):return f'Up to {n} a day'
    pick('emails','Emails',{n:number(n)+(' (usual)' if n==DEFAULTS['emails'] else '') for n in EMAILS})
    pick('forms','Opt-out forms',{n:number(n)+(' (usual)' if n==DEFAULTS['forms'] else '') for n in FORMS})
    cell=row('Send on');days=[tk.BooleanVar(d,i in now['days']) for i in range(7)]
    for i,name in enumerate(DAYS):ttk.Checkbutton(cell,text=name,variable=days[i]).pack(side='left',padx=(0,8))
    pick('start','Start at',{s:s or USUAL for s in STARTS})
    pick('followup_wait','Follow up with a late company',WAITS)
    pick('recheck_days','Check removed pages again',RECHECKS)
    cell=row('Leave these forms to me');hold={k:tk.BooleanVar(d,k in now['hold']) for k in HOLDS}
    for k,label in HOLDS.items():ttk.Checkbutton(cell,text='Forms that need my '+label,variable=hold[k]).pack(side='left',padx=(0,12))
    names=companies(app.core.registry);skip=[x for x in now['skip']]
    shown={f'{n} ({x})' if n!=x else x:x for x,n in names.items()}
    ttk.Label(frame,text='Companies to leave alone',font=('Segoe UI',11,'bold')).pack(anchor='w',pady=(12,2))
    ttk.Label(frame,text='Centurion does not search, email, send forms to or check these by itself. Type part of a name to find one.',style='Muted.TLabel',wraplength=680).pack(anchor='w')
    line=ttk.Frame(frame);line.pack(fill='x',pady=6)
    find=ttk.Combobox(line,values=list(shown),width=46);find.pack(side='left')
    add=ttk.Button(line,text='Leave alone');add.pack(side='left',padx=6)
    back=ttk.Button(line,text='Include again',state='disabled');back.pack(side='left')
    area=ttk.Frame(frame);area.pack(fill='both',expand=True)
    scroll=ttk.Scrollbar(area);scroll.pack(side='right',fill='y')
    box=tk.Listbox(area,height=4,yscrollcommand=scroll.set,exportselection=False)
    box.pack(fill='both',expand=True);scroll.configure(command=box.yview)
    note=tk.StringVar(d,note_text);ttk.Label(frame,textvariable=note,style='Warning.TLabel',wraplength=680).pack(anchor='w',pady=6)
    bar=ttk.Frame(frame);bar.pack(fill='x')
    keep=ttk.Button(bar,text='Save',style='Primary.TButton');keep.pack(side='left')
    usual=ttk.Button(bar,text='Back to usual');usual.pack(side='left',padx=6)
    ttk.Button(bar,text='Cancel',command=d.destroy).pack(side='right')
    def fill():
        box.delete(0,'end')
        for x in sorted(skip,key=lambda x:names.get(x,x).casefold()):box.insert('end',next((l for l,k in shown.items() if k==x),x))
        back.configure(state='disabled')
    def narrow(_=None):
        text=find.get().casefold().strip();find.configure(values=[l for l in shown if text in l.casefold()])
    def leave():
        text=find.get().strip();matches=[l for l in shown if text and text.casefold() in l.casefold()]
        label=text if text in shown else matches[0] if len(matches)==1 else None
        if label is None:return note.set('No company matches that. Try part of its name.' if not matches else f'{len(matches)} companies match. Open the list and pick one.')
        if shown[label] not in skip:skip.append(shown[label])
        find.set('');narrow();note.set('');fill()
    def include():
        for i in reversed(box.curselection()):skip.remove(shown.get(box.get(i),box.get(i)))
        fill()
    def chosen():
        return {**{k:f() for k,f in picks.items()},'days':[i for i,x in enumerate(days) if x.get()],'hold':[k for k,x in hold.items() if x.get()],'skip':skip}
    def store(data):
        if not data['days']:return note.set('Choose at least one day. To stop sending, use Automate everything.')
        more=[t for k,t in (('emails','emails'),('forms','forms')) if data[k]>now[k]]
        if more and not messagebox.askyesno(TITLE,'Allow up to '+' and '.join(f"{data[k]} real {t}" for k,t in (('emails','emails'),('forms','forms')) if t in more)+
                ' a day? They go only to companies you allowed and cannot be taken back. Many emails at once from a new Gmail account can look like spam to Google.',parent=d):return
        try:dropped=save(root,v,data)
        except Exception:return note.set('Not saved. Try again.')
        text=retime(data['start']) if data['start']!=now['start'] else ''
        if dropped:text=(f'{dropped} approved email'+('' if dropped==1 else 's')+' to companies you leave alone will not be sent. '+text).strip()
        d.destroy();app.refresh_mode()
        if text:app.show_info(TITLE,text)
    def retime(start):
        """Move the daily runs that Windows already has. Nothing new is registered from here."""
        from .auto_email_setup import task_state
        from .hands_off import TASKS
        from .one_folder import TIMES,launch_job,updater_script
        script=updater_script()
        if script is None or not any(task_state(t)=='on' for t in TASKS):return ''
        try:launch_job(script,'Schedule',TIMES,confirmed=True,at=start or None)
        except Exception:return 'The new start time was saved, but the Windows scheduler window did not open. Choose the time again to retry.'
        return 'A window is changing the time of your daily runs in Windows.'
    add.configure(command=leave);back.configure(command=include);find.bind('<KeyRelease>',narrow);find.bind('<Return>',lambda _:leave())
    box.bind('<<ListboxSelect>>',lambda _:back.configure(state='normal' if box.curselection() else 'disabled'))
    keep.configure(command=lambda:store(chosen()));usual.configure(command=lambda:store({**DEFAULTS,'skip':skip}))
    d.bind('<Escape>',lambda _:d.destroy())
    if closed:d.bind('<Destroy>',lambda e:closed() if e.widget is d else None)
    fill();d.grab_set();d.focus_set()
    return d
