"""Opt-in scheduled self-discovery: notify-only, bounded, revocable. Fake provider, no network."""
import json
import tempfile
import unittest
from datetime import datetime,timezone,timedelta
from pathlib import Path
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.scheduled_discovery import enroll,revoke,run_once,NAME,STATUS
from privacy_guardian.service_credentials import enroll as enroll_key
from tests.test_service_review import Fake

class ScheduledDiscoveryTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name).resolve();self.c=DesktopCore(self.root);self.secret='synthetic-discovery-passphrase'
        self.v=self.c.initialize_vault(self.secret)
        self.attrs={'legal_name':'Fictional Discovery Person','emails':'d@example.invalid','phones':'5555550100'}
        self.i=self.v.put(self.attrs,'self')
        self.now=datetime.now(timezone.utc).replace(microsecond=0)-timedelta(days=1)
        w=self.c.discovery_watch(self.v)
        self.watches=[w.add(self.i,self.c.broker(b),confirmed=True,now=self.now-timedelta(days=40)) for b in ('apollo','zoominfo')]
        self.t=[self.now];self.slept=[];self.shown=[];self.payloads=[]
    def clock(self):
        value=self.t[0];self.t[0]=value+timedelta(seconds=1);return value
    def sleep(self,seconds):
        self.slept.append(seconds);self.t[0]+=timedelta(seconds=seconds)
    def transport(self,payload,key):
        self.payloads.append((payload,key))
        domain=payload['q'].split()[0].split(':')[1]
        return json.dumps({'web':{'results':[{'url':'https://'+domain+'/fictional-new'}]}}).encode()
    def run_discovery(self,**kw):
        return run_once(self.root,backend=Fake,transport=self.transport,clock=self.clock,sleep=self.sleep,show=self.shown.append,**kw)
    def full_enroll(self,limit=3):
        enroll_key(self.root,self.secret,confirmed=True,now=self.now,backend=Fake)
        enroll(self.root,self.v,self.i,'synthetic-api-key',limit=limit,confirmed=True,billing_confirmed=True,backend=Fake,now=self.now)

    def test_tavily_limits_query_and_results_to_reviewed_broker(self):
        self.full_enroll()
        enroll(self.root,self.v,self.i,'fictional-key',limit=1,confirmed=True,billing_confirmed=True,
               backend=Fake,now=self.now,provider='tavily')
        def transport(payload,key):
            self.assertEqual(key,'fictional-key')
            self.assertEqual(payload['query'],'"Fictional Discovery Person"')
            self.assertEqual(len(payload['include_domains']),1)
            self.assertFalse(payload['include_answer'])
            domain=payload['include_domains'][0]
            return json.dumps({'results':[{'url':'https://'+domain+'/synthetic-page'},
                                           {'url':'https://unrelated.invalid/synthetic-page'}]}).encode()
        status=run_once(self.root,backend=Fake,transport=transport,clock=self.clock,sleep=self.sleep,show=self.shown.append)
        self.assertEqual((status['provider'],status['searches'],status['new_candidates']),('tavily',1,1))

    def test_provider_refusal_stops_the_batch(self):
        from privacy_guardian.search_api import SearchRefused
        self.full_enroll()
        def transport(*args):
            raise SearchRefused('synthetic quota response')
        status=run_once(self.root,backend=Fake,transport=transport,clock=self.clock,sleep=self.sleep)
        self.assertEqual((status['searches'],status['failed'],status['problem']),(1,1,'provider_refused'))
        self.assertEqual(self.slept,[])

    def test_prior_absence_alert_does_not_record_presence(self):
        self.full_enroll()
        ledger=self.c.exposure_ledger(self.v)
        for b in ('apollo','zoominfo'):
            broker=self.c.broker(b)
            i=ledger.add(self.v,self.i,broker,'https://'+broker.domain+'/fictional-new',self.attrs,attested=True,now=self.now)
            ledger.record(self.v,i,'explicit_absence',attested=True,now=self.now)
        result=self.run_discovery()
        self.assertEqual((result['new_candidates'],result['possible_returns']),(0,2))
        self.assertIn('previously absent',self.shown[0])
        self.assertEqual(ledger.get(i)['state'],'operator_observed_absent')

    def test_off_by_default(self):
        self.assertEqual(self.run_discovery()['status'],'not_enrolled')
        self.assertEqual(self.payloads,[])

    def test_discovery_silence(self):
        from privacy_guardian.monitoring import DEFAULTS,save
        save(self.root,dict(DEFAULTS,discovery=False))
        self.full_enroll()
        self.assertEqual(self.run_discovery()['new_candidates'],2)
        self.assertEqual(self.shown,[])

    def test_requires_both_confirmations(self):
        with self.assertRaises(ValueError):enroll(self.root,self.v,self.i,'k',confirmed=True,backend=Fake)
        with self.assertRaises(ValueError):enroll(self.root,self.v,self.i,'k',billing_confirmed=True,backend=Fake)
        self.assertFalse((self.root/NAME).exists())

    def test_notify_only_bounded_and_spaced(self):
        self.full_enroll(limit=5)
        self.assertNotIn(b'synthetic-api-key',(self.root/NAME).read_bytes())
        result=self.run_discovery()
        self.assertEqual((result['status'],result['searches'],result['failed'],result['new_candidates']),('ok',2,0,2))
        self.assertEqual(self.slept,[61])
        # Only the name and broker domain are sent, as in the manual search.
        for payload,key in self.payloads:
            self.assertEqual(key,'synthetic-api-key')
            self.assertIn('Fictional Discovery Person',payload['q'])
            for field in ('d@example.invalid','5555550100'):self.assertNotIn(field,json.dumps(payload))
        self.assertEqual(len(self.shown),1);self.assertIn('2 new unverified candidate',self.shown[0])
        # Nothing recorded: no exposures, watches still due, no results or URLs on disk.
        self.assertFalse((self.root/'exposures.vault').exists() and self.c.exposure_ledger(self.v).list(self.v))
        self.assertTrue(all(r['due'] for r in self.c.discovery_watch(self.v).list(self.t[0])))
        text=(self.root/STATUS).read_text()
        self.assertNotIn('fictional-new',text);self.assertNotIn('Fictional',text)

    def test_limit_pause_revocation_and_expiry(self):
        self.full_enroll(limit=1)
        self.assertEqual(self.run_discovery()['searches'],1)
        self.c.set_paused(True,confirmed=True)
        before=len(self.payloads)
        self.assertEqual(self.run_discovery()['status'],'unavailable');self.assertEqual(len(self.payloads),before)
        self.c.set_paused(False,confirmed=True)
        self.v.revoke(self.i)
        self.assertEqual(self.run_discovery()['status'],'unavailable');self.assertEqual(len(self.payloads),before)
        revoke(self.root,confirmed=True)
        self.assertEqual(self.run_discovery()['status'],'not_enrolled')

    def test_expired_enrollment(self):
        self.full_enroll()
        self.t[0]=self.now+timedelta(days=31)
        self.assertEqual(self.run_discovery()['status'],'unavailable');self.assertEqual(self.payloads,[])



    def test_revoked_while_waiting(self):
        enroll_key(self.root,self.secret,confirmed=True,backend=Fake,now=self.now)
        enroll(self.root,self.v,self.i,'fake',confirmed=True,billing_confirmed=True,backend=Fake,now=self.now)
        self.sleep=lambda _:revoke(self.root,confirmed=True)
        self.assertEqual(self.run_discovery()['status'],'unavailable')
        self.assertEqual(len(self.payloads),1)
if __name__=='__main__':
    unittest.main()
