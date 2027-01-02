"""Windows for restoring a backup and for saying what was emailed after it. See docs/restore-backup.md."""
import tkinter as tk
from tkinter import filedialog,messagebox,simpledialog,ttk

from . import restore_backup,waiting
from .desktop_layout import Table,hide_when_full,when

TITLE='Restore a backup'

def run(window,root):
    """Choose, check and restore one backup. True once it is in use; the caller then closes the app."""
    from .scheduled_backup import config
    if not messagebox.askyesno(TITLE,'Put a backup back into use?\n\nYour current data is copied to a spare folder first and nothing is deleted. Afterwards everything stays paused until you '
            'say which emails were sent after the backup, so no company is emailed twice.\n\nClose any other Centurion window first. Choose the backup folder next.',parent=window):return False
    try:start=(config(root) or {}).get('destination')
    except Exception:start=None
    folder=filedialog.askdirectory(parent=window,title='Choose the backup folder',**({'initialdir':start} if start else {}))
    if not folder:return False
    try:
        backup=restore_backup.find(folder)
        secret=simpledialog.askstring(TITLE,'Passphrase for the backup named '+backup.name,show='*',parent=window)
        if not secret:return False
        result=waiting.run(window,'Checking the backup, copying your current data and restoring.',lambda:restore_backup.restore(root,backup,secret,confirmed=True))
    except restore_backup.NotRestored as e:
        messagebox.showerror(TITLE,str(e),parent=window);return False
    except Exception:
        messagebox.showerror(TITLE,'The backup could not be restored. Check that the folder can be opened and try again.',parent=window);return False
    messagebox.showinfo(TITLE,'The backup from '+when(result['created'])+' is in use again.'+('' if result['history'] else ' It was made without your request history, so the history on this PC was kept if there was any.')+
        '\n\nWhat was here before is in:\n'+result['kept']+'\n\nCenturion closes now. Open it again and click Resume: it asks what you emailed after the backup, then you connect Gmail again.',parent=window)
    return True

def confirm_sent(app,vault):
    """Ask which emails went out after the backup. True once recorded, so external actions may be resumed."""
    data=restore_backup.review(app.core.root)
    if data is None:return True
    rows=restore_backup.candidates(app.core,vault)
    made=when(data['created']) if isinstance(data.get('created'),str) else 'an earlier date'
    d=tk.Toplevel(app.w);d.title('After restoring a backup');d.geometry('820x600');d.minsize(640,460);d.transient(app.w)
    frame=ttk.Frame(d,padding=16);frame.pack(fill='both',expand=True)
    ttk.Label(frame,text='Which of these did you email after the backup?',font=('Segoe UI',15,'bold')).pack(anchor='w')
    ttk.Label(frame,text='Your data is from '+made+'. Open the Sent folder of your opt-out Gmail and tick every company emailed after that time, so Centurion does not write to it twice. '
        'Ones your previous data already had on record are ticked for you.',wraplength=770,justify='left').pack(anchor='w',pady=(4,8))
    bar=ttk.Frame(frame);bar.pack(side='bottom',fill='x',pady=(10,0))
    low=ttk.Frame(frame);low.pack(side='bottom',fill='x',pady=(8,0))
    box=ttk.Frame(frame);box.pack(fill='both',expand=True)
    tree=Table(box,'There is no email left that could be sent twice.',columns=('sent','company','kind'),show='headings',selectmode='browse',height=8)
    for name,text,width in (('sent','Sent',80),('company','Company',380),('kind','Email',240)):tree.heading(name,text=text);tree.column(name,width=width,minwidth=60)
    scroll=ttk.Scrollbar(box,orient='vertical',command=tree.yview);tree.pack(side='left',fill='both',expand=True);hide_when_full(tree,scroll)
    ticked=set()
    for n,row in enumerate(rows):
        if row['known']:ticked.add(str(n))
        tree.insert('','end',iid=str(n),values=('✓' if row['known'] else '',app.company_name(row['procedure']),'First request' if row['kind']=='first' else 'Follow-up'))
    checked=tk.BooleanVar(d);note=tk.StringVar(d);done=[]
    def count():note.set(str(len(ticked))+' ticked.')
    def toggle(_event=None):
        item=tree.focus() or (tree.selection() or ('',))[0]
        if not item:return
        ticked.symmetric_difference_update((item,));tree.set(item,'sent','✓' if item in ticked else '');count()
    def click(event):
        if tree.identify_column(event.x)=='#1' and tree.identify_row(event.y):tree.focus(tree.identify_row(event.y));toggle()
    tree.bind('<ButtonRelease-1>',click,add='+');tree.bind('<space>',toggle)
    ttk.Button(low,text='Tick or untick',command=toggle).pack(side='left')
    ttk.Label(low,textvariable=note).pack(side='left',padx=10)
    ttk.Checkbutton(frame,text='I looked in the Sent folder, and every email sent after the backup is ticked',variable=checked,command=lambda:save.configure(state='normal' if checked.get() else 'disabled')).pack(side='bottom',anchor='w',pady=(8,0),before=box)
    def finish():
        try:restore_backup.confirm(app.core,vault,[rows[int(i)] for i in sorted(ticked,key=int)],checked=checked.get())
        except Exception:return messagebox.showerror('After restoring a backup','Your records changed while this was open. Close it and click Resume again.',parent=d)
        done.append(True);d.destroy()
    ttk.Label(frame,text='Web forms you sent after the backup: record them on Removal tracker, so you do not send them again.',style='Muted.TLabel',wraplength=770,justify='left').pack(side='bottom',anchor='w',pady=(8,0),before=box)
    save=ttk.Button(bar,text='Save and continue',style='Primary.TButton',command=finish,state='disabled');save.pack(side='right')
    ttk.Button(bar,text='Not now',command=d.destroy).pack(side='right',padx=6)
    d.bind('<Escape>',lambda _:d.destroy());count();d.grab_set();app.w.wait_window(d)
    return bool(done)
