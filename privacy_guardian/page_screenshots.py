"""Before and after screenshots of a saved listing, kept encrypted on this PC.

The owner takes each picture with Windows and pastes it here. Centurion never captures the screen, visits the page or reads the
picture, so what it shows is the owner's own record. One "before" and one "after" picture is kept for each saved listing.
"""
import base64
import hashlib
import html
import json
import sqlite3
import struct
import tkinter as tk
import zlib
from contextlib import closing,contextmanager
from datetime import datetime,timezone
from pathlib import Path
from tkinter import filedialog,messagebox,ttk
from . import by_hand,check_back,search_browser
from .backup_set import SCREENSHOTS,read_db
from .exposure import active_self
from .local_storage import connect_local,session
from .photo_details import PNG,clean_png
from .removal import stamp
from .rotation import derive
from .vault import _open,_seal

TITLE='Screenshots'
KINDS=('before','after')
LABELS={'before':'Before','after':'After'}
MAX_IMAGE=12*1024*1024
MAX_TOTAL=200*1024*1024   # A backup refuses any member over 256 MB.
MAX_PIXELS=40_000_000
CF_DIB=8
CHECK=b'pg-screenshots-keycheck-v1'
HOW=('Keep a picture of your listing before it is removed, and another once it is gone. Open the page, press Windows+Shift+S and drag over '
     'the part that matters, with the address bar if you can. Then come back here and paste it.')
PRIVATE=('Pictures saved here are encrypted. Windows may keep its own copy in Pictures\\Screenshots, which is not encrypted. '
         'Delete that one if you do not want it.')
HELPFUL='Choose a saved PNG file instead if pasting does not work.'

class TooBig(ValueError):pass
class Full(ValueError):pass

def _key(key):return derive(key,b'pg-screenshots-data-v1')
def _aad(part,exposure_id,kind):return ':'.join(('pg-screenshot-v1',part,exposure_id,kind)).encode('ascii')

def size(png):
    """Width and height of a PNG, refusing anything too large to show."""
    if png[:8]!=PNG or png[12:16]!=b'IHDR' or len(png)<33:raise ValueError('Not a PNG picture')
    w,h=struct.unpack_from('>II',png,16)
    if not w or not h:raise ValueError('Empty picture')
    if w*h>MAX_PIXELS or len(png)>MAX_IMAGE:raise TooBig('Picture too large')
    return w,h

def _chunk(kind,body):return struct.pack('>I',len(body))+kind+body+struct.pack('>I',zlib.crc32(kind+body))

def dib_png(raw):
    """A copied Windows bitmap (24 or 32 bit) as a PNG. Transparency is dropped, as Windows leaves it undefined."""
    if len(raw)<40:raise ValueError('Unsupported picture')
    head,w,h,planes,bits,packing=struct.unpack_from('<IiiHHI',raw)
    flip=h>0;h=abs(h)
    if head<40 or head>len(raw) or w<=0 or not h or planes!=1 or bits not in (24,32) or packing not in (0,3) or packing==3 and bits!=32:
        raise ValueError('Unsupported picture')
    if w*h>MAX_PIXELS:raise TooBig('Picture too large')
    at=head
    if packing==3:
        # The colour masks sit after a plain header and inside a longer one. Only the usual order is read.
        if len(raw)<52 or struct.unpack_from('<III',raw,40)!=(0xff0000,0xff00,0xff):raise ValueError('Unsupported picture')
        if head==40:at+=12
    step=bits//8;stride=(w*bits+31)//32*4
    if at+stride*h>len(raw):raise ValueError('Damaged picture')
    lines=bytearray((w*3+1)*h)
    for y in range(h):
        start=at+stride*(h-1-y if flip else y);row=raw[start:start+w*step];to=y*(w*3+1)+1
        for channel in range(3):lines[to+channel:to+w*3:3]=row[2-channel::step]
    return PNG+_chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,8,2,0,0,0))+_chunk(b'IDAT',zlib.compress(bytes(lines),6))+_chunk(b'IEND',b'')

def copied():
    """(PNG, marker for by_hand.clear) of the picture on the clipboard, or (None, None)."""
    raw=search_browser.clipboard_data(CF_DIB,MAX_PIXELS*4+1024)
    return (dib_png(raw),search_browser.clipboard_number()) if raw else (None,None)

