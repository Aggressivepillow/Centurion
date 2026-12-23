import tempfile
import unittest
from pathlib import Path
from datetime import datetime,timezone,timedelta
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.review_desk import Desk
from privacy_guardian.service_cases import ServiceCases

class DeskTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);self.c=DesktopCore(self.root);self.v=Vault(self.root/'identity.vault',generate_key())
        self.attrs={'legal_name':'Synthetic Person','emails':'test@example.invalid','phones':'5555550100'}
        self.profile=self.v.put(self.attrs,'self')
        self.now=datetime(2026,12,13,tzinfo=timezone.utc)
        self.d=Desk(self.root,self.v,self.c.registry,self.c.delivery,self.c.operations)
    def watch(self):
        return self.c.discovery_watch(self.v).add(self.profile,self.c.broker('apollo'),confirmed=True,now=self.now)
    def test_watch_review_persistent_and_no_submission(self):
        i=self.watch();r=self.d.snapshot('discovery_review',i,now=self.now)
        seen=[]
        self.d.visit(r,'google',confirmed=True,now=self.now,opener=lambda u:seen.append(u) or True)
        self.assertEqual(len(seen),1)
        self.assertIn('discovery_review',[x['kind'] for x in self.d.items(self.now)])
        self.d.record(r,'reviewed',attested=True,now=self.now)
        self.assertEqual(self.d.items(self.now),[])
        self.assertEqual(self.c.delivery.list(),[])
        self.assertEqual(self.c.discovery_watch(self.v).get(i)['last_outcome'],'reviewed')
        with self.assertRaises(ValueError):self.d.record(r,'reviewed',attested=True,now=self.now)
    def test_listing_restrictions(self):
        l=self.c.exposure_ledger(self.v)
        i=l.add(self.v,self.profile,self.c.broker('apollo'),'https://apollo.io/fictional',self.attrs,attested=True,now=self.now)
        now=self.now+timedelta(days=30)
        r=self.d.snapshot('listing_review',i,now=now)
        with self.assertRaises(ValueError):self.d.record(r,'explicit_absence',attested=True,now=now)
        self.d.record(r,'blocked',attested=True,now=now)
        self.assertEqual(l.get(i)['state'],'review_required')
        self.assertFalse(self.d.items(now))
    def test_email_uncertainty_and_legacy(self):
        i=self.c.delivery.reserve(self.profile,'apollo-privacy',now=self.now)
        r=self.d.snapshot('email_review',i,now=self.now)
        self.assertEqual(r['actions'],());self.assertEqual(r['label'],'Apollo')
        self.assertEqual([self.d.name(item,self.now) for item in self.d.items(self.now)],['Apollo'])
        self.c.delivery.finish(i,'smtp_accepted',now=self.now)
        self.c.operations.start('peopleconnect-suppression',now=self.now)
        self.c.operations.record('peopleconnect-suppression','record_submitted',attested=True,now=self.now)
        now=self.now+timedelta(days=14)
        r=self.d.snapshot('email_review',i,now=now)
        self.d.record(r,'acknowledged',attested=True,now=now)
        m=self.d.snapshot('manual_request','peopleconnect-suppression',now=now)
        self.assertIn('unattributed',m['label'])
        self.d.record(m,'record_completion_claim',attested=True,now=now)
        self.assertEqual(self.d.items(now),[])
    def test_service_and_revoked(self):
        s=ServiceCases(self.root,self.v);i=s.add(self.profile,'website','https://example.invalid/fictional',confirmed=True,now=self.now)
        r=self.d.snapshot('privacy_service_review',i,now=self.now)
        with self.assertRaises(ValueError):self.d.record(r,'observed_listing_absent',attested=True,now=self.now)
        self.d.record(r,'review_required',attested=True,now=self.now)
        self.assertEqual(s.get(i)['state'],'review_required')
        w=self.watch();r=self.d.snapshot('discovery_review',w,now=self.now)
        self.v.revoke(self.profile)
        with self.assertRaises(ValueError):self.d.record(r,'reviewed',attested=True,now=self.now)
    def test_pause_and_changed_snapshot(self):
        i=self.watch();r=self.d.snapshot('discovery_review',i,now=self.now)
        self.c.set_paused(True,confirmed=True)
        with self.assertRaises(ValueError):self.d.visit(r,'google',confirmed=True,now=self.now,opener=lambda u:self.fail())
        with self.assertRaises(ValueError):self.d.record(r,'deferred',now=self.now)
        self.c.discovery_watch(self.v).record(i,'deferred',attested=True,now=self.now)
        with self.assertRaises(ValueError):self.d.record(r,'reviewed',attested=True,now=self.now+timedelta(days=7))

    def test_queue_priority_and_due_filter(self):
        ledger=self.c.exposure_ledger(self.v)
        broker=self.c.broker('apollo')
        self.watch()
        recurring=ledger.add(self.v,self.profile,broker,'https://apollo.io/recurring',self.attrs,attested=True,now=self.now)
        ledger.record(self.v,recurring,'explicit_absence',attested=True,now=self.now)
        ledger.record(self.v,recurring,'present',attested=True,now=self.now)
        future=ledger.add(self.v,self.profile,broker,'https://apollo.io/future',self.attrs,attested=True,now=self.now+timedelta(days=1))
        reserved=self.c.delivery.reserve(self.profile,'apollo-privacy',now=self.now)
        revoked_profile=self.v.put({'legal_name':'Another Synthetic Person'},'self')
        revoked=self.c.delivery.reserve(revoked_profile,'apollo-privacy',now=self.now)
        self.v.revoke(revoked_profile)
        before=self.d.items(self.now)
        self.assertNotIn(recurring,[x['id'] for x in before])
        self.assertIn(recurring,[x['id'] for x in self.d.items(self.now+timedelta(days=1))])
        rows=self.d.items(self.now+timedelta(days=30))
        self.assertEqual([x['kind'] for x in rows],['authorization_review','email_review','listing_review','discovery_review'])
        self.assertEqual([x['id'] for x in rows[:3]],[revoked,reserved,recurring])
        self.assertNotIn(future,[x['id'] for x in rows])
        self.assertEqual(ledger.get(recurring)['state'],'observed_recurrence')
        self.assertEqual(self.d.snapshot('authorization_review',revoked,now=self.now)['actions'],())
        self.assertEqual(self.d.snapshot('email_review',reserved,now=self.now)['actions'],())

    def test_priority_stable_oldest_first_within_class(self):
        from privacy_guardian.review_queue import order_key
        rows=[
            {'kind':'discovery_review','state':'active','due':'2026-12-13','id':'b'},
            {'kind':'discovery_review','state':'active','due':'2026-12-13','id':'a'},
            {'kind':'listing_review','state':'observed_present','due':'2026-12-12','id':'c'},
        ]
        self.assertEqual([r['id'] for r in sorted(rows,key=order_key)],['c','a','b'])

    def test_discovery_outcomes_and_pattern_priority(self):
        w=self.c.discovery_watch(self.v)
        i=self.watch()
        other=self.v.put({'legal_name':'Other Synthetic'},'self')
        j=w.add(other,self.c.broker('apollo'),confirmed=True,now=self.now)
        r=self.d.snapshot('discovery_review',i,now=self.now)
        self.assertIn('no_results',r['actions'])
        self.assertIn('paywalled',r['actions'])
        self.assertIn('potential_match',r['actions'])
        self.d.record(r,'no_results',attested=True,now=self.now)
        w.record(i,'potential_match',attested=True,now=self.now+timedelta(days=1))
        w.record(j,'potential_match',attested=True,now=self.now)
        rows=self.d.items(self.now+timedelta(days=8))
        self.assertEqual([r['id'] for r in rows],[i,j])
        self.assertIn('potential match after no results',self.d.snapshot('discovery_review',i,now=self.now+timedelta(days=8))['label'])
        self.assertEqual(self.c.delivery.list(),[])
