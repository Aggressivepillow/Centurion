"""Opt-in local desktop reminder after a locked review.

Shows only aggregate counts from the locked status snapshot (never names, brokers or
profile data) in a small window that closes itself. No network, no vault unlock, no
external action. To avoid hourly nagging it notifies when the due count rises, or at
most once a day while items stay due.
"""
import json
import os
import tempfile
from datetime import datetime,timezone,timedelta
from pathlib import Path

STATE='notify-state.json'
REPEAT_AFTER=timedelta(hours=24)

def _read(root):
    p=Path(root)/STATE
    try:
        if p.is_symlink() or not p.is_file() or p.stat().st_size>1024:return {}
        data=json.loads(p.read_text(encoding='utf-8'))
        return data if isinstance(data,dict) else {}
    except (OSError,ValueError):return {}

def _write(root,data):
    root=Path(root)
    fd,name=tempfile.mkstemp(prefix='notify-',suffix='.tmp',dir=root)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:json.dump(data,f)
        os.replace(name,root/STATE)
    finally:Path(name).unlink(missing_ok=True)

def should_notify(previous,total,now):
    if not isinstance(total,int) or total<=0:return False
    last_total=previous.get('total');last=previous.get('notified_at')
    if not isinstance(last_total,int) or total>last_total:return True
    try:when=datetime.fromisoformat(last)
    except (TypeError,ValueError):return True
    return now-when>=REPEAT_AFTER

def message(status):
    total=status.get('total') or 0
    parts=[]
    if status.get('manual_due'):parts.append(str(status['manual_due'])+' manual request review(s)')
    if status.get('delivery_review'):parts.append(str(status['delivery_review'])+' email request review(s)')
    return str(total)+' item(s) due in Centurion: '+', '.join(parts)+'. Open the app to review. Nothing was sent.'

def show_window(text,seconds=30):
    import tkinter as tk
    from tkinter import ttk
    root=tk.Tk();root.title('Centurion reminder');root.attributes('-topmost',True)
    root.resizable(False,False)
    frame=ttk.Frame(root,padding=14);frame.pack(fill='both',expand=True)
    ttk.Label(frame,text=text,wraplength=360).pack(anchor='w')
    ttk.Button(frame,text='Dismiss',command=root.destroy).pack(anchor='e',pady=(10,0))
    root.after(seconds*1000,root.destroy)
    root.mainloop()

def notify_after_review(root,status,*,now=None,show=None):
    """Return True if a reminder was shown. Only for a successful local snapshot."""
    if status.get('status')!='ok' or status.get('mode')!='local_review_only':return False
    now=now or datetime.now(timezone.utc)
    root=Path(root);previous=_read(root);total=status.get('total')
    if not should_notify(previous,total,now):
        if isinstance(total,int) and total<=0 and previous:_write(root,{'total':0,'notified_at':previous.get('notified_at')})
        return False
    if show is None:
        from .popups import show as popup
        popup(root,message(status))
    else:show(message(status))
    _write(root,{'total':total,'notified_at':now.isoformat()})
    return True
