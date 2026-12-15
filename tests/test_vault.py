import tempfile
import unittest
import sqlite3
from contextlib import closing
from pathlib import Path
from cryptography.exceptions import InvalidTag
from privacy_guardian.vault import Vault,generate_key

class VaultTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'test.vault'
        self.key=generate_key()
        self.v=Vault(self.path,self.key)
        self.p={'legal_name':'Synthetic Test Person','emails':['synthetic@example.invalid']}
    def test_roundtrip_no_plaintext(self):
        i=self.v.put(self.p,'self')
        self.assertEqual(self.v.get(i)['attributes'],self.p)
        self.assertNotIn(b'Synthetic Test Person',self.path.read_bytes())
        self.assertNotIn(b'synthetic@example.invalid',self.path.read_bytes())
        self.assertNotIn(self.key,self.path.read_bytes())
    def test_wrong_key(self):
        with self.assertRaises(InvalidTag): Vault(self.path,generate_key())
    def test_invalid_authorization_and_fields(self):
        with self.assertRaises(ValueError): self.v.put(self.p,'none')
        with self.assertRaises(ValueError): self.v.put({'ssn':'test'},'self')
    def test_tamper(self):
        i=self.v.put(self.p,'self')
        with closing(sqlite3.connect(self.path)) as db, db:
            c=db.execute('SELECT ciphertext FROM profiles WHERE id=?',(i,)).fetchone()[0]
            db.execute('UPDATE profiles SET ciphertext=? WHERE id=?',(c[:-1]+bytes([c[-1]^1]),i))
        with self.assertRaises(InvalidTag): self.v.get(i)
    def test_swap(self):
        i=self.v.put(self.p,'self')
        j=self.v.put({'legal_name':'Other Synthetic'},'self')
        with closing(sqlite3.connect(self.path)) as db, db:
            c=db.execute('SELECT ciphertext FROM profiles WHERE id=?',(j,)).fetchone()[0]
            db.execute('UPDATE profiles SET ciphertext=? WHERE id=?',(c,i))
        with self.assertRaises(InvalidTag): self.v.get(i)
    def test_rotation_backup_recovery(self):
        i=self.v.put(self.p,'explicit_subject_consent')
        backup=Path(self.tmp.name)/'backup.vault'
        self.v.backup(backup)
        new=generate_key()
        self.v.rotate(new)
        self.assertEqual(Vault(self.path,new).get(i)['attributes'],self.p)
        with self.assertRaises(InvalidTag): Vault(self.path,self.key)
        self.assertEqual(Vault(backup,self.key).get(i)['attributes'],self.p)
        with self.assertRaises(FileExistsError): self.v.backup(backup)
    def test_delete(self):
        i=self.v.put(self.p,'self')
        self.assertTrue(self.v.delete(i))
        with self.assertRaises(KeyError): self.v.get(i)
        self.assertFalse(self.v.delete(i))
