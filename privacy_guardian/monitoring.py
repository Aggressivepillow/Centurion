"""Count-only desktop monitoring and local notification preferences."""
from datetime import datetime,timezone,timedelta
from pathlib import Path
from .automation_dashboard import _status,_when,JOBS

NAME='notification-preferences.json'
LABELS={'tray':'Windows tray alerts for due reviews (click to open Home)','bell':'Due reminder sound','watch':'Show recent scheduled activity in the main window',
        'discovery':'Discovery popups','recheck':'Listing recheck popups',
        'popups':'Show daily run messages as Windows pop-ups','monthly':'Save a progress report each month in Centurion Reports'}
ADDED=('tray','popups','monthly')  # Newer settings, off in a file saved before they existed.
DEFAULTS={k:k not in ('watch',*ADDED) for k in LABELS}

def _filled(data):
    return dict({k:False for k in ADDED},**data) if isinstance(data,dict) else data

def settings(root):
    try:data=_status(root,NAME)
    except OSError:data=None
    data=_filled(data)
    if not data or set(data)!=set(DEFAULTS) or any(type(v) is not bool for v in data.values()):
        return DEFAULTS.copy()
    return data

def save(root,data):
    from .scheduled_backup import _write_json
    data=_filled(data)
    if set(data)!=set(DEFAULTS) or any(type(v) is not bool for v in data.values()):raise ValueError('Invalid settings')
    _write_json(Path(root)/NAME,data)

def recent(root,now=None):
    now=now or datetime.now(timezone.utc)
    totals=[0,0,0,0]
    for index,((_,_,file,_),key) in enumerate(zip(JOBS,('uncertain','needs_owner','may_be_back','new_candidates'))):
        try:st=_status(root,file) or {}
        except OSError:continue
        at=_when(st.get('checked_at'))
        count=st.get(key)
        if st.get('status')=='ok' and at and timedelta(0)<=now-at<timedelta(days=1) and type(count) is int and count>0:
            totals[index]=count
        if key=='new_candidates' and st.get('status')=='ok' and at and timedelta(0)<=now-at<timedelta(days=1):
            extra=st.get('possible_returns')
            if type(extra) is int and extra>0:totals[2]+=extra
    return tuple(totals)



def configure(app):
    import tkinter as tk
    from tkinter import ttk,messagebox
    w=tk.Toplevel(app.w);w.title('Notifications');w.transient(app.w)
    prefs=settings(app.core.root)
    boxes={k:tk.BooleanVar(w,value=v) for k,v in prefs.items()}
    for k,label in LABELS.items():
        ttk.Checkbutton(w,text=label,variable=boxes[k]).pack(anchor='w',padx=12,pady=5)
    ttk.Label(w,text='Latest runs in the last 24 hours. Refreshes every minute while open. Mail delivery and inbox warnings stay enabled.',wraplength=390,style='Muted.TLabel').pack(anchor='w',padx=12,pady=6)
    def apply():
        try:save(app.core.root,{k:b.get() for k,b in boxes.items()})
        except OSError:return messagebox.showerror('Notifications','Could not save settings.',parent=w)
        w.destroy();app.refresh_due()
    bar=ttk.Frame(w);bar.pack(fill='x',padx=8,pady=8)
    ttk.Button(bar,text='Save',command=apply,style='Primary.TButton').pack(side='left',padx=4)
    ttk.Button(bar,text='Cancel',command=w.destroy).pack(side='right',padx=4)
    w.grab_set()
