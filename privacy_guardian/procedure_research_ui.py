"""Desktop dialog for public procedure research, separate from the identity vault."""
import tkinter as tk
from tkinter import ttk,messagebox,filedialog
from .desktop_layout import Choice,words
from .error_help import because
from .procedure_research import Research,SCOPES,REQUIREMENTS,OUTCOMES

def show(parent,root,registry,broker_id):
    research=Research(root,registry);broker=research.broker(broker_id)
    dialog=tk.Toplevel(parent);dialog.title('Public procedure research — '+broker.domain);dialog.geometry('760x690')
    ttk.Label(dialog,text='Research only — '+broker.domain,font=('Segoe UI',14,'bold')).pack(anchor='w',padx=12,pady=8)
    ttk.Label(dialog,text='Inspect the official public policy and form in your browser. Do not enter personal values, listing URLs, tokens or screenshots here. Record field categories only. Nothing enables submission or verifies removal.',wraplength=710).pack(anchor='w',padx=12)
    bar=ttk.Frame(dialog);bar.pack(fill='x',padx=12,pady=8)
    def visit(kind):
        if messagebox.askyesno('Research','Open the fixed public research destination? No profile information is added to the URL.',parent=dialog):
            try:research.visit(broker_id,kind,confirmed=True)
            except Exception as e:messagebox.showerror('Research',because(e,'Visit blocked or candidate unavailable.'),parent=dialog)
    ttk.Button(bar,text='Open broker homepage',command=lambda:visit('homepage')).pack(side='left',padx=3)
    ttk.Button(bar,text='Open curated candidate',command=lambda:visit('candidate')).pack(side='left',padx=3)
    previous=research.history(broker_id);latest=previous[0] if previous else {}
    values={}
    for key,label in (('policy','Public policy URL'),('form','Public form URL')):
        ttk.Label(dialog,text=label).pack(anchor='w',padx=12)
        values[key]=tk.StringVar(value=latest.get(key,''))
        ttk.Entry(dialog,textvariable=values[key],width=85).pack(fill='x',padx=12,pady=3)
    for key,options in (('scope',SCOPES),('outcome',OUTCOMES)):
        ttk.Label(dialog,text=key.title()).pack(anchor='w',padx=12)
        values[key]=tk.StringVar(value=latest.get(key,'other_or_unclear' if key=='scope' else 'blocked'))
        Choice(dialog,values[key],options).pack(fill='x',padx=12,pady=3)
    ttk.Label(dialog,text='Required categories observed (no values)').pack(anchor='w',padx=12,pady=4)
    grid=ttk.Frame(dialog);grid.pack(fill='x',padx=12)
    fields={}
    for n,key in enumerate(REQUIREMENTS):
        fields[key]=tk.BooleanVar(value=key in latest.get('requirements',[]))
        ttk.Checkbutton(grid,text=words(key),variable=fields[key]).grid(row=n//3,column=n%3,sticky='w',padx=4)
    summary=tk.StringVar()
    def refresh():
        rows=research.history(broker_id)
        lines=[' | '.join((r['reviewed'],words(r['outcome']),words(r['scope']),words(r['review_status']))) for r in rows[:5]]
        if len(rows)>1:
            changed=[k for k in ('policy','form','scope','requirements','outcome') if rows[0][k]!=rows[1][k]]
            lines.insert(0,'Latest changes: '+(', '.join(changed) if changed else 'date only'))
        summary.set('\n'.join(lines) or 'No observations recorded.')
    def save():
        if not messagebox.askyesno('Attestation','Confirm this is actual public procedure research and URLs contain no personal values. No automatic request will be enabled.',parent=dialog):return
        try:
            research.record(broker_id,**{k:v.get() for k,v in values.items()},requirements=[k for k,v in fields.items() if v.get()],attested=True)
            refresh()
        except Exception:messagebox.showerror('Research','Record rejected. Use public same-domain HTTPS URLs without identifiers and select actual scope.',parent=dialog)
    def export():
        if not messagebox.askyesno('Export','Export structured public procedure research only? Inspect the output before sharing.',parent=dialog):return
        path=filedialog.asksaveasfilename(parent=dialog,defaultextension='.json',filetypes=[('JSON','*.json')])
        if path:
            try:research.export(broker_id,path,confirmed=True)
            except Exception:messagebox.showerror('Export','Export unavailable or file already exists.',parent=dialog)
    buttons=ttk.Frame(dialog);buttons.pack(fill='x',padx=12,pady=10)
    ttk.Button(buttons,text='Record observed procedure',command=save).pack(side='left',padx=3)
    ttk.Button(buttons,text='Export public research',command=export).pack(side='left',padx=3)
    ttk.Button(buttons,text='Close',command=dialog.destroy).pack(side='right',padx=3)
    ttk.Label(dialog,textvariable=summary,wraplength=710).pack(anchor='w',padx=12,pady=8)
    refresh();dialog.transient(parent);dialog.grab_set();parent.wait_window(dialog)
