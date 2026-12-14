import os
import sqlite3
import stat
import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from privacy_guardian.local_storage import connect_local
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.desktop_core import DesktopCore

class StorageTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name)
    def link(self,path,target):
        try:path.symlink_to(target,target_is_directory=target.is_dir())
        except (OSError,NotImplementedError):self.skipTest('Symlinks unavailable')
    def test_private_creation_and_readonly(self):
        p=self.root/'data.db'
        with closing(connect_local(p)) as db,db:
            db.execute('CREATE TABLE test(id INTEGER)')
            self.assertEqual(db.execute('PRAGMA trusted_schema').fetchone()[0],0)
            self.assertEqual(db.execute('PRAGMA secure_delete').fetchone()[0],1)
        if os.name=='posix':self.assertEqual(stat.S_IMODE(p.stat().st_mode)&0o077,0)
        with closing(connect_local(p,readonly=True)) as db:
            self.assertEqual(db.execute('PRAGMA query_only').fetchone()[0],1)
            with self.assertRaises(sqlite3.OperationalError):db.execute('INSERT INTO test VALUES (1)')
    def test_symlink_main_and_sidecars(self):
        target=self.root/'unrelated';target.write_bytes(b'untouched')
        p=self.root/'identity.vault'
        self.link(p,target)
        with self.assertRaises(ValueError):Vault(p,generate_key())
        p.unlink()
        for suffix in ('-journal','-wal','-shm'):
            side=p.with_name(p.name+suffix)
            self.link(side,target)
            with self.assertRaises(ValueError):connect_local(p)
            side.unlink()
        self.assertFalse(p.exists())
        self.assertEqual(target.read_bytes(),b'untouched')
    def test_hardlink_rejected_on_reopen(self):
        p=self.root/'identity.vault';v=Vault(p,generate_key())
        alias=self.root/'alias'
        try:os.link(p,alias)
        except (OSError,NotImplementedError):self.skipTest('Hard links unavailable')
        with self.assertRaises(ValueError):v.list_profiles()
        alias.unlink()
        self.assertEqual(v.list_profiles(),[])
    def test_directory_link_and_dangling_key(self):
        actual=self.root/'actual';actual.mkdir()
        linked=self.root/'linked';self.link(linked,actual)
        with self.assertRaises(ValueError):DesktopCore(linked)
        self.assertEqual(list(actual.iterdir()),[])
        self.link(actual/'identity.key',actual/'missing')
        with self.assertRaises(ValueError):DesktopCore(actual)
        self.assertFalse((actual/'registry.db').exists())
    def test_nonregular_file(self):
        p=self.root/'db';p.mkdir()
        with self.assertRaises(ValueError):connect_local(p)
