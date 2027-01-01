"""A local, read-only inbox. Each handoff checks current eligibility again."""
from datetime import datetime,timezone
from tkinter import ttk
import tkinter as tk
from . import inbox_auto
from .outbound import PROCEDURES
from .operations import PROCEDURES as FORMS
from .removal import stamp
from .desktop_layout import words

GROUPS=('All','Confirmation','Delivery','Reply','Follow-up','Recheck')

def items(core,vault,now=None):
    from .listing_verification import all_followup_rows
    now=now or datetime.now(timezone.utc)
    active=set(vault.active_self_ids())
    rows=[]
    def email(pid):return PROCEDURES.get(pid,{}).get('sender_domain','Unknown')
    for r in inbox_auto.pending_reviews(core.delivery,vault):
        if r['profile_id'] not in active:continue
        kind='Confirmation' if r['action'] in ('owner_confirmation','owner_link') else 'Reply'
        if r['action'] in ('owner_bounce','owner_delay'):kind='Delivery'
        rows.append((kind,r['seen'],email(r['procedure_id']),inbox_auto.LABELS.get(r['action'],'Review message'),'reply',r['key']))
    for r in core.delivery.due(now):
        if r['profile_id'] not in active:continue
        state=r['state']
        kind='Delivery' if state in ('delivery_uncertain','reserved','followup_reserved','manual_review') else 'Follow-up'
        reason='Check delivery before retrying' if kind=='Delivery' else 'Check that the listing is gone' if state=='completion_claimed' else words(state)+'. Look for a reply.'
        rows.append((kind,r['next_review'] or r['updated'],email(r['procedure_id']),reason,'delivery',r['id']))
    for r in core.operations.status(now=now)['cases']:
        issue=r['state'] in ('manual_review','recurrence')
        if not issue and not (r['due'] and r['due']<=stamp(now)):continue
        pid=r['procedure_id']
        rows.append(('Delivery' if issue else 'Follow-up',r['due'] or r['updated'],FORMS[pid]['broker'],
                     'Web form: '+words(r['state']),'requests',pid))
    for r in all_followup_rows(core.root,vault,core.registry,core.delivery,now=now):
        if r['is_due']:rows.append(('Recheck',r['due'],r['broker'],words(r['reason']),'verify',r['id']))
    if active!=set(vault.active_self_ids()):raise ValueError('Profile access changed')
    return sorted(rows,key=lambda r:(GROUPS.index(r[0]),r[1],r[2]))

def panel(app,vault):
    w=tk.Toplevel(app.w);w.title('Action inbox');w.geometry('970x510');w.transient(app.w)
    group=ttk.Combobox(w,state='readonly',values=GROUPS);group.current(0);group.pack(anchor='w',padx=12,pady=8)
    table=app.tree(w,[('Type',120),('Check on',160),('Broker',230),('Action needed',425)],'Nothing needs you right now.')
    note=tk.StringVar()
    ttk.Label(w,textvariable=note,wraplength=900).pack(anchor='w',padx=10,pady=6)
    bar=ttk.Frame(w);bar.pack(fill='x',padx=8,pady=6)
    records={}
    def refresh(event=None):
        records.clear();table.delete(*table.get_children())
        try:rows=items(app.core,vault)
        except Exception:note.set('Records unavailable. Refresh to check access.');return
        for row in rows:
            if group.get() in ('All',row[0]):
                records[table.insert('','end',values=(row[0],row[1],*row[2:4]))]=row
        note.set(f'{len(records)} of {len(rows)} shown. Double-click one to open it.' if records else 'Nothing to open.')
    def open_item():
        row=records.get(app.selected(table))
        if not row:return
        try:current=items(app.core,vault)
        except Exception:current=[]
        if row not in current:refresh();return
        action,key=row[-2:]
        w.destroy()
        if action=='reply':return app.automatic_inbox_handling()
        if action=='verify':return app.verify_original_listing(key)
        app.navigate(action)
        if action=='delivery':app.refresh_delivery();tree=app.dt
        else:app.show_all_requests();tree=app.rt
        if tree.exists(key):
            tree.selection_set(key);tree.see(key);tree.focus(key)
            if action=='requests':app.update_actions()
    def tick():
        nonlocal timer
        if set(vault.active_self_ids())!=active:w.destroy();return
        timer=w.after(30000,guard)
    def guard():
        try:tick()
        except Exception:w.destroy()
    def cancel(e):
        if e.widget is w and timer is not None:w.after_cancel(timer)
    timer=None;active=set(vault.active_self_ids())
    group.bind('<<ComboboxSelected>>',refresh)
    app.on_open(table,open_item)
    for title,fn in [('Open selected',open_item),('Refresh',refresh),('Close',w.destroy)]:
        ttk.Button(bar,text=title,command=fn,style='Primary.TButton' if fn is open_item else 'TButton').pack(side='right' if title=='Close' else 'left',padx=4)
    w.bind('<Destroy>',cancel,add='+')
    refresh();guard()
    if w.winfo_exists():w.grab_set();app.w.wait_window(w)
