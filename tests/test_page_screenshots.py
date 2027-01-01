"""Before and after screenshots. Generated pictures and fictional people; no network, browser or owner clipboard."""
import os
import sqlite3
import struct
import sys
import tempfile
import tkinter as tk
import unittest
import zlib
from contextlib import closing
from datetime import timedelta
from pathlib import Path
from tkinter import ttk
from unittest import mock
from privacy_guardian import check_back,page_screenshots as shots
from privacy_guardian.backup_set import SCREENSHOTS,create_backup,recover_inspection,verify_backup
from privacy_guardian.maintenance import authenticated_diagnostics,change_local_passphrase
from privacy_guardian.recovery_comparison import compare_recovery
from privacy_guardian.recovery_rehearsal import compare
from privacy_guardian.rotation import stage
from privacy_guardian.local_keys import unlock
from tests import test_self_search as base

NEW='another-synthetic-passphrase'

def dib(w=3,h=2,bits=32,down=False,packing=0,head=40):
    """A Windows bitmap whose pixel (x, y) is red=x, green=y, blue=9, and the same picture as plain RGB rows."""
    step=bits//8;stride=(w*bits+31)//32*4;rows=[]
    for y in range(h):rows.append(b''.join(bytes((9,y%256,x%256))+b'\x55'*(step-3) for x in range(w)).ljust(stride,b'\0'))
    body=b''.join(rows if down else rows[::-1]);masks=struct.pack('<III',0xff0000,0xff00,0xff) if packing else b''
    header=struct.pack('<IiiHHIIiiII',head,w,-h if down else h,1,bits,packing,len(body),0,0,0,0)
    header+=masks if head==40 else masks.ljust(head-40,b'\0')
    return header+body,b''.join(b'\0'+b''.join(bytes((x%256,y%256,9)) for x in range(w)) for y in range(h))

def picture(**kw):return shots.dib_png(dib(**kw)[0])

def pixels(png):
    at=8;data=b''
    while at<len(png):
        n,kind=struct.unpack_from('>I4s',png,at)
        if kind==b'IDAT':data+=png[at+8:at+8+n]
        at+=12+n
    return zlib.decompress(data)

class Pictures(unittest.TestCase):
    def test_windows_bitmaps_become_the_same_picture(self):
        for kw in ({},{'down':True},{'bits':24},{'packing':3},{'packing':3,'head':124},{'head':124}):
            with self.subTest(kw):
                raw,want=dib(**kw);png=shots.dib_png(raw+b'\0'*7)  # Windows may round the block up
                self.assertEqual(pixels(png),want);self.assertEqual(shots.size(png),(3,2))
    def test_damaged_or_odd_bitmaps_are_refused(self):
        raw,_=dib()
        for bad in (b'',raw[:30],raw[:-1],struct.pack('<I',9999)+raw[4:],raw[:14]+struct.pack('<H',8)+raw[16:],raw[:16]+struct.pack('<I',1)+raw[20:],
                    raw[:4]+struct.pack('<i',-3)+raw[8:],dib(packing=3)[0][:40]+b'\0'*12+b'\0'*24):
            with self.subTest(len(bad)),self.assertRaises(ValueError):shots.dib_png(bad)
        with self.assertRaises(shots.TooBig):shots.dib_png(raw[:4]+struct.pack('<ii',90000,90000)+raw[12:])
    def test_only_reasonable_png_files(self):
        png=picture()
        for bad in (b'',b'\xff\xd8'+png,png[:20]):
            with self.assertRaises(ValueError):shots.size(bad)
        with self.assertRaises(shots.TooBig):shots.size(png[:16]+struct.pack('>II',90000,90000)+png[24:])
        with mock.patch.object(shots,'MAX_IMAGE',10),self.assertRaises(shots.TooBig):shots.size(png)

