import tempfile
import unittest
from pathlib import Path
from privacy_guardian.desktop_core import DesktopCore,filter_brokers
from privacy_guardian.ms_oauth import sign_in,SCOPES

class DesktopCoreTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.c=DesktopCore(Path(t.name))
    def test_directory(self):
        rows=self.c.registry.list()
        self.assertGreaterEqual(len(rows),1002)
        self.assertTrue(all('spokeo' in (x.name+' '+x.domain+' '+x.category).casefold() for x in filter_brokers(rows,'Spokeo')))
        self.assertTrue(filter_brokers(rows,'Spokeo'))
        self.assertTrue(all(x.priority=='high' for x in filter_brokers(rows,priority='high')))
        self.assertEqual(filter_brokers(rows,'no-such-name-example-invalid'),[])
    def test_tracker(self):
        i='epsilon-dms'
        self.assertEqual(self.c.actions(i),['start'])
        with self.assertRaises(ValueError):self.c.record(i,'start')
        self.c.record(i,'start',confirmed=True)
        self.c.record(i,'record_submitted',confirmed=True)
        self.assertIn('record_completion_claim',self.c.actions(i))
        with self.assertRaises(ValueError):self.c.record(i,'record_submitted',confirmed=True)
    def test_local_vault(self):
        v=self.c.initialize_vault('synthetic-test-passphrase')
        i=v.put({'legal_name':'Synthetic Person'},'self')
        self.assertEqual(self.c.unlock_vault('synthetic-test-passphrase').list_profiles(),[i])
        with self.assertRaises(ValueError):self.c.initialize_vault('synthetic-test-passphrase')

class OAuthTests(unittest.TestCase):
    ID='00000000-0000-4000-8000-000000000001'
    def test_interactive(self):
        seen={}
        class Fake:
            def __init__(self,client_id,authority):seen.update(client_id=client_id,authority=authority)
            def acquire_token_interactive(self,**kwargs):seen.update(kwargs);return {'access_token':'synthetic'}
        self.assertEqual(sign_in(self.ID,confirmed=True,factory=Fake),'synthetic')
        self.assertEqual(seen['scopes'],SCOPES)
        self.assertEqual(seen['authority'],'https://login.microsoftonline.com/common')
    def test_rejection(self):
        with self.assertRaises(ValueError):sign_in(self.ID)
        with self.assertRaises(ValueError):sign_in('bad-id',confirmed=True)
        class Fake:
            def __init__(self,*a,**kw):pass
            def acquire_token_interactive(self,**kw):return {'error':'access_denied'}
        with self.assertRaises(ValueError):sign_in(self.ID,confirmed=True,factory=Fake)
