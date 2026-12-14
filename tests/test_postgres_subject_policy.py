import unittest
import uuid
from privacy_guardian.postgres_subjects import SubjectStore,payload,aad

class SubjectPolicyTests(unittest.TestCase):
    def test_fixture_only(self):
        self.assertIn(b'synthetic-demo',payload({'label':'synthetic-demo','state':'planned'}))
        for bad in ({'label':'Alice','state':'planned'},{'label':'synthetic-demo','state':'send'},{'label':'synthetic-demo','state':'planned','email':'a@example.invalid'}):
            with self.assertRaises(ValueError):payload(bad)
    def test_aad_binds_identity_revision(self):
        a,b,i,j=[uuid.uuid4() for _ in range(4)]
        self.assertNotEqual(aad(a,i,1),aad(b,i,1))
        self.assertNotEqual(aad(a,i,1),aad(a,j,1))
        self.assertNotEqual(aad(a,i,1),aad(a,i,2))
    def test_key_and_authorization(self):
        with self.assertRaises(ValueError):SubjectStore('synthetic',b'x'*32)
        with self.assertRaises(ValueError):SubjectStore('synthetic',b'x',synthetic_confirmed=True)