class Kept(base.Base):
    def setUp(self):
        super().setUp();self.store=shots.Screenshots(self.core.root,self.v);self.file=self.core.root/SCREENSHOTS
    def listing(self,name='fictional',sure=True):
        attrs=base.PERSON if sure else {'legal_name':base.PERSON['legal_name']}
        return self.core.exposure_ledger(self.v).add(self.v,self.pid,self.core.broker('peoplelooker'),'https://www.peoplelooker.com/'+name,attrs,attested=True,now=self.now)
    def add(self,i,kind='before',png=None,**kw):return shots.add(self.core,self.v,self.pid,i,kind,png or picture(),now=self.now,**kw)

class Storage(Kept):
    def test_looking_creates_nothing(self):
        i=self.listing();self.assertIsNone(shots.rows(self.core,self.v,self.pid)[i]['before']);self.assertFalse(self.file.exists())
    def test_saved_encrypted_and_without_hidden_details(self):
        i=self.listing();png=picture();note=b'tEXtAuthor\0Hidden Name'
        self.add(i,png=png[:33]+struct.pack('>I',len(note)-4)+note+struct.pack('>I',zlib.crc32(note))+png[33:])
        self.assertEqual(self.store.image(i,'before'),png)
        raw=self.file.read_bytes()
        for secret in (b'peoplelooker',b'IHDR',b'Hidden Name',shots.PNG):self.assertNotIn(secret,raw)
    def test_replace_needs_asking_and_delete(self):
        i=self.listing();self.add(i)
        with self.assertRaises(ValueError):self.add(i,png=picture(w=5))
        self.add(i,png=picture(w=5),replace=True);self.assertEqual(self.store.list()[i,'before']['width'],5)
        self.assertTrue(self.store.delete(i,'before'));self.assertFalse(self.store.delete(i,'before'));self.assertEqual(self.store.list(),{})
    def test_storage_limit_keeps_the_old_picture(self):
        i=self.listing();self.add(i)
        with mock.patch.object(shots,'MAX_TOTAL',10),self.assertRaises(shots.Full):self.add(i,png=picture(w=5),replace=True)
        self.assertEqual(self.store.list()[i,'before']['width'],3)
    def test_other_people_and_unknown_listings_are_refused(self):
        other=self.v.put({'legal_name':'Fictional Other'},'self')
        with self.assertRaises(ValueError):shots.add(self.core,self.v,other,self.listing(),'before',picture())
        with self.assertRaises(ValueError):self.add('missing')
        self.v.revoke(self.pid)
        with self.assertRaises(ValueError):shots.rows(self.core,self.v,self.pid)
    def test_swapped_pictures_are_refused(self):
        i=self.listing();self.add(i);self.add(i,'after',picture(w=5))
        with closing(sqlite3.connect(self.file)) as db,db:db.execute("UPDATE shots SET image=(SELECT image FROM shots WHERE kind='after') WHERE kind='before'")
        with self.assertRaises(Exception):self.store.image(i,'before')
        with self.assertRaises(Exception):authenticated_diagnostics(self.core.root,self.v.key)
        with self.assertRaises(Exception):create_backup(self.core.root,self.core.root.parent/'bad',base.PASS)
    def test_what_to_do_next(self):
        gone,up,held=self.listing('a'),self.listing('b'),self.listing('c',sure=False);ledger=self.core.exposure_ledger(self.v)
        self.add(gone);self.add(up)
        check_back.record_look(self.core,self.v,gone,'gone',expected=ledger.get(gone),attested=True,now=self.now+timedelta(minutes=1))
        found=shots.rows(self.core,self.v,self.pid);self.assertEqual(list(found),[gone,held,up])
        self.assertEqual([r['next'] for r in found.values()],['Paste an after picture','Paste a before picture','Paste an after picture once it is gone'])
        self.add(gone,'after');self.assertEqual(shots.rows(self.core,self.v,self.pid)[gone]['next'],'Both saved')
    def test_copy_is_one_page_without_scripts(self):
        i=self.listing();self.add(i);row=shots.rows(self.core,self.v,self.pid)[i]|{'site':'<script>x</script>'}
        text=shots.page(row,{'before':self.store.image(i,'before')})
        self.assertNotIn('<script',text);self.assertIn('data:image/png;base64,',text);self.assertIn('No picture saved.',text);self.assertIn(row['before']['sha256'],text)

