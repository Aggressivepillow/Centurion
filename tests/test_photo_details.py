"""Hidden photo details. Generated pictures only."""
import gc
import struct
import tempfile
import tkinter as tk
import unittest
import zlib
from pathlib import Path
from tkinter import ttk
from unittest import mock
from privacy_guardian.photo_details import PNG,clean,inspect

def exif(orientation=6,gps=True,order='<'):
    """A small Exif block with a camera model, rotation and a made-up location."""
    e=order;model=b'Fictional Camera\0'
    entries=[(0x110,2,len(model),None),(0x112,3,1,orientation)]+([(0x8825,4,1,None)] if gps else [])
    size=8+2+12*len(entries)+4;gps_at=size+len(model)+1
    out=(b'II*\0' if e=='<' else b'MM\0*')+struct.pack(e+'I',8)+struct.pack(e+'H',len(entries))
    for tag,kind,count,value in entries:
        out+=struct.pack(e+'HHI',tag,kind,count)
        out+=struct.pack(e+'I',size) if tag==0x110 else struct.pack(e+'HH',value,0) if tag==0x112 else struct.pack(e+'I',gps_at)
    out+=b'\0'*4+model+b'\0'
    if gps:
        data=gps_at+2+48+4
        out+=struct.pack(e+'H',4)+struct.pack(e+'HHI4s',1,2,2,b'N\0\0\0')+struct.pack(e+'HHII',2,5,3,data)
        out+=struct.pack(e+'HHI4s',3,2,2,b'W\0\0\0')+struct.pack(e+'HHII',4,5,3,data+24)+b'\0'*4
        out+=struct.pack(e+'6I',10,1,30,1,0,1)+struct.pack(e+'6I',20,1,15,1,0,1)
    return out

def seg(marker,body):return bytes((0xff,marker))+struct.pack('>H',len(body)+2)+body
JFIF=seg(0xe0,b'JFIF\0\x01\x01\0\0\x01\0\x01\0\0');ICC=seg(0xe2,b'ICC_PROFILE\0\x01\x01fake');TABLE=seg(0xdb,b'\0'+b'\x01'*64)
SCAN=seg(0xda,b'\x01\x01\0\0\x3f\0')+b'\x12\xff\x00\x34\xff\xd0\x56'
def jpeg(*extra,tail=b''):return b'\xff\xd8'+JFIF+b''.join(extra)+ICC+TABLE+SCAN+TABLE+SCAN+b'\xff\xd9'+tail
def chunk(kind,body):return struct.pack('>I',len(body))+kind+body+struct.pack('>I',zlib.crc32(kind+body))
def png(*extra,tail=b''):
    return PNG+chunk(b'IHDR',struct.pack('>IIBBBBB',1,1,8,0,0,0,0))+b''.join(extra)+chunk(b'IDAT',zlib.compress(b'\0\0'))+chunk(b'IEND',b'')+tail