class Screenshots:
    """Encrypted pictures in their own file. Only the listing's random id and before/after are readable without the key."""
    def __init__(self,root,vault):
        root=Path(root)
        if root.resolve()!=vault.path.parent.resolve():raise ValueError('Data directory mismatch')
        self.path=root/SCREENSHOTS;self.key=_key(vault.key)
    @contextmanager
    def _db(self):
        with session(self.path) as db:
            if db.execute("SELECT 1 FROM sqlite_master WHERE name='shot_meta'").fetchone() is None:
                db.execute('BEGIN IMMEDIATE')
                db.execute('CREATE TABLE shot_meta(name TEXT PRIMARY KEY, value BLOB NOT NULL)')
                db.execute('CREATE TABLE shots(exposure_id TEXT NOT NULL, kind TEXT NOT NULL, details BLOB NOT NULL, image BLOB NOT NULL, PRIMARY KEY(exposure_id,kind))')
                db.execute("INSERT INTO shot_meta VALUES ('keycheck',?)",(_seal(self.key,b'ready',CHECK),))
            _check_key(db,self.key)
            yield db
    def list(self):
        """{(listing id, kind): details} without opening the pictures. Creates nothing."""
        if not self.path.exists():return {}
        with self._db() as db:
            return {(i,k):json.loads(_open(self.key,blob,_aad('details',i,k))) for i,k,blob in db.execute('SELECT exposure_id,kind,details FROM shots')}
    def image(self,exposure_id,kind):
        if not self.path.exists():raise KeyError(kind)
        with self._db() as db:row=db.execute('SELECT details,image FROM shots WHERE exposure_id=? AND kind=?',(exposure_id,kind)).fetchone()
        if row is None:raise KeyError(kind)
        return _read(self.key,exposure_id,kind,*row)[1]
    def save(self,exposure_id,kind,url,png,*,replace=False,now=None):
        if kind not in KINDS:raise ValueError('Unknown picture')
        w,h=size(png);png=clean_png(png)
        details={'at':stamp(now or datetime.now(timezone.utc)),'url':url,'sha256':hashlib.sha256(png).hexdigest(),'width':w,'height':h}
        with self._db() as db:
            if not db.in_transaction:db.execute('BEGIN IMMEDIATE')
            if replace:db.execute('DELETE FROM shots WHERE exposure_id=? AND kind=?',(exposure_id,kind))
            elif db.execute('SELECT 1 FROM shots WHERE exposure_id=? AND kind=?',(exposure_id,kind)).fetchone():raise ValueError('Already saved')
            if db.execute('SELECT coalesce(sum(length(image)),0) FROM shots').fetchone()[0]+len(png)>MAX_TOTAL:raise Full('Screenshot storage is full')
            db.execute('INSERT INTO shots VALUES (?,?,?,?)',(exposure_id,kind,_seal(self.key,json.dumps(details).encode(),_aad('details',exposure_id,kind)),
                                                           _seal(self.key,png,_aad('image',exposure_id,kind))))
        return details
    def delete(self,exposure_id,kind):
        if not self.path.exists():return False
        with self._db() as db:return db.execute('DELETE FROM shots WHERE exposure_id=? AND kind=?',(exposure_id,kind)).rowcount==1

def _check_key(db,key):
    row=db.execute("SELECT value FROM shot_meta WHERE name='keycheck'").fetchone()
    if row is None or _open(key,row[0],CHECK)!=b'ready':raise ValueError('Screenshot key mismatch')

def _read(key,i,kind,details,image):
    found=json.loads(_open(key,details,_aad('details',i,kind)));png=_open(key,image,_aad('image',i,kind))
    if hashlib.sha256(png).hexdigest()!=found['sha256']:raise ValueError('Screenshot changed')
    return found,png

def _tables(db):
    if {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}!={'shot_meta','shots'}:raise ValueError('Unexpected screenshot schema')

