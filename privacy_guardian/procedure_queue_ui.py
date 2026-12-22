"""Local broker research progress and prioritized review worklist."""
import tkinter as tk
from tkinter import ttk,messagebox
from .desktop_layout import words
from .procedure_queue import catalog
from .procedure_research_ui import show as show_research

def show(parent,root,registry):
    dialog=tk.Toplevel(parent);dialog.title('Broker research queue');dialog.geometry('1150x620')
    ttk.Label(dialog,text='Procedure research progress',font=('Segoe UI',16,'bold')).pack(anchor='w',padx=10,pady=8)
    ttk.Label(dialog,text='Public research only. Mapped procedures and operator observations are separate; none of these counts prove deletion.',wraplength=1090).pack(anchor='w',padx=10)
    summary=tk.StringVar();ttk.Label(dialog,textvariable=summary,wraplength=1090).pack(anchor='w',padx=10,pady=8)
    controls=ttk.Frame(dialog);controls.pack(fill='x',padx=10,pady=4)
    selection=tk.StringVar(value='Attention required')
    choices=('Attention required','Scheduled due','Current curated leads','Locally observed','Mapped','All domains')
    ttk.Combobox(controls,textvariable=selection,values=choices,state='readonly',width=24).pack(side='left',padx=4)
    query=tk.StringVar()
    ttk.Entry(controls,textvariable=query,width=24).pack(side='left',padx=4)
    body=ttk.Frame(dialog);body.pack(fill='both',expand=True,padx=10,pady=8)
    columns=(('domain','Domain',210),('mapped','Mapped procedure',205),('research','Local observation',205),('action','Recommended research',260),('due','Review date',120))
    tree=ttk.Treeview(body,columns=[c[0] for c in columns],show='headings',selectmode='browse')
    for key,title,width in columns:tree.heading(key,text=title);tree.column(key,width=width)
    scrollbar=ttk.Scrollbar(body,orient='vertical',command=tree.yview);tree.configure(yscrollcommand=scrollbar.set)
    tree.pack(side='left',fill='both',expand=True);scrollbar.pack(side='right',fill='y')
    def refresh():
        try:result=catalog(root,registry)
        except Exception:messagebox.showerror('Research queue','Local research inventory unavailable.',parent=dialog);return
        c=result['counts'];summary.set(f"{c['unique_domains']} unique domains / {c['directory_entries']} entries  •  {c['mapped_domains']} mapped  •  {c['operator_reviewed_domains']} locally reviewed  •  {c['current_curated_leads']} current leads  •  {c['scheduled_review_due']} scheduled due")
        tree.delete(*tree.get_children())
        mode=selection.get();q=query.get().strip().casefold()
        for row in result['rows']:
            if q not in (row['name']+' '+row['domain']).casefold():continue
            if mode=='Attention required' and not row['needs_attention']:continue
            if mode=='Scheduled due' and not row['scheduled_review_due']:continue
            if mode=='Current curated leads' and not row['current_curated_lead']:continue
            if mode=='Locally observed' and not row['reviewed']:continue
            if mode=='Mapped' and row['mapped_status']=='unmapped':continue
            tree.insert('','end',iid=row['broker_id'],values=(row['domain'],words(row['mapped_status']),words(row['research_status']),words(row['action']),row['next_review'] or '—'))
    def open_selected():
        items=tree.selection()
        if not items:return messagebox.showinfo('Research queue','Select a broker domain.',parent=dialog)
        try:show_research(dialog,root,registry,items[0])
        except Exception:messagebox.showerror('Research queue','Research dialog unavailable.',parent=dialog)
        finally:
            dialog.grab_set()
            refresh()
    ttk.Button(controls,text='Refresh / filter',command=refresh).pack(side='left',padx=4)
    ttk.Button(controls,text='Review selected broker',command=open_selected).pack(side='left',padx=4)
    ttk.Button(controls,text='Close',command=dialog.destroy).pack(side='right',padx=4)
    tree.bind('<Double-1>',lambda _:open_selected())
    refresh();dialog.transient(parent);dialog.grab_set();parent.wait_window(dialog)
