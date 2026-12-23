"""Run Sherlock, Maigret and SpiderFoot (WhatsMyName list) in the separate Centurion-Tools Linux environment.

The owner clicks a button and approves each run. The profile's first and last name are searched by default: SpiderFoot tries them as
the usernames firstlast and first.last, so those results often belong to strangers. Usernames and the name travel over standard input, never on a Windows command line or in a file,
and results come back over standard output. Output is untrusted: account_import.sites() checks every address before it is shown.
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

DISTRO='Centurion-Tools'
RUNNER='/opt/centurion/run.sh'   # root only to hide the Windows desktop from the tools, then the centurion user
TOOLS=('Sherlock','Maigret','SpiderFoot','Name search')
MAX_OUTPUT=8*1024*1024
USERNAME=re.compile(r'[A-Za-z0-9_][A-Za-z0-9_.-]{1,63}')
MISSING=('The account search tools are not set up on this PC, or need a safety update. Run deploy\\account-tools\\setup.ps1 from the current Centurion repository once, '
         'then try again. Import list still works without them.')

def _wsl():return str(Path(os.environ.get('SystemRoot',r'C:\Windows'))/'System32'/'wsl.exe')
def _flags():return getattr(subprocess,'CREATE_NO_WINDOW',0)

def _names():
    r=subprocess.run([_wsl(),'--list','--quiet'],capture_output=True,timeout=20,creationflags=_flags(),env={**os.environ,'WSL_UTF8':'1'})
    return r.stdout.decode('utf-8','replace').replace('\0','').split() if r.returncode==0 else []

def _current():
    return subprocess.run([_wsl(),'-d',DISTRO,'-u','centurion','--exec','test','-x',RUNNER],capture_output=True,timeout=60,creationflags=_flags()).returncode==0

def installed(*,platform=None,names=_names,current=_current):
    """False also for an environment made before run.sh, whose tools could reach the Windows clipboard."""
    if (platform or sys.platform)!='win32':return False
    try:return DISTRO in names() and current()
    except (OSError,subprocess.SubprocessError):return False

def usernames(text):
    """Up to eight usernames separated by semicolons, commas or spaces. Blank gives none."""
    found=list(dict.fromkeys(x for x in re.split(r'[;,\s]+',text or '') if x))
    if len(found)>8 or not all(USERNAME.fullmatch(x) for x in found):raise ValueError('Enter up to eight usernames')
    return found

def search_name(profile):
    """'First Last' in plain letters from the profile's legal name, or None when it cannot be written that way."""
    import unicodedata
    words=[re.sub('[^A-Za-z]','',unicodedata.normalize('NFKD',w)) for w in str(profile['attributes'].get('legal_name') or '').split()]
    words=[w for w in words if w and w.casefold() not in ('jr','sr','ii','iii','iv')]
    return f'{words[0]} {words[-1]}' if len(words)>1 and all(len(w)<=40 for w in (words[0],words[-1])) else None

def _list(value):return value if isinstance(value,list) else [value] if isinstance(value,str) else []

def _start():
    return subprocess.Popen([_wsl(),'-d',DISTRO,'-u','root','--exec',RUNNER],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,creationflags=_flags())

def scan(names,name=None,*,stop,emit=lambda event:None,start=_start):
    """Returns {'accounts':[{'url','tools'}],'failed':[tool]} or None when stopped. `stop` is a threading.Event."""
    import threading
    names=usernames(';'.join(names))
    if not names and not name:raise ValueError('Nothing to search')
    p=start();ended=threading.Event()
    def watch():
        while not ended.wait(.2):
            if stop.is_set():
                try:p.stdin.close()   # the runner ends its tools when its input closes
                except OSError:pass
                if not ended.wait(5):p.kill()
                return
    threading.Thread(target=watch,daemon=True).start()
    failed=[];result=None;size=0
    try:
        p.stdin.write((json.dumps({'usernames':names,'name':name})+'\n').encode());p.stdin.flush()
        while line:=p.stdout.readline(MAX_OUTPUT+1):
            size+=len(line)
            if size>MAX_OUTPUT:raise ValueError('Too much output')
            event=json.loads(line)
            if not isinstance(event,dict):raise ValueError('Unexpected output')
            kind,tool=event.get('event'),event.get('tool')
            if kind=='result':result=event.get('accounts')
            elif tool in TOOLS and kind in ('tool','finished','failed'):
                if kind=='failed':failed.append(tool)
                emit({'event':kind,'tool':tool,'found':event.get('found') if isinstance(event.get('found'),int) else 0})
    except (OSError,ValueError):
        if stop.is_set():return None
        raise ValueError('The account search stopped unexpectedly') from None
    finally:
        ended.set()
        for f in (p.stdin,p.stdout):
            try:f.close()
            except OSError:pass
        try:p.wait(5)
        except subprocess.TimeoutExpired:p.kill();p.wait()
    if stop.is_set():return None
    if not isinstance(result,list):raise ValueError('The account search stopped unexpectedly')
    rows=[{'url':r['url'],'tools':[t for t in TOOLS if t in r['tools']],'for':r.get('for') if type(r.get('for')) is int else None,
           'shown':[re.sub(r'\s+',' ',''.join(c for c in s if c.isprintable()))[:80] for s in (r.get('shown') if isinstance(r.get('shown'),list) else [])[:3] if isinstance(s,str) and s.strip()]} for r in result
          if isinstance(r,dict) and isinstance(r.get('url'),str) and isinstance(r.get('tools'),list)]
    return {'accounts':rows,'failed':failed}

