"""Local job, request and reviewed procedure health. No browser or network access."""
import json
from datetime import datetime,timezone,timedelta
from pathlib import Path
from .automation_dashboard import JOBS,STALE,_status,_when
from .route_check import routes,MAX_AGE_DAYS
from .removal import stamp

def route_issues(current,report):
    known={(r['procedure_id'],r['kind'],r['url']) for r in current}
    if not isinstance(report,list) or len(report)>5000:raise ValueError('Invalid route report')
    seen=set();issues=[]
    for row in report:
        if not isinstance(row,dict):raise ValueError('Invalid result')
        key=tuple(row.get(k) for k in ('procedure_id','kind','url'))
        if not all(isinstance(x,str) for x in key) or key not in known or key in seen:continue
        seen.add(key)
        state=row.get('result')
        if state=='reachable':continue
        issue={'gone':'Missing page','redirected_off_site':'Off-site redirect','blocked_by_site':'Blocked'}.get(state,'Inconclusive')
        issues.append((key[0],issue,'Review '+key[1]+' before use'))
    if known-seen:issues.append(('Routes',str(len(known-seen))+' pages missing from report','Check latest weekly workflow'))
    return issues

def inspect(core,now=None,report=None):
    now=now or datetime.now(timezone.utc)
    rows=[]
    for label,config,file,_ in JOBS:
        enabled=(Path(core.root)/config).is_file()
        if not enabled:continue
        data=_status(core.root,file) or {}
        at=_when(data.get('checked_at'))
        # A consumed signed approval file is not an active job.
        if config=='auto-send-approvals.json':
            grants=_status(core.root,config)
            if grants and grants.get('approvals')==[]:continue
        if data.get('status')=='held':continue
        if not at or at>now or now-at>STALE:
            rows.append((label,'Missing, stale or future run','Check task schedule and local key'))
        elif data.get('status')!='ok' or any(data.get(k) for k in ('failed','uncertain','skipped','expired')):
            rows.append((label,'Failed or needs review','Inspect automation dashboard'))
    cutoff=stamp(now-timedelta(days=7))
    for label,items,field in [('Email',core.delivery.list(),'next_review'),('Form',core.operations.status(now=now)['cases'],'due')]:
        count=sum(bool(r.get(field) and r[field]<=cutoff) for r in items)
        if count:rows.append((label,str(count)+' reviews overdue by 7+ days','Review follow-ups'))
    current=routes(now.date())
    for pid in sorted({r['procedure_id'] for r in current if not 0<=r['review_age_days']<=MAX_AGE_DAYS}):
        rows.append((pid,'Procedure date needs review','Review official instructions'))
    if report is not None:rows.extend(route_issues(current,report))
    return rows

def panel(app):
    import tkinter as tk
    from tkinter import ttk,filedialog,messagebox
    w=tk.Toplevel(app.w);w.title('Health check');w.geometry('875x480');w.transient(app.w)
    note=tk.StringVar()
    ttk.Label(w,textvariable=note,wraplength=800).pack(anchor='w',padx=10,pady=6)
    table=app.tree(w,[('Area',240),('Finding',265),('Next action',310)],'Nothing needs your attention.')
    controls=ttk.Frame(w);controls.pack(fill='x',padx=8,pady=6)
    report=None;timer=None
    def refresh():
        table.delete(*table.get_children())
        try:
            rows=inspect(app.core,report=report)
            for row in rows:table.insert('','end',values=row)
            source='The weekly link check is not loaded.' if report is None else 'Imported snapshot only. Check its date on GitHub.'
            note.set((str(len(rows))+(' thing needs' if len(rows)==1 else ' things need')+' your attention. ' if rows else 'Everything checked here looks fine. ')+'Refreshes every minute. '+source)
        except Exception:note.set('Health check unavailable. Check local records.')
    def tick():
        nonlocal timer
        refresh();timer=w.after(60000,tick)
    def load():
        nonlocal report
        path=filedialog.askopenfilename(parent=w,title='Choose the weekly route-check.json',filetypes=[('JSON','*.json')])
        if not path:return
        try:
            with open(path,'rb') as f:raw=f.read(2000001)
            if len(raw)>2000000:raise ValueError
            data=json.loads(raw)
            route_issues(routes(),data)
        except Exception:return messagebox.showerror('Health check','Invalid route report.',parent=w)
        report=data;refresh()
    def cancel(e):
        if e.widget is w and timer is not None:w.after_cancel(timer)
    w.bind('<Destroy>',cancel,add='+')
    ttk.Button(controls,text='Load weekly route report',command=load).pack(side='left',padx=4)
    ttk.Button(controls,text='Refresh',command=refresh).pack(side='left',padx=4)
    ttk.Button(controls,text='Automation dashboard',command=lambda:(w.destroy(),app.automation_dashboard())).pack(side='left',padx=4)
    ttk.Button(controls,text='Close',command=w.destroy).pack(side='right',padx=4)
    tick()