class Copies(Kept):
    def setUp(self):
        super().setUp();self.i=self.listing();self.add(self.i);self.add(self.i,'after',picture(w=5));self.out=self.core.root.parent
    def test_backup_and_recovery_include_the_pictures(self):
        for name,operations in (('plain',False),('full',True)):
            create_backup(self.core.root,self.out/name,base.PASS,include_operations=operations)
            self.assertIn(SCREENSHOTS,verify_backup(self.out/name,base.PASS)['files'])
            recover_inspection(self.out/name,self.out/(name+'-copy'),base.PASS)
            self.assertEqual(len(shots.contents(self.out/(name+'-copy')/SCREENSHOTS,self.v.key)),2)
        found=compare_recovery(self.out/'full',self.core.root,base.PASS,base.PASS)['members']
        self.assertEqual(found[SCREENSHOTS],found['exposures.vault'])
    def test_rotation_seals_them_with_the_new_key(self):
        self.core.set_paused(True,confirmed=True);before=self.file.read_bytes()
        result=stage(self.core.root,self.out/'new',base.PASS,NEW,confirmed=True,include_operations=True)
        self.assertEqual(result['counts']['screenshots'],2);self.assertEqual(self.file.read_bytes(),before)
        key=unlock(self.out/'new'/'identity.key',NEW)
        self.assertEqual(shots.contents(self.out/'new'/SCREENSHOTS,key),shots.contents(self.file,self.v.key))
        with self.assertRaises(Exception):shots.contents(self.out/'new'/SCREENSHOTS,self.v.key)
        self.assertEqual(compare(self.core.root,self.out/'new',base.PASS,NEW,confirmed=True)['encrypted_records_compared']['screenshots'],2)
    def test_passphrase_change_keeps_them_readable(self):
        change_local_passphrase(self.core.root,base.PASS,NEW,confirmed=True)
        self.assertEqual(shots.Screenshots(self.core.root,self.core.unlock_vault(NEW)).image(self.i,'before'),picture())
    def test_profile_only_key_rotation_is_refused(self):
        (self.core.root/'exposures.vault').unlink()
        with self.assertRaises(ValueError):self.v.rotate(os.urandom(32))

