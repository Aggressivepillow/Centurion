"""Read username-check results from Sherlock, Maigret, SpiderFoot or WhatsMyName into Account cleanup.

Results come from a CSV file or from account_tools, which runs the programs in a separate Linux environment. Both are untrusted: only
website names are kept, nothing is saved until the owner ticks an account as theirs, and no username is stored here.
"""
import csv
import io
import re
from pathlib import Path
from urllib.parse import urlsplit
from .account_cleanup import MAX_BATCH,add_batch,host_target,preview_batch,snapshot

MAX_BYTES=4*1024*1024
MAX_ROWS=20000
MAX_SITES=1000
SPIDERFOOT={'account_external_owned','account on external site'}

def _address(row):
    """The account page in one row, or None when the tool did not report an account there."""
    text=lambda k:row[k].strip() if isinstance(row.get(k),str) else ''
    if 'url_user' in row:return text('url_user') if text('exists').casefold() in ('claimed','found','true') else None
    if 'module' in row and 'data' in row:
        if text('type').casefold() not in SPIDERFOOT:return None
        found=re.search(r'https?://\S+',text('data'));return found[0] if found else ''
    if 'link' in row:return text('link')
    raise ValueError('Unknown columns')

def load(path):
    """Returns {'sites': [{'host','url'}], 'skipped': n}, one row per website. Saves nothing."""
    with Path(path).open('rb') as f:raw=f.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:raise ValueError('File too large')
    accounts=[]
    for n,row in enumerate(csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))):
        if n>=MAX_ROWS:raise ValueError('Too many rows')
        url=_address({k.strip().casefold():v for k,v in row.items() if isinstance(k,str)})
        if url is not None:accounts.append({'url':url})
    return sites(accounts)

def sites(accounts,names=()):
    """One row per website from [{'url', optional 'tools'}], leaving out unusable addresses. A subdomain that is one of `names` is dropped."""
    own={n.casefold() for n in names}
    found={};skipped=0
    for row in accounts:
        url=row['url']
        try:
            p=urlsplit(url)
            if p.scheme not in ('http','https') or p.username or p.password or len(url)>2048 or '\\' in url or any(ord(c)<33 or ord(c)==127 for c in url):raise ValueError('Invalid address')
            host=(p.hostname or '').removeprefix('www.')
            for n in sorted(own,key=len,reverse=True):
                if host.startswith(n+'.') and '.' in host[len(n)+1:]:host=host[len(n)+1:];break
            host=urlsplit(host_target(host)).hostname
        except ValueError:skipped+=1;continue
        first=found.setdefault(host,{'host':host,'url':url})
        if row.get('tools'):first['tools']=sorted({*first.get('tools',()),*row['tools']})
        if len(found)>MAX_SITES:raise ValueError('Too many websites')
    return {'sites':[r for _,r in sorted(found.items())],'skipped':skipped}

def dialog(app,v,profile,parent,done):
    from tkinter import filedialog,messagebox
    path=filedialog.askopenfilename(parent=parent,title='Open username results',filetypes=[('CSV files','*.csv')])
    if not path:return
    try:result=load(path)
    except (ValueError,OSError,csv.Error):
        return messagebox.showinfo('Import accounts','That file could not be read. Export a CSV from Sherlock, Maigret, SpiderFoot or WhatsMyName.',parent=parent)
    if not result['sites']:return messagebox.showinfo('Import accounts','The file lists no accounts.',parent=parent)
    review(app,v,profile,parent,done,result,from_file=True)

