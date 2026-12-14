import tempfile
import unittest
import uuid
from pathlib import Path
from cryptography.exceptions import InvalidTag
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.postgres_migration import inspect_source,SOURCE
from privacy_guardian.postgres_subject_keys import create,unlock,rewrap,path_for

class MigrationPolicy(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name)
    def test_exact_fixture_and_consent(self):
        p=self.root/SOURCE;key=generate_key();v=Vault(p,key)
        i=v.put({'legal_name':'synthetic-subject'},'self')
        with self.assertRaises(ValueError):inspect_source(p,key)
        prior,rows=inspect_source(p,key,confirmed=True)
        self.assertEqual(rows,{uuid.UUID(i):{'label':'synthetic-subject','state':'planned'}})
        v.revoke(i)
        with self.assertRaises(ValueError):inspect_source(p,key,confirmed=True)
    def test_real_fields_and_wrong_name_refused(self):
        key=generate_key();p=self.root/SOURCE;v=Vault(p,key)
        v.put({'legal_name':'synthetic-label','emails':'fictional@example.invalid'},'self')
        with self.assertRaises(ValueError):inspect_source(p,key,confirmed=True)
        with self.assertRaises(ValueError):inspect_source(self.root/'identity.vault',key,confirmed=True)
    def test_key_binding_and_rewrap(self):
        a,b=uuid.uuid4(),uuid.uuid4();old='synthetic-passphrase-one';new='synthetic-passphrase-two'
        with self.assertRaises(ValueError):create(self.root,a,old)
        key=create(self.root,a,old,confirmed=True)
        self.assertEqual(unlock(self.root,a,old),key)
        self.assertNotIn(key,path_for(self.root,a).read_bytes())
        with self.assertRaises(FileExistsError):create(self.root,a,old,confirmed=True)
        path_for(self.root,b).write_bytes(path_for(self.root,a).read_bytes())
        path_for(self.root,b).chmod(0o600)
        with self.assertRaises(ValueError):unlock(self.root,b,old)
        rewrap(self.root,a,old,new,confirmed=True)
        self.assertEqual(unlock(self.root,a,new),key)
        with self.assertRaises(InvalidTag):unlock(self.root,a,old)
