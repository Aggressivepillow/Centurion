import tempfile
import unittest
from pathlib import Path
from datetime import date
from urllib.parse import urlsplit,parse_qs
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian import discovery_workbench as w

class WorkbenchTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);self.c=DesktopCore(self.root)
        self.v=Vault(self.root/'identity.vault',generate_key())
        self.i=self.v.put({'legal_name':'Synthetic Subject','emails':'private@example.invalid','phones':'5555550100'},'self')
        self.today=date(2026,12,21)
        self.args=(self.root,self.v,self.c.registry,self.i)
        self.ids=[b.id for b in w.routes(self.c.registry,today=self.today) if b.domain in ('apollo.io','zoominfo.com')]
    def test_group_search_minimizes_disclosure(self):
        urls=[]
        self.assertTrue(w.group_search(*self.args,self.ids,confirmed=True,today=self.today,opener=lambda u:urls.append(u) or True))
        q=parse_qs(urlsplit(urls[0]).query)['q'][0]
        self.assertIn('"Synthetic Subject"',q);self.assertIn('site:apollo.io',q);self.assertIn('site:zoominfo.com',q)
        self.assertNotIn('private@example.invalid',q)
        self.assertNotIn('5555550100',q)
        self.assertFalse((self.root/'exposures.vault').exists())
    def test_candidate_validation_and_no_persistence(self):
        r=w.candidates(*self.args,self.ids,'https://apollo.io/fictional\nhttps://apollo.io/fictional\nhttps://evil.invalid/record\nhttps://apollo.io/record?q=private\nhttps://apollo.io/',today=self.today)
        self.assertEqual(len(r['candidates']),1);self.assertEqual(r['rejected_count'],3)
        self.assertFalse(r['exposure_verified'])
        self.assertFalse((self.root/'exposures.vault').exists())
        self.assertTrue(w.open_candidate(*self.args,r['candidates'][0]['broker_id'],r['candidates'][0]['url'],confirmed=True,today=self.today,opener=lambda u:True))
    def test_explicit_consent_and_revocation(self):
        with self.assertRaises(ValueError):w.group_search(*self.args,self.ids,today=self.today,opener=lambda u:self.fail())
        self.v.revoke(self.i)
        with self.assertRaises(ValueError):w.group_search(*self.args,self.ids,confirmed=True,today=self.today,opener=lambda u:self.fail())
    def test_watch_enrollment_dedup(self):
        a=w.enroll_watches(*self.args,self.ids,confirmed=True,today=self.today)
        b=w.enroll_watches(*self.args,self.ids,confirmed=True,today=self.today)
        self.assertEqual(a,b)
        self.assertEqual(len(self.c.discovery_watch(self.v).list()),2)
        self.assertEqual(a['external_requests'],0)
    def test_bounds_stale_and_pause(self):
        self.assertEqual(w.routes(self.c.registry,today=date(2027,4,1)),[])
        with self.assertRaises(ValueError):w.candidates(*self.args,self.ids,'https://apollo.io/fictional\n'*31,today=self.today)
        self.c.set_paused(True,confirmed=True)
        with self.assertRaises(ValueError):w.enroll_watches(*self.args,self.ids,confirmed=True,today=self.today)

    def test_candidate_to_exposure(self):
        from datetime import datetime,timezone,timedelta
        from privacy_guardian.exposure import ExposureLedger
        bid=next(b.id for b in w.routes(self.c.registry,today=self.today) if b.domain=='apollo.io')
        url='https://apollo.io/fictional'
        text='Synthetic Subject private@example.invalid 555-555-0100'
        now=datetime(2026,12,21,tzinfo=timezone.utc)
        def record(value,**kwargs):
            return w.record_candidate(*self.args,bid,url,value,**({'confirmed':True,'today':self.today,'now':now}|kwargs))
        self.assertIsNone(record('Synthetic Subject')['id'])
        self.assertFalse((self.root/'exposures.vault').exists())
        r=record(text);i=r['id']
        self.assertEqual(r['state'],'observed_present')
        self.assertFalse(r['source_authenticated'])
        l=ExposureLedger(self.root/'exposures.vault',self.v.key)
        self.assertEqual(record(text)['id'],i)
        self.assertEqual(len(l.list(self.v)),1)
        l.record(self.v,i,'explicit_absence',attested=True,now=now+timedelta(days=1))
        with self.assertRaises(ValueError):record(text)
        self.assertEqual(record(text,now=now+timedelta(days=2))['state'],'observed_recurrence')
        raw=(self.root/'exposures.vault').read_bytes()
        self.assertNotIn(text.encode(),raw);self.assertNotIn(b'private@example.invalid',raw)
    def test_candidate_conflicts_and_authorization(self):
        bid=next(b.id for b in w.routes(self.c.registry,today=self.today) if b.domain=='apollo.io')
        text='Synthetic Subject private@example.invalid 555-555-0100 other@example.invalid'
        args=(*self.args,bid,'https://apollo.io/fictional',text)
        with self.assertRaises(ValueError):w.record_candidate(*args,today=self.today)
        self.assertIsNone(w.record_candidate(*args,confirmed=True,today=self.today)['id'])
        self.v.revoke(self.i)
        with self.assertRaises(ValueError):w.record_candidate(*args,confirmed=True,today=self.today)

    def test_research_scope_is_separate_and_corroborated(self):
        self.today=date(2026,12,21)
        from privacy_guardian.planning import ROUTES
        from privacy_guardian.discovery_session import Session
        from privacy_guardian.discovery_workbench import routes
        from datetime import datetime,timezone
        default={b.domain for b in routes(self.c.registry,today=self.today)}
        expanded={b.domain for b in routes(self.c.registry,today=self.today,include_research=True)}
        from privacy_guardian.research_handoff import LEADS,lead,RESEARCH_DATE
        registered={b.domain for b in self.c.registry.list()}
        permitted={d for d in LEADS if 0<=(self.today-date.fromisoformat(lead(d)['research_date'])).days<=90}
        if 0<=(self.today-RESEARCH_DATE).days<=90:permitted.update(w.SEARCH_ONLY)
        self.assertEqual(expanded-default,(permitted & registered)-default)
        self.assertIn('spokeo.com',expanded-default)
        self.assertNotIn('spokeo.com',{b.domain for b in routes(self.c.registry,today=date(2026,12,13),include_research=True)})
        self.assertNotIn('spokeo.com',ROUTES)
        with self.assertRaises(ValueError):w.group_search(*self.args,['spokeo'],confirmed=True,today=self.today,opener=lambda u:self.fail())
        seen=[]
        self.assertTrue(w.group_search(*self.args,['spokeo'],confirmed=True,today=self.today,include_research=True,opener=lambda u:seen.append(u) or True))
        self.assertIn('site:spokeo.com',parse_qs(urlsplit(seen[0]).query)['q'][0])
        url='https://spokeo.com/fictional'
        r=w.candidates(*self.args,['spokeo'],url,today=self.today,include_research=True)
        self.assertEqual(len(r['candidates']),1)
        r=w.record_candidate(*self.args,'spokeo',url,'Synthetic Subject private@example.invalid 555-555-0100',confirmed=True,today=self.today,include_research=True)
        self.assertIsNotNone(r['id'])
        self.assertEqual(self.c.removal_plan(self.v)[0]['recommended_action'],'review_official_form')
        self.assertEqual(self.c.delivery.list(),[])
    def test_free_due_group_uses_current_profile_and_expiry(self):
        from datetime import datetime,timezone,timedelta
        now=datetime(2026,12,21,tzinfo=timezone.utc)
        watch=self.c.discovery_watch(self.v)
        for bid in ('spokeo','nuwber','apollo'):
            watch.add(self.i,self.c.broker(bid),confirmed=True,now=now-timedelta(days=1))
        other=self.v.put({'legal_name':'Synthetic Other'},'self')
        watch.add(other,self.c.broker('beenverified'),confirmed=True,now=now-timedelta(days=2))
        self.assertEqual(w.due_group(*self.args,now=now),['apollo'])
        self.assertEqual(set(w.due_group(*self.args,now=now,include_research=True)),{'spokeo','nuwber','apollo'})
        self.assertEqual(w.due_group(*self.args,now=now+timedelta(days=120),include_research=True),[])
        self.assertEqual(len(watch.list(now)),4)
        self.v.revoke(self.i)
        with self.assertRaises(ValueError):w.due_group(*self.args,now=now,include_research=True)

    def test_search_only_domain_without_submission(self):
        from privacy_guardian.planning import ROUTES
        seen=[]
        self.assertTrue(w.group_search(*self.args,['whitepages','family-tree-now'],confirmed=True,today=self.today,include_research=True,opener=lambda u:seen.append(u) or True))
        self.assertNotIn('familytreenow.com',ROUTES)
        r=w.record_candidate(*self.args,'family-tree-now','https://familytreenow.com/fictional','Synthetic Subject private@example.invalid 555-555-0100',confirmed=True,today=self.today,include_research=True)
        self.assertIsNotNone(r['id'])
        self.assertEqual(self.c.removal_plan(self.v)[0]['recommended_action'],'research_procedure')
        self.assertEqual(self.c.delivery.list(),[])

    def test_enrollment_preview_matches_batch_identity_rules(self):
        from datetime import datetime,timezone
        from privacy_guardian.registry import Broker
        now=datetime(2026,12,21,tzinfo=timezone.utc)
        watch=self.c.discovery_watch(self.v)
        broker=self.c.broker('apollo')
        def state():
            return dict((b.id,s) for b,s in w.enrollment_preview(self.v,self.c.registry,watch,self.i,now=now))['apollo']
        self.assertEqual(state(),'not_enrolled')
        other=self.v.put({'legal_name':'Other Synthetic'},'self')
        watch.add(other,broker,confirmed=True,now=now)
        self.assertEqual(state(),'not_enrolled')
        changed=Broker('apollo','Synthetic changed','example.invalid','professional')
        i=watch.add(self.i,changed,confirmed=True,now=now)
        self.assertEqual(state(),'alias_conflict')
        with self.assertRaises(ValueError):
            watch.add_batch(self.i,self.c.registry,[(broker.id,broker.domain,broker.interval_days)],confirmed=True,now=now)
        watch.remove(i,confirmed=True)
        watch.add(self.i,broker,confirmed=True,now=now)
        self.assertEqual(state(),'already_enrolled')
        self.v.revoke(self.i)
        with self.assertRaises(ValueError):state()
