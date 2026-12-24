"""Clear from Google: pages the owner saw as gone, and Google's own tools to drop them from its results.

Centurion opens Google's tool in the owner's browser after a click and copies the old page address. The owner signs in,
pastes and submits. Centurion fills in nothing and cannot see what Google decides.
"""
import tkinter as tk
from datetime import datetime,timezone
from tkinter import messagebox,ttk
from . import by_hand,check_back
from .exposure import active_self
from .removal import stamp

TITLE='Clear from Google'
# Read on Google's help pages December 24, 2026 (docs/google-cleanup.md).
OUTDATED='https://search.google.com/search-console/remove-outdated-content'
ABOUT_YOU='https://myactivity.google.com/results-about-you'
HOW=('A removed page can stay in Google for a while. Click Copy and open Google’s tool, sign in there, paste the address and submit. '
     'If Google asks for words, type one or two that its result still shows but the page no longer has. Then click I asked Google.')
ABOUT=('Results about you is Google’s own watch for your phone, email and home address in its results. You give Google those details, '
       'and it is offered only in some countries to adults. It hides results from Google Search, not from the site itself.')
TODO='To do'

def asked(delivery):
    """When the owner last said they asked Google, by listing."""
    with delivery.connect() as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='google_asks'").fetchone():return {}
        return {r[0]:r[1] for r in db.execute('SELECT exposure_id,max(asked) FROM google_asks GROUP BY exposure_id')}

def rows(core,v,profile):
    """This profile's saved pages last seen as gone, the ones still to do first."""
    active_self(v,profile)
    if not (core.root/'exposures.vault').is_file():return {}
    brokers={b.id:b for b in core.registry.list()};seen=check_back.looks(core.delivery);done=asked(core.delivery);out={}
    for i,data in core.exposure_ledger(v).active_snapshot(v):
        if data['profile_id']!=profile or data['broker_id'] not in brokers:continue
        look=seen.get(i)
        gone=data['state']=='operator_observed_absent' if data['confidence']=='high_confidence' else bool(look and look['result']=='gone')
        if gone:out[i]={'site':brokers[data['broker_id']].name,'url':data['url'],'asked':done.get(i,'')}
    return dict(sorted(out.items(),key=lambda x:(bool(x[1]['asked']),x[1]['site'].casefold())))

def record(core,v,profile,exposure_id,*,attested=False,now=None):
    """Keep the owner's statement that they asked Google. Contacts nobody."""
    if attested is not True or exposure_id not in rows(core,v,profile):raise ValueError('Ask Google first')
    with core.delivery.connect() as db:
        db.execute('CREATE TABLE IF NOT EXISTS google_asks(id INTEGER PRIMARY KEY, exposure_id TEXT NOT NULL, asked TEXT NOT NULL)')
        db.execute('INSERT INTO google_asks(exposure_id,asked) VALUES (?,?)',(exposure_id,stamp(now or datetime.now(timezone.utc))))

def dialog(app,v,profile):
    core=app.core;found={};copied=[None]
    d=tk.Toplevel(app.w);d.title(TITLE);d.geometry('960x520');d.minsize(900,440);d.transient(app.w)
    frame=ttk.Frame(d,padding=16);frame.pack(fill='both',expand=True)
    bar=ttk.Frame(frame);bar.pack(side='bottom',fill='x',pady=(8,0))
    note=tk.StringVar(d);detail=tk.StringVar(d)
    ttk.Label(frame,text='Clear removed pages from Google',font=('Segoe UI',15,'bold')).pack(anchor='w')
    ttk.Label(frame,text=HOW,wraplength=880,justify='left').pack(anchor='w',pady=(4,2))
    ttk.Label(frame,textvariable=note,style='Warning.TLabel',wraplength=880).pack(anchor='w',pady=(0,4))
    ttk.Label(bar,textvariable=detail,wraplength=880).pack(anchor='w',pady=(0,6))
    buttons=ttk.Frame(bar);buttons.pack(fill='x')
    tree=app.tree(frame,[('Site',220),('Old page',440),('Google',200)]);tree.configure(height=8)
    tree.say('No removed pages yet. When a page is gone, say so in Check back and it appears here.')
    def button(text,command,side='left'):
        b=ttk.Button(buttons,text=text,command=command);b.pack(side=side,padx=(0,6) if side=='left' else 0);return b
    def refresh(text=''):
        chosen=app.selected(tree);found.clear();found.update(rows(core,v,profile));tree.delete(*tree.get_children())
        for key,r in found.items():
            tree.insert('','end',iid=key,values=(r['site'],r['url'],'You asked '+check_back.day(r['asked']) if r['asked'] else TODO))
        if chosen in found:tree.selection_set(chosen)
        elif found:tree.selection_set(next(iter(found)))
        note.set(text);select()
    def select(_event=None):
        r=found.get(app.selected(tree))
        for b in (tool,sent):b.configure(state='normal' if r else 'disabled')
        detail.set(r['url'] if r else '')
    def allowed():
        if core.is_paused():note.set('External actions are paused. Resume them on Removal plan first.');return False
        try:v.require_external_actions();active_self(v,profile)
        except Exception:note.set('Your profile changed or external actions are blocked. Close this window and open it again.');return False
        return True
    def visit(url,text):
        if not messagebox.askyesno(TITLE,text+'\n\n'+url,parent=d):return False
        import webbrowser
        webbrowser.open(url);return True
    def clear():
        by_hand.clear(d,copied[0]);copied[0]=None
    def open_tool():
        r=found.get(app.selected(tree))
        if not r or not allowed():return
        if not visit(OUTDATED,'Copy this page address and open Google’s tool in your normal browser?\n\n'+r['url']):return
        try:copied[0]=by_hand.copy(d,r['url']);note.set('Address copied. Paste it into Google’s tool with Ctrl+V.')
        except Exception:note.set('The address could not be copied. Type it from the line below.')
    def about():
        if allowed():visit(ABOUT_YOU,ABOUT+'\n\nOpen it in your normal browser?')
    def done():
        key=app.selected(tree);r=found.get(key)
        if not r or not messagebox.askyesno(TITLE,'Did you submit this page from '+r['site']+' in Google’s tool?',parent=d):return
        try:record(core,v,profile,key,attested=True)
        except Exception:return refresh('Not saved. This page changed meanwhile.')
        clear();refresh('Saved. Google says it can take a few days. It shows the answer on the same page.')
    tool=button('Copy and open Google’s tool',open_tool);sent=button('I asked Google',done);button('Results about you',about)
    button('Close',d.destroy,'right')
    d.bind('<Destroy>',lambda e:e.widget is d and clear(),add='+')
    tree.bind('<<TreeviewSelect>>',select);d.bind('<Escape>',lambda _:d.destroy())
    refresh();d.grab_set();d.focus_set()
    return d

def show(app):
    from .first_listing import own_profile
    def run(v):
        profile=own_profile(app,v,TITLE)
        if profile is not None:dialog(app,v,profile)
    app.with_vault(run)
