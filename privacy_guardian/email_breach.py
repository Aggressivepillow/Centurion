"""Optional check of one email address against known breaches, using XposedOrNot's free API. See docs/breach-assistance.md.

Off by default. The whole address goes to that outside service, so the owner turns it on first and each check is one click for
one address. No automatic checks or retries. The address and the results are never saved or logged.
"""
import json
import re
import ssl
import tkinter as tk
from pathlib import Path
from tkinter import ttk
from urllib.error import HTTPError,URLError
from urllib.parse import quote
from urllib.request import HTTPSHandler,ProxyHandler,Request,build_opener
from .breach import NoRedirect
from .controls import require_running
from .discovery import values

TITLE='Email breach check'
SETTINGS='email-breach.json'
ENDPOINT='https://api.xposedornot.com/v1/breach-analytics?email='
MAX_RESPONSE=4*1024*1024
MAX_BREACHES=2000
EMAIL=re.compile(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]{1,64}@(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,63}")
DOMAIN=re.compile(r'(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}')

class CheckError(ValueError):
    """A reason that is safe to show: it never holds the address or the service's own text."""

def enabled(root):
    p=Path(root)/SETTINGS
    try:
        if p.is_symlink() or not p.is_file() or p.stat().st_size>1024:return False
        return json.loads(p.read_text(encoding='utf-8'))=={'enabled':True}
    except (OSError,ValueError):return False

def set_enabled(root,value,*,confirmed=False):
    if type(value) is not bool or confirmed is not True:raise ValueError('Explicit owner choice required')
    p=Path(root)/SETTINGS
    if not value:return p.unlink(missing_ok=True)
    from .scheduled_backup import _write_json
    _write_json(p,{'enabled':True})

def request_breaches(email):
    """Return the raw answer. A documented "Not found" answer may arrive as HTTP 404."""
    req=Request(ENDPOINT+quote(email,safe=''),headers={'Accept':'application/json','User-Agent':'PrivacyGuardian/0.41'},method='GET')
    opener=build_opener(ProxyHandler({}),NoRedirect(),HTTPSHandler(context=ssl.create_default_context()))
    try:
        with opener.open(req,timeout=20) as response:
            if response.status!=200 or response.headers.get_content_type()!='application/json':raise CheckError('XposedOrNot sent an answer Centurion does not recognize.')
            return response.read(MAX_RESPONSE+1)
    except HTTPError as e:
        with e:
            if e.code==404:return e.read(MAX_RESPONSE+1)
            if e.code==429:raise CheckError('XposedOrNot allows 25 checks an hour and 100 a day. Try again later.') from None
            raise CheckError('XposedOrNot refused the check or is not working right now. Try again later.') from None
    except (URLError,OSError):raise CheckError('XposedOrNot could not be reached. Check your internet connection and try again.') from None

def _text(value,limit=300):
    value=' '.join(''.join(c if c.isprintable() else ' ' for c in value).split()) if isinstance(value,str) else ''
    return value if len(value)<=limit else value[:limit-1]+'…'

def parse(raw):
    """Read the untrusted answer strictly. An unknown shape is an error, never "nothing found"."""
    odd=CheckError('XposedOrNot sent an answer Centurion does not recognize.')
    if not isinstance(raw,bytes) or not 1<=len(raw)<=MAX_RESPONSE:raise odd
    try:data=json.loads(raw)
    except (ValueError,RecursionError):raise odd from None
    if not isinstance(data,dict):raise odd
    if data.get('Error')=='Not found':return []
    if 'ExposedBreaches' not in data or 'Error' in data:raise odd
    if data['ExposedBreaches'] is None:return []
    rows=data['ExposedBreaches'].get('breaches_details') if isinstance(data['ExposedBreaches'],dict) else None
    if not isinstance(rows,list) or len(rows)>MAX_BREACHES:raise odd
    result=[]
    for row in rows:
        name=_text(row.get('breach'),120) if isinstance(row,dict) else ''
        if not name:raise odd
        domain=_text(row.get('domain'),253).lower();exposed=[x for x in (_text(p,60) for p in str(row.get('xposed_data') or '').split(';')) if x]
        year=_text(str(row.get('xposed_date') or ''),20)
        result.append({'name':name,'domain':domain if DOMAIN.fullmatch(domain) else '','year':year,'exposed':exposed[:40],
                       'password':any('password' in x.casefold() for x in exposed)})
    # Leaked passwords first, then newest.
    return sorted(sorted(result,key=lambda r:r['year'],reverse=True),key=lambda r:not r['password'])

def check(root,email,*,confirmed=False,transport=None):
    if confirmed is not True:raise ValueError('Explicit single address check approval required')
    root=Path(root)
    if not enabled(root):raise CheckError('Turn on the email breach check first.')
    email=email.strip() if isinstance(email,str) else ''
    if len(email)>254 or not EMAIL.fullmatch(email):raise CheckError('Enter one full email address, such as name@example.com.')
    require_running(root)
    return parse((transport or request_breaches)(email))

def advice(row):
    if row['password']:return 'A password was in this breach. Change it there and everywhere else you used it, and turn on two-factor sign-in.'
    return 'No password is listed for this breach. Watch for scam emails that use these details, and close the account if you no longer need it.'

