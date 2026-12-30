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

    def test_expanded_watch_requires_new_consent_and_fresh_canonical_domain(self):
        from privacy_guardian.discovery_workbench import routes
        now=datetime(2026,12,28,tzinfo=timezone.utc)
        brokers={b.domain:b for b in routes(self.c.registry,today=now.date(),include_reviewed_email=True)}
        self.assertIn('courtrecords.us',brokers)
        self.assertNotIn('pennsylvaniacourtrecords.us',brokers)
        b=brokers['clay.com']
        old=self.w.add(self.i,b,confirmed=True,now=now)
        self.assertNotIn(old,Session(self.root,self.v,self.c.registry,self.i,confirmed=True,now=now).tasks)
        self.w.remove(old,profile_id=self.i,confirmed=True,expected=self.w.get(old))
        selected=[(b.id,b.domain,b.interval_days)]
        r=self.w.add_batch(self.i,self.c.registry,selected,confirmed=True,reviewed_search=True,now=now)
        i,=r['watch_ids']
        s=Session(self.root,self.v,self.c.registry,self.i,confirmed=True,now=now)
        self.assertEqual(s.guard(i,now),b)
        with self.assertRaises(ValueError):s.guard(i,now+timedelta(days=100))
        self.v.pilot('Manual',confirmed=True)
        data=self.w.get(i)
        def record():return self.w.record_public(i,self.i,self.c.registry,'no_results',confirmed=True,expected=data,now=now)
        with self.assertRaises(ValueError):record()
        self.v.pilot('Automatic',confirmed=True)
        self.c.set_paused(True,confirmed=True)
        with self.assertRaises(ValueError):record()
        self.c.set_paused(False,confirmed=True)
        record()
        with self.assertRaises(ValueError):record()
        self.assertEqual(self.w.history(i,self.i)['events'][0]['method'],'public_index')
        self.assertFalse(self.w.history(i,self.i)['removal_verified'])
        self.assertEqual(self.c.exposure_ledger(self.v).list(self.v),[])

    def test_reviewed_email_search_batches_and_limits(self):
        from privacy_guardian.discovery_workbench import routes
        from privacy_guardian.autopilot import rotate
        now=datetime(2026,12,28,tzinfo=timezone.utc)
        domains={b.domain for b in routes(self.c.registry,today=now.date())}
        reviewed=[b for b in routes(self.c.registry,today=now.date(),include_reviewed_email=True) if b.domain not in domains][:20]
        self.assertEqual(len(reviewed),20)
        profile=self.v.put({'legal_name':'Synthetic Two'},'self')
        self.w.add_batch(profile,self.c.registry,[(b.id,b.domain,b.interval_days) for b in reviewed],
                         confirmed=True,reviewed_search=True,now=now)
        sent=[]
        def transport(payload,key):
            sent.append(payload['q'].split()[0])
            return b'{"web":{"results":[]}}'
        for offset in range(4):
            at=now+timedelta(days=offset)
            s=Session(self.root,self.v,self.c.registry,profile,confirmed=True,now=at)
            self.assertEqual(len(s.items()),20)
            for n,item in enumerate(rotate(s.items(),5,at)):
                s.run_one(item['id'],'fake',confirmed=True,billing_confirmed=True,transport=transport,now=at+timedelta(minutes=n))
            s.close()
        self.assertEqual(set(sent),{'site:'+b.domain for b in reviewed})
        self.assertEqual(len(sent),20)
