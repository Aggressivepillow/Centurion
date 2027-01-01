"""Find and remove hidden details in JPEG and PNG photos. Offline, standard library only.

The original file is never changed. A cleaned copy keeps the picture data, colour profile and rotation, and drops everything
else. It does not hide what the picture itself shows.
"""
import struct
import zlib
from pathlib import Path

MAX_BYTES=100*1024*1024
PNG=b'\x89PNG\r\n\x1a\n'
PNG_KEEP={b'IHDR',b'PLTE',b'IDAT',b'IEND',b'tRNS',b'gAMA',b'cHRM',b'sRGB',b'iCCP',b'cICP',b'sBIT',b'pHYs',b'bKGD',b'acTL',b'fcTL',b'fdAT'}
TAGS={0x10f:'Camera make',0x110:'Camera model',0x131:'Software',0x132:'Date changed',0x13b:'Artist',0x8298:'Copyright',0x9003:'Date taken',
      0xa430:'Camera owner',0xa431:'Camera serial number',0xa435:'Lens serial number'}
SIZES={1:1,2:1,3:2,4:4,5:8,7:1,9:4,10:8}

def _tiff(data):
    """Best-effort Exif reader. Returns (orientation, {label: text}). Raises ValueError when unreadable."""
    if data[:4] not in (b'II*\0',b'MM\0*'):raise ValueError('Unreadable Exif')
    e='<' if data[:2]==b'II' else '>'
    def ifd(offset):
        if not 8<=offset<=len(data)-2:raise ValueError('Unreadable Exif')
        n=struct.unpack_from(e+'H',data,offset)[0];result={}
        if n>500 or offset+2+12*n>len(data):raise ValueError('Unreadable Exif')
        for k in range(n):
            at=offset+2+12*k;tag,kind,count=struct.unpack_from(e+'HHI',data,at);size=SIZES.get(kind,0)*count
            start=at+8 if size<=4 else struct.unpack_from(e+'I',data,at+8)[0]
            if size and start+size<=len(data):result[tag]=(kind,count,start)
        return result
    def number(entry):
        kind,_,start=entry
        if kind not in (3,4):raise ValueError('Unreadable Exif')
        return struct.unpack_from(e+('H' if kind==3 else 'I'),data,start)[0]
    def text(entry):
        kind,count,start=entry
        raw=data[start:start+min(count,200)].split(b'\0')[0].decode('utf-8','replace') if kind==2 else ''
        return ''.join(c for c in raw if c.isprintable()).strip()
    def degrees(entry,ref):
        kind,count,start=entry
        if kind!=5 or count!=3:return None
        parts=[a/b if b else 0 for a,b in (struct.unpack_from(e+'II',data,start+8*k) for k in range(3))]
        return round((parts[0]+parts[1]/60+parts[2]/3600)*(-1 if ref in ('S','W') else 1),4)
    main=ifd(struct.unpack_from(e+'I',data,4)[0]);found={}
    tags=dict(main)
    if 0x8769 in main:tags.update(ifd(number(main[0x8769])))
    for tag,label in TAGS.items():
        if tag in tags and (value:=text(tags[tag])):found[label]=value
    if 0x8825 in main:
        gps=ifd(number(main[0x8825]))
        if 2 in gps and 4 in gps:
            lat=degrees(gps[2],text(gps[1]) if 1 in gps else '');lon=degrees(gps[4],text(gps[3]) if 3 in gps else '')
            if lat is not None and lon is not None:found['Location']=f'{lat}, {lon}'
        if gps and 'Location' not in found and set(gps)-{0}:found['Location']='Some location details'
    orientation=number(main[0x112]) if 0x112 in main else 1
    return orientation if 1<=orientation<=8 else 1,found

def _exif(data,found):
    try:orientation,values=_tiff(data)
    except (ValueError,struct.error):orientation,values=1,{'Camera details':'Present but unreadable'}
    for k,v in values.items():found.setdefault(k,v)
    return orientation