def contents(path,key):
    """Authenticate every picture with the vault key and return {(listing id, kind): details}. Read-only."""
    key=_key(key)
    with closing(read_db(path)) as db:
        if db.execute('PRAGMA quick_check').fetchall()!=[('ok',)]:raise ValueError('Database integrity check failed')
        _tables(db);_check_key(db,key)
        return {(i,k):_read(key,i,k,details,image)[0] for i,k,details,image in db.execute('SELECT exposure_id,kind,details,image FROM shots')}

def rekey(path,old,new):
    """Seal a staged copy with a new vault key. Never used on the active file."""
    old,new=_key(old),_key(new)
    with closing(connect_local(path)) as db,db:
        db.execute('BEGIN IMMEDIATE');_tables(db);_check_key(db,old)
        keys=db.execute('SELECT exposure_id,kind FROM shots').fetchall()
        for i,k in keys:
            row=db.execute('SELECT details,image FROM shots WHERE exposure_id=? AND kind=?',(i,k)).fetchone();_read(old,i,k,*row)
            sealed=[_seal(new,_open(old,blob,_aad(part,i,k)),_aad(part,i,k)) for part,blob in zip(('details','image'),row)]
            db.execute('UPDATE shots SET details=?,image=? WHERE exposure_id=? AND kind=?',(*sealed,i,k))
        db.execute("UPDATE shot_meta SET value=? WHERE name='keycheck'",(_seal(new,b'ready',CHECK),))
    return len(keys)

def rows(core,v,profile):
    """This profile's saved listings with the pictures kept for each, the ones still missing a picture first."""
    active_self(v,profile)
    if not (core.root/'exposures.vault').is_file():return {}
    brokers={b.id:b for b in core.registry.list()};looks=check_back.looks(core.delivery);shots=Screenshots(core.root,v).list();out={}
    for i,data in core.exposure_ledger(v).active_snapshot(v):
        if data['profile_id']!=profile or data['broker_id'] not in brokers:continue
        if data['confidence']=='high_confidence':page=check_back.LISTING.get(data['state'],check_back.STILL)
        else:page=check_back.SEEN[looks[i]['result']] if i in looks else check_back.NOT_LOOKED
        row={'site':brokers[data['broker_id']].name,'url':data['url'],'page':page,**{k:shots.get((i,k)) for k in KINDS}}
        gone=page==check_back.GONE
        row['next']=('Paste an after picture' if gone and not row['after'] else 'Both saved' if row['before'] and row['after'] else
                     'Paste a before picture' if not row['before'] and not gone else 'Paste an after picture once it is gone' if not row['after'] else 'No before picture')
        out[i]=row
    order={'Paste an after picture':0,'Paste a before picture':1,'Paste an after picture once it is gone':2}
    return dict(sorted(out.items(),key=lambda x:(order.get(x[1]['next'],3),x[1]['site'].casefold(),x[1]['url'])))

def add(core,v,profile,exposure_id,kind,png,*,replace=False,now=None):
    """Save one picture for a listing of this profile. Contacts nobody and records nothing about whether the page is gone."""
    row=rows(core,v,profile).get(exposure_id)
    if row is None:raise ValueError('Listing changed')
    return Screenshots(core.root,v).save(exposure_id,kind,row['url'],png,replace=replace,now=now)

def _local(at):return datetime.fromisoformat(at).astimezone().strftime('%Y-%m-%d %H:%M')

def page(row,images):
    """One web page with both pictures, to print or send. No scripts and nothing loaded from elsewhere."""
    e=html.escape;parts=[]
    for kind in KINDS:
        shot=row[kind]
        if shot:parts.append(f'<section><h2>{LABELS[kind]}</h2><p>Saved {e(_local(shot["at"]))} (UTC {e(shot["at"])})</p>'
                             f'<img alt="{LABELS[kind]} screenshot" src="data:image/png;base64,{base64.b64encode(images[kind]).decode()}"><p class="s">SHA-256 {e(shot["sha256"])}</p></section>')
        else:parts.append(f'<section><h2>{LABELS[kind]}</h2><p>No picture saved.</p></section>')
    return ('<!doctype html><html lang="en"><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; img-src data:; style-src \'unsafe-inline\'">'
            f'<title>Before and after: {e(row["site"])}</title><style>body{{font:16px "Segoe UI",sans-serif;margin:24px;color:#111;background:#fff}}img{{max-width:100%;border:1px solid #999}}'
            'section{margin:24px 0}.s{font-size:12px;overflow-wrap:anywhere}</style>'
            f'<h1>{e(row["site"])}</h1><p class="s">{e(row["url"])}</p>'+''.join(parts)+
            '<p>These pictures were taken and saved by the person they are about. The times are when each was saved on their PC. They show what the page looked like, '
            'not what the company still holds.</p></html>')