class Photos(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.dir=Path(t.name)
    def file(self,data,name='photo.jpg'):
        p=self.dir/name;p.write_bytes(data);return p

    def test_jpeg_details_are_found_and_removed(self):
        for order in '<>':
            raw=jpeg(seg(0xe1,b'Exif\0\0'+exif(order=order)),seg(0xe1,b'http://ns.adobe.com/xap/1.0/\0secret'),seg(0xed,b'secret'),seg(0xfe,b'secret'),seg(0xe2,b'MPF\0secret'),tail=b'secret')
            p=self.file(raw);found=inspect(p)
            self.assertEqual((found['Location'],found['Camera model']),('10.5, -20.25','Fictional Camera'))
            self.assertEqual(set(found),{'Location','Camera model','Editing history','Captions or credits','Comment','Other hidden data','Extra data'})
            c=clean(p);data=c.read_bytes()
            self.assertEqual(p.read_bytes(),raw);self.assertEqual(inspect(c),{})
            for gone in (b'secret',b'Fictional'):self.assertNotIn(gone,data)
            self.assertIn(b'\x01\x12\0\x03\0\0\0\x01\0\x06',data)  # rotation stays
            self.assertTrue(data.startswith(b'\xff\xd8'+JFIF));self.assertTrue(data.endswith(ICC+TABLE+SCAN+TABLE+SCAN+b'\xff\xd9'))
        self.assertEqual(sorted(x.name for x in self.dir.iterdir()),['photo (clean 2).jpg','photo (clean).jpg','photo.jpg'])

    def test_plain_photos_come_out_the_same(self):
        for data,name in ((jpeg(),'a.jpg'),(png(),'a.png')):
            p=self.file(data,name);self.assertEqual(inspect(p),{});self.assertEqual(clean(p).read_bytes(),data)

    def test_png(self):
        p=self.file(png(chunk(b'eXIf',exif()),chunk(b'tEXt',b'Author\0secret'),chunk(b'tIME',b'\0'*7),chunk(b'zzZz',b'secret'),tail=b'secret'),'a.png')
        self.assertEqual(set(inspect(p)),{'Location','Camera model','Camera details','Text or editing history','Date changed','Other hidden data','Extra data'})
        self.assertEqual(clean(p).read_bytes(),png())

    def test_damaged_files_are_refused_and_nothing_is_written(self):
        good=jpeg(seg(0xe1,b'Exif\0\0'+exif()))
        cases=[good[:n] for n in range(0,len(good)-1,7)]+[b'GIF89a',png()[:-3],png()[:40]+b'x'+png()[41:],png(chunk(b'ABCD',b'')),b'\xff\xd8\xff\xd9']
        for data in cases:
            with self.assertRaises(ValueError):clean(self.file(data))
        self.assertEqual([x.name for x in self.dir.iterdir()],['photo.jpg'])

    def test_unreadable_camera_block_is_still_reported_and_removed(self):
        block=exif()
        for bad in (b'junk',b'II*\0',block[:20],b'II*\0'+b'\xff'*40,block[:9]+b'\xff\xff'+block[11:]):
            p=self.file(jpeg(seg(0xe1,b'Exif\0\0'+bad)));self.assertIn('Camera details',inspect(p));self.assertEqual(clean(p).read_bytes(),jpeg())

class Window(unittest.TestCase):
    def test_choose_and_save(self):
        from privacy_guardian.desktop import App
        from privacy_guardian.desktop_core import DesktopCore
        try:w=tk.Tk()
        except tk.TclError as e:raise unittest.SkipTest('No Tk display: '+str(e))
        self.addCleanup(gc.collect);self.addCleanup(w.destroy)
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);folder=Path(t.name)
        app=App(w,DesktopCore(folder/'active'));app.photo_check()
        d=next(x for x in w.winfo_children() if isinstance(x,tk.Toplevel))
        def walk(x):
            for c in x.winfo_children():
                yield c
                yield from walk(c)
        button=lambda text:next(x for x in walk(d) if isinstance(x,ttk.Button) and x.cget('text')==text)
        tree=next(x for x in walk(d) if isinstance(x,ttk.Treeview));photo=folder/'p.jpg'
        def pick(*paths):
            with mock.patch('tkinter.filedialog.askopenfilenames',return_value=tuple(map(str,paths))):button('Choose photos').invoke()
        for data,rows,state in ((b'nope',0,'disabled'),(jpeg(),0,'disabled'),(jpeg(seg(0xe1,b'Exif\0\0'+exif())),2,'normal')):
            photo.write_bytes(data);pick(photo)
            self.assertEqual((len(tree.get_children()),str(button('Save clean copies').cget('state'))),(rows,state))
        self.assertEqual(tree.item(tree.get_children()[0],'values')[:2],('p.jpg','Location'))
        button('Save clean copies').invoke();self.assertEqual(inspect(folder/'p (clean).jpg'),{})
        other=folder/'q.jpg';other.write_bytes(photo.read_bytes());bad=folder/'bad.jpg';bad.write_bytes(b'nope');plain=folder/'plain.jpg';plain.write_bytes(jpeg())
        pick(photo,other,bad,plain);self.assertEqual({tree.item(x,'values')[0] for x in tree.get_children()},{'p.jpg','q.jpg'})
        button('Save clean copies').invoke()
        self.assertEqual(sorted(x.name for x in folder.glob('*clean*')),['p (clean 2).jpg','p (clean).jpg','q (clean).jpg'])

if __name__=='__main__':unittest.main()