class Window(base.Window):
    def setUp(self):
        super().setUp()
        self.i=self.core.exposure_ledger(self.v).add(self.v,self.pid,self.core.broker('peoplelooker'),'https://www.peoplelooker.com/fictional',base.PERSON,attested=True,now=self.now)
        self.clip=(None,None);self.yes=True;self.cleared=[]
        for p in (mock.patch.object(shots,'copied',side_effect=lambda:self.clip),mock.patch.object(shots.by_hand,'clear',side_effect=lambda d,m:self.cleared.append(m)),
                  mock.patch.object(shots.messagebox,'askyesno',side_effect=lambda *a,**k:self.yes),mock.patch('webbrowser.open')):
            self.opened=p.start();self.addCleanup(p.stop)
    def text(self,d):return ' '.join(str(d.tk.globalgetvar(str(w.cget('textvariable')))) for w in self.walk(d) if isinstance(w,ttk.Label) and str(w.cget('textvariable')))
    def test_open_paste_replace_delete_and_copy(self):
        d=shots.dialog(self.app,self.v,self.pid);store=shots.Screenshots(self.core.root,self.v)
        self.button(d,'Open page').invoke();self.opened.assert_called_once_with('https://www.peoplelooker.com/fictional')
        self.button(d,'Paste before').invoke();self.assertIn('no picture to paste',self.text(d));self.assertEqual(store.list(),{})
        self.clip=(picture(w=600,h=400),7);self.button(d,'Paste before').invoke();self.assertEqual(self.cleared,[7])
        view=next(w for w in self.walk(d) if isinstance(w,ttk.Label) and w.cget('image'));self.assertTrue(view.winfo_exists())
        self.clip=(picture(w=5),8);self.yes=False;self.button(d,'Paste before').invoke()
        self.assertEqual(store.list()[self.i,'before']["width"],600);self.assertEqual(self.cleared,[7])
        self.button(d,'Paste after').invoke();self.assertEqual(self.cleared,[7,8]);self.yes=True
        with tempfile.TemporaryDirectory() as t:
            with mock.patch.object(shots.filedialog,'asksaveasfilename',return_value=str(Path(t)/'copy.html')):self.button(d,'Save a copy').invoke()
            self.assertEqual((Path(t)/'copy.html').read_text(encoding='utf-8').count('data:image/png'),2)
            (Path(t)/'x.png').write_bytes(picture(w=6));(Path(t)/'bad.png').write_bytes(b'nope')
            for name in ('bad.png','x.png'):
                with mock.patch.object(shots.filedialog,'askopenfilename',return_value=str(Path(t)/name)):self.button(d,'Choose file').invoke()
        self.assertEqual(store.list()[self.i,'before']['width'],6)
        self.button(d,'Delete').invoke();self.assertEqual(set(store.list()),{(self.i,'after')});d.destroy()
    def test_everything_fits_with_pictures(self):
        for kind in shots.KINDS:shots.add(self.core,self.v,self.pid,self.i,kind,picture(w=950,h=500))
        d=shots.dialog(self.app,self.v,self.pid);d.geometry('900x620');d.update()
        for w in self.walk(d):
            if isinstance(w,ttk.Button):
                self.assertTrue(w.winfo_ismapped(),w.cget('text'))
                self.assertLessEqual(w.winfo_rootx()+w.winfo_width(),d.winfo_rootx()+d.winfo_width(),w.cget('text'))
                self.assertLessEqual(w.winfo_rooty()+w.winfo_height(),d.winfo_rooty()+d.winfo_height(),w.cget('text'))
        d.destroy()
    def test_paused_opens_nothing(self):
        self.core.set_paused(True,confirmed=True);d=shots.dialog(self.app,self.v,self.pid)
        self.button(d,'Open page').invoke();self.opened.assert_not_called();self.assertIn('paused',self.text(d));d.destroy()

# Only the window helpers are reused; the search tests already run in their own module.
for _name in dir(base.Window):
    if _name.startswith('test'):setattr(Window,_name,None)

@unittest.skipUnless(sys.platform=='win32' and os.environ.get('GITHUB_ACTIONS')=='true','Uses the real clipboard, so only on a throwaway Windows runner')
class RealClipboard(unittest.TestCase):
    def test_a_copied_picture_is_read_and_cleared(self):
        import ctypes
        from ctypes import wintypes as w
        user=ctypes.WinDLL('user32');kernel=ctypes.WinDLL('kernel32')
        kernel.GlobalAlloc.argtypes=[w.UINT,ctypes.c_size_t];kernel.GlobalAlloc.restype=w.HGLOBAL
        kernel.GlobalLock.argtypes=[w.HGLOBAL];kernel.GlobalLock.restype=ctypes.c_void_p;kernel.GlobalUnlock.argtypes=[w.HGLOBAL]
        user.SetClipboardData.argtypes=[w.UINT,w.HANDLE];user.SetClipboardData.restype=w.HANDLE;user.OpenClipboard.argtypes=[w.HWND]
        window=tk.Tk();self.addCleanup(window.destroy);raw,want=dib(w=64,h=48)
        handle=kernel.GlobalAlloc(2,len(raw));ctypes.memmove(kernel.GlobalLock(handle),raw,len(raw));kernel.GlobalUnlock(handle)
        self.assertTrue(user.OpenClipboard(window.winfo_id()));user.EmptyClipboard()
        self.assertTrue(user.SetClipboardData(shots.CF_DIB,handle));user.CloseClipboard()
        png,marker=shots.copied();self.assertEqual(pixels(png),want)
        shots.by_hand.clear(window,marker);self.assertEqual(shots.copied(),(None,None))

if __name__=='__main__':unittest.main()