def review(app,v,profile,parent,done,result,*,from_file=False,note=''):
    """The owner ticks their own accounts from sites() rows. Nothing is saved before Add ticked."""
    import tkinter as tk
    from tkinter import messagebox,ttk
    from .account_links import find,open_page
    try:tracked={r['host'] for r in snapshot(app.core.root,v,profile)['rows']}
    except Exception:tracked=set()
    ticked=set();rows={r['host']:r for r in result['sites']}
    d=tk.Toplevel(parent);d.title('Import accounts');d.geometry('980x620');d.minsize(820,540);d.transient(parent)
    frame=ttk.Frame(d,padding=16);frame.pack(fill='both',expand=True)
    bar=ttk.Frame(frame);bar.pack(side='bottom',fill='x',pady=(8,0))
    ttk.Label(frame,text='Which accounts are yours?',font=('Segoe UI',15,'bold')).pack(anchor='w')
    ttk.Label(frame,text='These tools often list accounts that belong to someone else or do not exist. Open each one, tick only your own and add them '
              'to Account cleanup. Only the website name is saved, and nothing is closed.',wraplength=900).pack(anchor='w',pady=6)
    tree=app.tree(frame,[('Mine',100),('Website',190),('Found by',150),('How to delete',170),('Account page',320)])
    message=tk.StringVar(d,value=f"{len(rows)} websites."+(f" {result['skipped']} rows were skipped because the address is not usable." if result['skipped'] else '')+(' '+note if note else ''))
    ttk.Label(frame,textvariable=message,style='Warning.TLabel',wraplength=840).pack(anchor='w',pady=6)
    for host,row in rows.items():tree.insert('','end',iid=host,values=('Tracked' if host in tracked else '',host,', '.join(row.get('tools',())),(find(host) or {}).get('effort',''),row['url']))
    def visit():
        host=app.selected(tree)
        if not host:return
        if app.core.is_paused():return message.set('External actions are paused. Use Resume external actions on Removal plan first.')
        if messagebox.askyesno('Import accounts','Open this page in your normal browser? The site may record your visit.\n\n'+rows[host]['url'],parent=d):
            import webbrowser
            webbrowser.open(rows[host]['url'])
    def toggle(_event=None):
        host=app.selected(tree)
        if not host:return
        if host in tracked:return message.set('Account cleanup already tracks '+host+'.')
        if host not in ticked and len(ticked)>=MAX_BATCH:return message.set(f'Add these {MAX_BATCH} first, then import the file again for more.')
        ticked.symmetric_difference_update({host});tree.set(host,'Mine','✓' if host in ticked else '')
        save.configure(state='normal' if ticked else 'disabled',text=f'Add ticked ({len(ticked)})' if ticked else 'Add ticked')
    def add():
        hosts=sorted(ticked)
        if not messagebox.askyesno('Import accounts',f'Add {len(hosts)} website(s) to Account cleanup?\n\nConfirm that these are your own accounts and that you know closing one later can affect sign-ins, purchases and saved files. Nothing is closed now.',parent=d):return
        try:created=add_batch(app.core.root,v,profile,hosts,preview_batch(app.core.root,v,profile,hosts),confirmed=True,consequences_reviewed=True)
        except Exception:return message.set('Not added. Close this window and try again.')
        d.destroy();done()
        messagebox.showinfo('Import accounts',f"{created['created']} added, {created['existing']} already tracked."+(' Delete the results file when you are done, because it lists your usernames.' if from_file else ' Select one in Account cleanup and click Open deletion page to delete it.'),parent=parent)
    ttk.Button(bar,text='Open page',command=visit).pack(side='left',padx=4)
    def delete():
        host=app.selected(tree)
        if host:message.set(open_page(app,host,d) or message.get())
    ttk.Button(bar,text='Open deletion page',command=delete).pack(side='left',padx=4)
    ttk.Button(bar,text='Tick or untick',command=toggle).pack(side='left',padx=4)
    save=ttk.Button(bar,text='Add ticked',state='disabled',command=add,style='Primary.TButton');save.pack(side='left',padx=4)
    ttk.Button(bar,text='Close',command=d.destroy).pack(side='right',padx=4);bar.lift()
    def back(event):
        if event.widget is d and parent.winfo_exists():parent.grab_set()
    d.bind('<Destroy>',back,add='+');d.bind('<Escape>',lambda _:d.destroy());tree.bind('<space>',toggle)
    d.grab_set();tree.focus_set()