def window(app,v,profile_id,parent=None):
    from . import waiting
    from .exposure import active_self
    root=app.core.root;person=active_self(v,profile_id)
    d=tk.Toplevel(app.w);d.title(TITLE);d.geometry('940x660');d.minsize(820,580);d.transient(parent or app.w)
    frame=ttk.Frame(d,padding=16);frame.pack(fill='both',expand=True)
    bar=ttk.Frame(frame);bar.pack(side='bottom',fill='x',pady=(8,0))
    ttk.Label(frame,text='Check an email address for known breaches',font=('Segoe UI',15,'bold')).pack(anchor='w')
    ttk.Label(frame,text='This sends the full email address you choose to XposedOrNot (xposedornot.com), an outside service that is not part of Centurion. '
              'It also sees your internet address. Its privacy policy says it does not log the emails people check, but Centurion cannot verify that. '
              'Centurion sends nothing else, and does not save the address or the results.',wraplength=880).pack(anchor='w',pady=6)
    allow=tk.BooleanVar(d,value=enabled(root))
    message=tk.StringVar(d);detail=tk.StringVar(d);rows={}
    toggle=ttk.Checkbutton(frame,text='Allow Centurion to send an email address to XposedOrNot when I click Check',variable=allow);toggle.pack(anchor='w',pady=(0,8))
    line=ttk.Frame(frame);line.pack(fill='x')
    ttk.Label(line,text='Your email address').pack(side='left',padx=(0,8))
    emails=values(person['attributes'],'emails');email=tk.StringVar(d,value=emails[0] if emails else '')
    ttk.Combobox(line,textvariable=email,values=emails,width=44).pack(side='left')
    go=ttk.Button(line,text='Check');go.pack(side='left',padx=8)
    ttk.Label(frame,textvariable=message,style='Warning.TLabel',wraplength=880).pack(anchor='w',pady=8)
    tree=app.tree(frame,[('Breach',220),('Website',200),('Year',80),('Password leaked',130),('What leaked',300)],'No results yet.')
    ttk.Label(frame,textvariable=detail,wraplength=880).pack(anchor='w',pady=8)
    ttk.Label(frame,text='Breach data from XposedOrNot (xposedornot.com).').pack(anchor='w')
    track=ttk.Button(bar,text='Track steps for this site',state='disabled');track.pack(side='left',padx=4)
    ttk.Button(bar,text='Close',command=d.destroy).pack(side='right',padx=4)
    bar.lift()
    def clear():
        rows.clear();tree.delete(*tree.get_children());detail.set('');track.configure(state='disabled')
    def ready():go.configure(state='normal' if allow.get() else 'disabled')
    def switch():
        try:set_enabled(root,allow.get(),confirmed=True);message.set('' if allow.get() else 'Off. Centurion will not send any address.')
        except Exception:allow.set(enabled(root));message.set('That choice could not be saved. Try again.')
        ready()
    def run():
        clear();message.set('')
        if app.core.is_paused():return message.set('External actions are paused. Use Resume external actions on Removal plan first.')
        address=email.get();go.configure(state='disabled')
        try:
            v.require_external_actions()
            found=waiting.run(d,'Asking XposedOrNot about this address.',lambda:check(root,address,confirmed=True))
        except CheckError as e:return message.set(str(e))
        except Exception:return message.set('The check could not be completed. Nothing was saved.')
        finally:ready()
        for n,row in enumerate(found):
            rows[str(n)]=row
            tree.insert('','end',iid=str(n),values=(row['name'],row['domain'] or '—',row['year'] or '—','Yes' if row['password'] else 'No',', '.join(row['exposed']) or '—'))
        leaked=sum(r['password'] for r in found)
        message.set(f"Found in {len(found)} known {'breach' if len(found)==1 else 'breaches'}, {leaked} with a password. Select one to see what to do." if found else
                    'Not found in the breaches XposedOrNot knows about. This does not prove the address was never leaked.')
        if found:tree.selection_set('0');tree.focus('0')
    def select(_event=None):
        row=rows.get(app.selected(tree));track.configure(state='normal' if row and row['domain'] else 'disabled')
        detail.set(('Leaked: '+(', '.join(row['exposed']) or 'not listed')+'.\n'+advice(row)) if row else '')
    def follow():
        row=rows.get(app.selected(tree))
        if not row or not row['domain']:return
        from .breach_remediation import add
        try:status=add(root,v,profile_id,row['domain'],confirmed=True)['status']
        except Exception:return message.set('That site could not be saved. Close this window and try again.')
        message.set(('Saved ' if status=='planned' else 'You already track ')+row['domain']+'. Open Breach remediation on Privacy services to work through the steps.')
    toggle.configure(command=switch);go.configure(command=run);track.configure(command=follow)
    tree.bind('<<TreeviewSelect>>',select);d.bind('<Escape>',lambda _:d.destroy())
    def closed(event):
        if event.widget is d and parent is not None:
            try:parent.grab_set()
            except tk.TclError:pass  # The window behind was closed too.
    d.bind('<Destroy>',closed,add='+')
    ready();d.grab_set();toggle.focus_set()
    return d

def dialog(app):
    def show(v):
        from .first_listing import own_profile
        profile=own_profile(app,v,TITLE)
        if profile is not None:window(app,v,profile)
    app.with_vault(show)