def _jpeg(raw):
    kept=[];found={};orientation=1;at=2;seen_scan=False
    while True:
        if at+2>len(raw) or raw[at]!=0xff:raise ValueError('Damaged JPEG')
        while at+1<len(raw) and raw[at+1]==0xff:at+=1
        if at+2>len(raw):raise ValueError('Damaged JPEG')
        marker=raw[at+1]
        if marker==0xd9:
            if not seen_scan:raise ValueError('Damaged JPEG')
            # Phones append extra pictures or video, with their own details, after the end marker.
            if raw[at+2:].strip(b'\0'):found['Extra data']='Another picture, video or data after the photo'
            break
        if marker in (0,1,0xd8) or 0xd0<=marker<=0xd7 or at+4>len(raw):raise ValueError('Damaged JPEG')
        end=at+2+struct.unpack_from('>H',raw,at+2)[0]
        if end<at+4 or end>len(raw):raise ValueError('Damaged JPEG')
        body=raw[at+4:end];keep=True
        if marker==0xe1 and body[:6]==b'Exif\0\0':
            keep=False;value=_exif(body[6:],found)
            if value!=1:orientation=value
        elif marker==0xe1:keep=False;found.setdefault('Editing history','Present')
        elif marker==0xed:keep=False;found.setdefault('Captions or credits','Present')
        elif marker==0xfe:keep=False;found.setdefault('Comment','Present')
        elif marker==0xe0:keep=body[:5]==b'JFIF\0'
        elif marker==0xe2 and body[:12]==b'ICC_PROFILE\0':pass
        elif marker==0xee:keep=body[:5]==b'Adobe'
        elif 0xe0<=marker<=0xef:keep=False;found.setdefault('Other hidden data','Present')
        if marker==0xe0 and not keep:found.setdefault('Embedded preview','Present')
        if marker==0xee and not keep:found.setdefault('Other hidden data','Present')
        if marker==0xda:
            seen_scan=True
            while True:
                end=raw.find(b'\xff',end)
                if end<0 or end+1>=len(raw):raise ValueError('Damaged JPEG')
                if raw[end+1]==0 or 0xd0<=raw[end+1]<=0xd7:end+=2;continue
                if raw[end+1]==0xff:end+=1;continue
                break
        if keep:kept.append((marker,raw[at:end]))
        at=end
    parts=[b'\xff\xd8'];rest=[piece for _,piece in kept]
    if kept and kept[0][0]==0xe0:parts.append(rest.pop(0))
    if orientation!=1:
        body=b'Exif\0\0MM\0*\0\0\0\x08\0\x01\x01\x12\0\x03\0\0\0\x01'+struct.pack('>H',orientation)+b'\0\0\0\0\0\0'
        parts.append(b'\xff\xe1'+struct.pack('>H',len(body)+2)+body)
    return found,b''.join(parts+rest+[b'\xff\xd9'])

def _png(raw):
    kept=[PNG];found={};at=8;first=True
    while True:
        if at+12>len(raw):raise ValueError('Damaged PNG')
        size,kind=struct.unpack_from('>I4s',raw,at);end=at+12+size
        if end>len(raw) or first!=(kind==b'IHDR') or zlib.crc32(raw[at+4:end-4])!=struct.unpack_from('>I',raw,end-4)[0]:raise ValueError('Damaged PNG')
        first=False
        if kind in PNG_KEEP:kept.append(raw[at:end])
        elif not kind[0]&32:raise ValueError('Unsupported PNG')
        elif kind==b'eXIf':_exif(raw[at+8:end-4],found);found.setdefault('Camera details','Present')
        elif kind in (b'tEXt',b'zTXt',b'iTXt'):found.setdefault('Text or editing history','Present')
        elif kind==b'tIME':found.setdefault('Date changed','Present')
        else:found.setdefault('Other hidden data','Present')
        at=end
        if kind==b'IEND':break
    if raw[at:].strip(b'\0'):found['Extra data']='Data after the picture'
    return found,b''.join(kept)

def clean_png(raw):
    """A PNG held in memory without hidden details. Raises ValueError when damaged."""
    return _png(raw)[1]

def _process(path):
    path=Path(path)
    with path.open('rb') as f:raw=f.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:raise ValueError('Photo too large')
    if raw[:2]==b'\xff\xd8':return _jpeg(raw)
    if raw[:8]==PNG:return _png(raw)
    raise ValueError('Only JPEG and PNG photos are supported')

