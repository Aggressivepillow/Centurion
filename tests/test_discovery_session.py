import json
import tempfile
import unittest
from datetime import datetime,timezone,timedelta
from pathlib import Path
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.discovery_session import Session

class SessionTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);self.c=DesktopCore(self.root);self.v=Vault(self.root/'identity.vault',generate_key())
        self.attrs={'legal_name':'Synthetic Person','emails':'test@example.invalid','phones':'5555550100'}
        self.i=self.v.put(self.attrs,'self');self.now=datetime(2026,12,14,tzinfo=timezone.utc)
        self.w=self.c.discovery_watch(self.v)
        self.a=self.w.add(self.i,self.c.broker('apollo'),confirmed=True,now=self.now)
        self.b=self.w.add(self.i,self.c.broker('zoominfo'),confirmed=True,now=self.now)
    def session(self,**kw):
        return Session(self.root,self.v,self.c.registry,self.i,confirmed=True,now=self.now,**kw)
    def run_one(self,s,i,transport,**kw):
        return s.run_one(i,'fake',transport=transport,**({'confirmed':True,'billing_confirmed':True,'now':self.now}|kw))
    def test_local_match_ranking(self):
        raw=json.dumps({'web':{'results':[{'url':'https://apollo.io/a','title':'Synthetic Person'},
            {'url':'https://apollo.io/b','description':'Synthetic Person test@example.invalid 5555550100'},
            {'url':'https://apollo.io/c','title':'Synthetic Person other@example.invalid'}]}}).encode()
        r=self.run_one(self.session(),self.a,lambda *a:raw)
        self.assertEqual([c['signals'] for c in r['candidates']],[3,1,0])
        self.assertNotIn('example.invalid',repr(r));self.assertFalse(r['exposure_verified'])

    def test_rank_and_preserve_due(self):
        l=self.c.exposure_ledger(self.v)
        i=l.add(self.v,self.i,self.c.broker('apollo'),'https://apollo.io/known',self.attrs,attested=True,now=self.now)
        l.record(self.v,i,'explicit_absence',attested=True,now=self.now)
        s=self.session(limit=1)
        raw=json.dumps({'web':{'results':[{'url':'https://apollo.io/known'},{'url':'https://apollo.io/new'}]}}).encode()
        r=self.run_one(s,self.a,lambda *a:raw)
        self.assertEqual([c['classification'] for c in r['candidates']],['new_unverified_candidate','previously_tracked'])
        self.assertFalse(r['watch_completed']);self.assertTrue(self.w.list(self.now)[0]['due'])
        with self.assertRaises(ValueError):self.run_one(s,self.b,lambda *a:self.fail())
        self.assertEqual(len(l.list(self.v)),1)
    def test_failed_attempt_no_retry(self):
        s=self.session()
        with self.assertRaises(ValueError):self.run_one(s,self.a,lambda *a:b'invalid')
        with self.assertRaises(ValueError):self.run_one(s,self.a,lambda *a:self.fail(),now=self.now+timedelta(minutes=1))
        s.close();self.assertEqual(s.items(),[])
    def test_stale_and_revoked(self):
        s=self.session()
        self.w.record(self.a,'deferred',attested=True,now=self.now)
        with self.assertRaises(ValueError):self.run_one(s,self.a,lambda *a:self.fail())
        self.v.revoke(self.i)
        with self.assertRaises(ValueError):self.run_one(s,self.b,lambda *a:self.fail())
