import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from datetime import datetime,timezone,timedelta
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.guided_review import Session

class GuidedTests(unittest.TestCase):
    def setUp(self):
        t=TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name)
        self.c=DesktopCore(self.root);self.v=Vault(self.root/'identity.vault',generate_key())
        self.i=self.v.put({'legal_name':'Synthetic Person'},'self')
        self.now=datetime(2026,12,14,tzinfo=timezone.utc)
    def session(self):
        return Session(self.root,self.v,self.c.registry,self.i,confirmed=True,now=self.now)
    def test_due_first_and_no_implicit_enrollment(self):
        watch=self.c.discovery_watch(self.v)
        w=watch.add(self.i,self.c.broker('apollo'),confirmed=True,now=self.now-timedelta(days=1))
        s=self.session();self.assertEqual(s.items()[0]['id'],'apollo')
        self.assertLessEqual(len(s.items()),5)
        self.assertEqual(len(watch.list(self.now)),1)
        with self.assertRaises(ValueError):s.record('apollo','no_results',attested=True,now=self.now)
        seen=[]
        self.assertTrue(s.launch('apollo','google',confirmed=True,now=self.now,opener=lambda u:seen.append(u) or True))
        self.assertEqual(len(seen),1)
        result=s.record('apollo','no_results',attested=True,now=self.now)
        self.assertFalse(result['removal_verified']);self.assertFalse(result['exposure_verified'])
        self.assertEqual(watch.get(w)['last_outcome'],'no_results')
        self.assertEqual(self.c.exposure_ledger(self.v).list(self.v),[])
        with self.assertRaises(ValueError):s.record('apollo','deferred',attested=True,now=self.now)
    def test_defer_and_revocation(self):
        s=self.session();bid=s.items()[0]['id']
        with self.assertRaises(ValueError):s.record(bid,'deferred',now=self.now)
        s.record(bid,'deferred',attested=True,now=self.now)
        self.assertEqual(len(self.c.discovery_watch(self.v).list(self.now)),1)
        other=s.items()[1]['id'];self.v.revoke(self.i)
        with self.assertRaises(ValueError):s.launch(other,'google',confirmed=True,now=self.now,opener=lambda u:self.fail())
    def test_stale_watch(self):
        watch=self.c.discovery_watch(self.v)
        w=watch.add(self.i,self.c.broker('apollo'),confirmed=True,now=self.now-timedelta(days=1))
        s=self.session();watch.record(w,'deferred',attested=True,now=self.now)
        with self.assertRaises(ValueError):s.launch('apollo','google',confirmed=True,now=self.now,opener=lambda u:self.fail())

    def test_due_pattern_priority_and_profile_report(self):
        from privacy_guardian.discovery_workbench import due_group
        from privacy_guardian.profile_report import report
        from privacy_guardian.risk_triage import prioritize
        from privacy_guardian.review_queue import queue
        watch=self.c.discovery_watch(self.v)
        older=self.now-timedelta(days=40)
        a=watch.add(self.i,self.c.broker('apollo'),confirmed=True,now=older)
        watch.record(a,'no_results',attested=True,now=older)
        b=watch.add(self.i,self.c.broker('zoominfo'),confirmed=True,now=self.now-timedelta(days=10))
        watch.record(b,'no_results',attested=True,now=self.now-timedelta(days=10))
        watch.record(b,'potential_match',attested=True,now=self.now-timedelta(days=8))
        before=watch.get(b)
        s=self.session()
        self.assertEqual(s.items()[0]['id'],'zoominfo')
        self.assertEqual(due_group(self.root,self.v,self.c.registry,self.i,now=self.now,include_research=True)[0],'zoominfo')
        rows=queue(self.root,self.v,self.now)
        self.assertEqual(rows[0]['id'],b)
        self.assertEqual(rows[0]['state'],'potential_match')
        self.assertEqual(next(row for row in rows if row['id']==a)['state'],'no_results')
        from privacy_guardian.review_desk import Desk
        desk=Desk(self.root,self.v,self.c.registry,self.c.delivery,self.c.operations)
        snap=desk.snapshot('discovery_review',b,now=self.now)
        self.assertEqual(snap['item'],rows[0])
        self.assertEqual(snap['visit'],('google','bing'))
        data=report(self.root,self.v,self.i,self.c.delivery,now=self.now)
        self.assertEqual(data['discovery_patterns']['potential_match_after_no_results'],1)
        self.assertEqual(data['discovery_patterns']['due_potential_match'],1)
        row=next(x for x in prioritize(data)['items'] if x['code']=='possible_reappearance')
        self.assertEqual(row['priority'],'Medium')
        self.assertEqual(watch.get(b),before)
        other=self.v.put({'legal_name':'Other Synthetic Person'},'self')
        self.assertEqual(report(self.root,self.v,other,self.c.delivery,now=self.now)['discovery_patterns'],{})

    def test_listing_priority_does_not_accelerate_or_cross_profiles(self):
        from privacy_guardian.discovery_workbench import due_group
        self.v.put({'legal_name':'Unused Synthetic Person'},'self')
        other=self.v.put({'legal_name':'Other Synthetic','emails':'other@example.invalid','phones':'5555550101'},'self')
        # Replace the selected fixture with a corroboratable self profile.
        self.i=self.v.put({'legal_name':'Synthetic Owner','emails':'owner@example.invalid','phones':'5555550100'},'self')
        w=self.c.discovery_watch(self.v)
        old=self.now-timedelta(days=40)
        a=w.add(self.i,self.c.broker('apollo'),confirmed=True,now=old)
        b=w.add(self.i,self.c.broker('zoominfo'),confirmed=True,now=self.now-timedelta(days=1))
        c=w.add(self.i,self.c.broker('spokeo'),confirmed=True,now=self.now+timedelta(days=1))
        ledger=self.c.exposure_ledger(self.v)
        for profile,bid,attrs in (
            (self.i,'zoominfo',{'legal_name':'Synthetic Owner','emails':'owner@example.invalid','phones':'5555550100'}),
            (self.i,'spokeo',{'legal_name':'Synthetic Owner','emails':'owner@example.invalid','phones':'5555550100'}),
            (other,'apollo',{'legal_name':'Other Synthetic','emails':'other@example.invalid','phones':'5555550101'})):
            broker=self.c.broker(bid)
            i=ledger.add(self.v,profile,broker,'https://'+broker.domain+'/synthetic',attrs,attested=True,now=old)
            ledger.record(self.v,i,'explicit_absence',attested=True,now=old+timedelta(days=1))
            ledger.record(self.v,i,'present',attested=True,now=old+timedelta(days=2))
        before={i:w.get(i) for i in (a,b,c)}
        items=self.session().items()
        self.assertEqual(items[0]['id'],'zoominfo')
        self.assertEqual(items[0]['reason'],'Recorded listing recurrence')
        self.assertNotIn('spokeo',[x['id'] for x in items])
        self.assertEqual(due_group(self.root,self.v,self.c.registry,self.i,now=self.now,include_research=True),['zoominfo','apollo'])
        self.assertEqual(before,{i:w.get(i) for i in (a,b,c)})

    def test_guided_selection_skips_changed_broker_identity(self):
        from privacy_guardian.registry import Broker
        from privacy_guardian.discovery_workbench import due_group
        w=self.c.discovery_watch(self.v)
        w.add(self.i,Broker('apollo','Synthetic changed','example.invalid','professional'),confirmed=True,now=self.now)
        self.assertNotIn('apollo',[r['id'] for r in self.session().items()])
        self.assertNotIn('apollo',due_group(self.root,self.v,self.c.registry,self.i,now=self.now,include_research=True))