def inspect(path):
    """What the file carries besides the picture: {label: value}. Changes nothing."""
    return _process(path)[0]

def clean(path):
    """Write "name (clean).ext" beside the original, check it, and return its path. Never overwrites a file."""
    path=Path(path);_,data=_process(path)
    for n in range(1,100):
        target=path.with_name(f'{path.stem} (clean{"" if n==1 else " "+str(n)}){path.suffix}')
        try:f=target.open('xb')
        except FileExistsError:continue
        try:
            with f:f.write(data)
            if inspect(target):raise ValueError('Details remain')
        except Exception:
            target.unlink(missing_ok=True);raise
        return target
    raise ValueError('Too many cleaned copies')

def dialog(app):
    import tkinter as tk
    from tkinter import filedialog,ttk
    d=tk.Toplevel(app.w);d.title('Photo check');d.geometry('900x600');d.minsize(820,540);d.transient(app.w)
    frame=ttk.Frame(d,padding=16);frame.pack(fill='both',expand=True)
    bar=ttk.Frame(frame);bar.pack(side='bottom',fill='x',pady=(8,0))
    ttk.Label(frame,text='Check a photo for hidden details',font=('Segoe UI',15,'bold')).pack(anchor='w')
    ttk.Label(frame,text='Photos can carry the place, time and camera they were taken with. Choose JPEG or PNG photos before you share them. '
              'Everything stays on this PC and your originals are never changed.',wraplength=840).pack(anchor='w',pady=6)
    name=tk.StringVar(d);message=tk.StringVar(d);dirty=[]
    ttk.Label(frame,textvariable=name,wraplength=840).pack(anchor='w',pady=4)
    tree=app.tree(frame,[('Photo',230),('Hidden detail',220),('Value',350)])
    ttk.Label(frame,textvariable=message,style='Warning.TLabel',wraplength=840).pack(anchor='w',pady=6)
    pick=ttk.Button(bar,text='Choose photos',style='Primary.TButton');pick.pack(side='left',padx=4)
    strip=ttk.Button(bar,text='Save clean copies',state='disabled');strip.pack(side='left',padx=4)
    ttk.Button(bar,text='Close',command=d.destroy).pack(side='right',padx=4);bar.lift()
    def choose():
        paths=filedialog.askopenfilenames(parent=d,title='Choose photos',filetypes=[('Photos','*.jpg *.jpeg *.png'),('All files','*.*')])
        if not paths:return
        tree.delete(*tree.get_children());dirty.clear();bad=[];place=0
        for path in paths:
            try:found=inspect(path)
            except (ValueError,OSError,struct.error):bad.append(Path(path).name);continue
            if found:dirty.append(path);place+='Location' in found
            for label,value in sorted(found.items(),key=lambda x:x[0]!='Location'):tree.insert('','end',values=(Path(path).name,label,value))
        strip.configure(state='normal' if dirty else 'disabled')
        name.set(f'{len(paths)} chosen, {len(dirty)} with hidden details, {place} showing where it was taken.')
        text='Save clean copies and share those.' if dirty else 'No hidden details found. The picture itself can still show places, faces, screens or number plates.' if len(bad)<len(paths) else ''
        if bad:text+=' Could not be read: '+', '.join(bad[:3])+(f' and {len(bad)-3} more' if len(bad)>3 else '')+'. JPEG and PNG files work. Export iPhone HEIC photos as JPEG first.'
        message.set(text.strip())
    def save():
        done=[];failed=[]
        for path in dirty:
            try:done.append(clean(path).name)
            except (ValueError,OSError,struct.error):failed.append(Path(path).name)
        dirty.clear();strip.configure(state='disabled')
        text=('Saved '+(done[0] if len(done)==1 else f'{len(done)} clean copies')+' next to the original. Share that instead. The picture itself can still show places, faces, screens or number plates.') if done else ''
        if failed:text+=' No clean copy for '+', '.join(failed[:3])+(f' and {len(failed)-3} more' if len(failed)>3 else '')+'. The originals are unchanged.'
        message.set(text.strip())
    pick.configure(command=choose);strip.configure(command=save)
    d.bind('<Escape>',lambda _:d.destroy());d.grab_set();pick.focus_set()