def dialog(app,v,profile,*,start=None):
    core=app.core;store=Screenshots(core.root,v);found={};shown={}
    d=tk.Toplevel(app.w);d.title(TITLE);d.geometry('1000x720');d.minsize(900,620);d.transient(app.w)
    frame=ttk.Frame(d,padding=16);frame.pack(fill='both',expand=True)
    bar=ttk.Frame(frame);bar.pack(side='bottom',fill='x',pady=(8,0))
    note=tk.StringVar(d);detail=tk.StringVar(d)
    ttk.Label(frame,text='Before and after screenshots',font=('Segoe UI',15,'bold')).pack(anchor='w')
    ttk.Label(frame,text=HOW,wraplength=920,justify='left').pack(anchor='w',pady=(4,2))
    ttk.Label(frame,text=PRIVATE,style='Muted.TLabel',wraplength=920,justify='left').pack(anchor='w')
    ttk.Label(frame,textvariable=note,style='Warning.TLabel',wraplength=920).pack(anchor='w',pady=(2,4))
    tree=app.tree(frame,[('Site',210),('Page',120),('Before',130),('After',130),('What to do',300)]);tree.configure(height=6)
    tree.say('No saved listings yet. Click Search for me or Add a listing first.')
    ttk.Label(frame,textvariable=detail,wraplength=920).pack(anchor='w',pady=(6,4))
    sides=ttk.Frame(frame);sides.pack(fill='both',expand=True);view={};use={}
    for n,kind in enumerate(KINDS):
        sides.columnconfigure(n,weight=1,uniform='side')
        box=ttk.Frame(sides);box.grid(row=0,column=n,sticky='nsew',padx=(0,8) if n==0 else (8,0))
        line=ttk.Frame(box);line.pack(fill='x')
        ttk.Label(line,text=LABELS[kind],font=('Segoe UI',11,'bold')).pack(side='left',padx=(0,8))
        paste=ttk.Button(line,text='Paste '+kind,command=lambda k=kind:paste_shot(k));paste.pack(side='left',padx=(0,6))
        pick=ttk.Button(line,text='Choose file',command=lambda k=kind:choose(k));pick.pack(side='left',padx=(0,6))
        drop=ttk.Button(line,text='Delete',command=lambda k=kind:remove(k));drop.pack(side='left')
        view[kind]=ttk.Label(box);view[kind].pack(anchor='w',pady=(6,0));use[kind]=(paste,pick,drop)
    def refresh(text=''):
        chosen=app.selected(tree) or start;found.clear();found.update(rows(core,v,profile));tree.delete(*tree.get_children())
        for i,r in found.items():
            tree.insert('','end',iid=i,values=(r['site'],r['page'],*(check_back.day(r[k]['at']) if r[k] else '—' for k in KINDS),r['next']))
        if chosen not in found:chosen=next(iter(found),None)
        if chosen:tree.selection_set(chosen);tree.see(chosen)
        note.set(text);select()
    def current():
        i=app.selected(tree);return i,found.get(i)
    def select(_event=None):
        i,r=current();detail.set(r['url'] if r else '')
        visit.configure(state='normal' if r else 'disabled');export.configure(state='normal' if r and (r['before'] or r['after']) else 'disabled')
        for kind in KINDS:
            paste,pick,drop=use[kind]
            for b in (paste,pick):b.configure(state='normal' if r else 'disabled')
            drop.configure(state='normal' if r and r[kind] else 'disabled')
            shown.pop(kind,None)
            if not r or not r[kind]:view[kind].configure(image='',text='No picture yet.' if r else '');continue
            try:
                whole=tk.PhotoImage(master=d,data=store.image(i,kind));by=max(1,-(-whole.width()//440),-(-whole.height()//230))
                shown[kind]=whole.subsample(by) if by>1 else whole
                view[kind].configure(image=shown[kind],text='')
            except Exception:view[kind].configure(image='',text='This picture could not be opened.')
    def keep(kind,png):
        """Save for the selected listing. Returns True when stored."""
        i,r=current()
        if not r:return False
        if r[kind] and not messagebox.askyesno(TITLE,f'Replace the {kind} picture of {r["site"]} saved {check_back.day(r[kind]["at"])}? The old one is deleted.',parent=d):return False
        try:add(core,v,profile,i,kind,png,replace=bool(r[kind]))
        except TooBig:note.set('That picture is too large. Select a smaller part of the page.');return False
        except Full:note.set('Screenshot storage is full (200 MB). Save a copy of older pictures, then delete them here.');return False
        except Exception:refresh('Not saved. Open this window again and retry.');return False
        refresh(f'{LABELS[kind]} picture saved for {r["site"]}. Check below that it is the right one.');return True
    def paste_shot(kind):
        try:png,marker=copied()
        except TooBig:return note.set('That picture is too large. Select a smaller part of the page.')
        except OSError:return note.set('Another program is using the clipboard. Try again in a moment.')
        except ValueError:return note.set('That picture cannot be read. '+HELPFUL)
        if png is None:return note.set('There is no picture to paste. Press Windows+Shift+S and select part of the page first.')
        if keep(kind,png):
            try:by_hand.clear(d,marker)
            except Exception:pass
    def choose(kind):
        name=filedialog.askopenfilename(parent=d,title='Choose a screenshot',filetypes=[('PNG pictures','*.png')])
        if not name:return
        try:
            with open(name,'rb') as f:png=f.read(MAX_IMAGE+1)
            size(png)
        except TooBig:return note.set('That picture is too large. Select a smaller part of the page.')
        except (OSError,ValueError):return note.set('That file is not a PNG picture.')
        keep(kind,png)
    def remove(kind):
        i,r=current()
        if not r or not r[kind] or not messagebox.askyesno(TITLE,f'Delete the {kind} picture of {r["site"]}? It cannot be brought back, except from a backup.',parent=d):return
        try:store.delete(i,kind)
        except Exception:return refresh('Not deleted. Open this window again and retry.')
        refresh('Picture deleted.')
    def open_page():
        i,r=current()
        if not r:return
        if core.is_paused():return note.set('External actions are paused. Resume them on Removal plan first.')
        if not messagebox.askyesno(TITLE,'Open your saved page in your normal browser? The site can see the visit.\n\n'+r['url'],parent=d):return
        from .listing_verification import open_original
        try:open_original(core.root,v,core.registry,core.delivery,i,confirmed=True)
        except Exception:return note.set('The page was not opened. Try again.')
        note.set('Press Windows+Shift+S on the page, drag over the part that matters, then come back and paste it.')
    def save_copy():
        i,r=current()
        if not r or not messagebox.askyesno(TITLE,'Save both pictures as one web page you can print or send? The copy is not encrypted and shows your details to anyone who opens it.',parent=d):return
        name=filedialog.asksaveasfilename(parent=d,title='Save before and after',defaultextension='.html',initialfile='before-and-after.html',filetypes=[('Web page','*.html')])
        if not name:return
        try:Path(name).write_text(page(r,{k:store.image(i,k) for k in KINDS if r[k]}),encoding='utf-8')
        except Exception:return note.set('The copy was not saved. Try another folder.')
        note.set('Copy saved. Delete it when you no longer need it.')
    def back():d.destroy();check_back.dialog(app,v,profile)
    visit=ttk.Button(bar,text='Open page',command=open_page);visit.pack(side='left',padx=(0,6))
    export=ttk.Button(bar,text='Save a copy',command=save_copy);export.pack(side='left',padx=(0,6))
    ttk.Button(bar,text='Check back',command=back).pack(side='left')
    ttk.Button(bar,text='Close',command=d.destroy).pack(side='right')
    tree.bind('<<TreeviewSelect>>',select);d.bind('<Escape>',lambda _:d.destroy())
    refresh();d.grab_set();d.focus_set()
    return d

def show(app):
    from .first_listing import own_profile
    def run(v):
        profile=own_profile(app,v,TITLE)
        if profile is not None:dialog(app,v,profile)
    app.with_vault(run)