def dialog(app,v,profile,parent,done,*,ready=installed,runner=scan):
    """Ask for usernames (filled in from the profile), run the tools with a Stop button, then show the usual review window."""
    import tkinter as tk
    from queue import Empty,SimpleQueue
    from threading import Event,Thread
    from tkinter import messagebox,simpledialog,ttk
    from .account_import import review,sites
    from .exposure import active_self
    title='Find my accounts'
    if app.core.is_paused():return messagebox.showinfo(title,'External actions are paused. Use Resume external actions on Removal plan first.',parent=parent)
    if not ready():return messagebox.showinfo(title,MISSING,parent=parent)
    current=active_self(v,profile);person=search_name(current);saved=current['attributes'].get('usernames',[])
    if isinstance(saved,str):saved=[saved]
    text=simpledialog.askstring(title,'Your usernames, separated by semicolons (up to eight). Saved ones are filled in.'+(' Leave blank to search only by your name.' if person else ''),initialvalue='; '.join(saved),parent=parent)
    if text is None:return
    try:names=usernames(text)
    except ValueError:return messagebox.showinfo(title,'Enter up to eight usernames. Each needs 2 to 64 letters, digits, underscores, periods or hyphens. Do not enter an email address.',parent=parent)
    if not names and not person:return messagebox.showinfo(title,'Enter at least one username.',parent=parent)
    tried=list(names)+([person.replace(' ','').lower()+' and '+person.replace(' ','.').lower()+' (from your name)'] if person else [])
    if not messagebox.askyesno(title,'Search hundreds of websites for these?\n\n'+'\n'.join(tried)+
                               '\n\nEach website sees what is searched and your internet address. Your email, address and phone are not sent. '
                               'Results from your name often belong to other people. This can take several minutes per line. '
                               'Usernames you enter are saved in your encrypted profile.',parent=parent):return
    try:v.require_external_actions()
    except ValueError:return messagebox.showinfo(title,'External actions are paused, or this is a recovery copy. Nothing was searched.',parent=parent)
    if names!=saved:
        try:v.set_usernames(profile,names,confirmed=True,expected=current)
        except Exception:return messagebox.showerror(title,'The usernames could not be saved. Close this window and try again.',parent=parent)
    stop=Event();events=SimpleQueue()
    d=tk.Toplevel(parent);d.title(title);d.geometry('620x300');d.minsize(560,280);d.transient(parent)
    frame=ttk.Frame(d,padding=16);frame.pack(fill='both',expand=True)
    ttk.Label(frame,text='Searching for your accounts',font=('Segoe UI',15,'bold')).pack(anchor='w')
    active=[t for t in TOOLS if (person if t=='Name search' else names)]
    lines={t:tk.StringVar(d,value=t+': waiting') for t in active}
    for t in active:ttk.Label(frame,textvariable=lines[t]).pack(anchor='w',pady=2)
    meter=ttk.Progressbar(frame,maximum=len(active));meter.pack(fill='x',pady=(8,0))
    note=tk.StringVar(d,value='You can keep this window open and do something else on your PC.')
    ttk.Label(frame,textvariable=note,wraplength=560).pack(anchor='w',pady=8)
    def work():
        try:events.put({'event':'end','result':runner(names,person,stop=stop,emit=events.put)})
        except Exception:events.put({'event':'end','result':False})
    def cancel():stop.set();note.set('Stopping…')
    ttk.Button(frame,text='Stop',command=cancel).pack(side='bottom',anchor='e')
    d.protocol('WM_DELETE_WINDOW',cancel);d.bind('<Escape>',lambda _:cancel())
    def finish(result):
        d.destroy()
        if parent.winfo_exists():parent.grab_set()
        if result is None:return messagebox.showinfo(title,'Stopped. Nothing was saved except your usernames.',parent=parent)
        if result is False or len(result['failed'])==len(active):return messagebox.showerror(title,'The search did not finish. Check your internet connection and try again.',parent=parent)
        found=sites(result['accounts'],names+([person.replace(' ',''),person.replace(' ','.')] if person else []),[str(x) for x in [current['attributes'].get('legal_name')]+_list(current['attributes'].get('aliases')) if x])
        problem=' and '.join(result['failed'])
        if not found['sites']:return messagebox.showinfo(title,'No accounts were found.'+(f' {problem} did not finish.' if problem else ''),parent=parent)
        review(app,v,profile,parent,done,found,note=f'{problem} did not finish, so some accounts may be missing.' if problem else '')
    def poll():
        while True:
            try:e=events.get_nowait()
            except Empty:break
            if e['event']=='end':return finish(e['result'])
            if e['tool'] in lines:lines[e['tool']].set(e['tool']+{'tool':': searching…','failed':': did not finish','finished':f": done, {e['found']} possible accounts"}[e['event']])
            if e['event'] in ('failed','finished'):meter.step(.999)  # A full bar would wrap round to empty.
        if app.core.is_paused() and not stop.is_set():cancel()
        d.after(200,poll)
    d.bind('<Destroy>',lambda e:stop.set() if e.widget is d else None,add='+')
    Thread(target=work,daemon=True).start();d.grab_set();poll()
