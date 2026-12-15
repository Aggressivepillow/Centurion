import tempfile
import unittest
from pathlib import Path
from datetime import datetime,timezone,timedelta
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.listing_requests import start
from privacy_guardian.service_cases import ServiceCases
from privacy_guardian import listing_verification as v

class VerificationTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);self.c=DesktopCore(self.root);self.v=Vault(self.root/'identity.vault',generate_key())
        attrs={'legal_name':'Synthetic Person','emails':'test@example.invalid','phones':'5555550100'}
        self.profile=self.v.put(attrs,'self')
        self.now=datetime(2026,12,13,tzinfo=timezone.utc)
        self.ledger=self.c.exposure_ledger(self.v)
        self.url='https://spokeo.com/fictional'
        self.i=self.ledger.add(self.v,self.profile,self.c.broker('spokeo'),self.url,attrs,attested=True,now=self.now)
        self.args=(self.root,self.v,self.c.registry,self.c.delivery,self.i)
    def claim(self):
        s=ServiceCases(self.root,self.v)
        i=start(self.root,self.v,self.c.registry,self.i,confirmed=True,now=self.now)
        s.record(i,'submitted',attested=True,now=self.now)
        s.record(i,'provider_claimed',attested=True,now=self.now)
    def record(self,day,marker='explicit_listing_not_found',**kw):
        return v.record(*self.args,self.url,marker,**({'expected':self.ledger.get(self.i),'attested':True,'now':self.now+timedelta(days=day)}|kw))
    def status(self,day):
        return v.review(*self.args,now=self.now+timedelta(days=day))
    def test_repeated_absence_and_expiry(self):
        self.claim();self.record(1)
        self.assertEqual(self.status(1)['status'],'single_operator_observed_absence')
        self.record(2)
        r=self.status(2)
        self.assertEqual(r['status'],'repeated_operator_observed_absence')
        self.assertFalse(r['backend_deletion_verified'])
        self.assertEqual(self.status(31)['status'],'repeated_operator_observed_absence')
        boundary=self.status(32)
        self.assertEqual(boundary['status'],'absence_recheck_due')
        self.assertTrue(boundary['followup_is_due'])
        self.assertEqual(self.status(33)['status'],'absence_recheck_due')
    def test_blocked_resets_and_legacy_not_counted(self):
        self.claim();self.record(1);self.record(2,'access_blocked')
        self.assertEqual(self.status(2)['status'],'post_claim_listing_review_required')
        self.ledger.record(self.v,self.i,'explicit_absence',attested=True,now=self.now+timedelta(days=3))
        self.assertEqual(self.status(3)['guided_absence_checks'],0)
        self.record(4)
        self.assertEqual(self.status(4)['status'],'single_operator_observed_absence')
    def test_no_claim_and_stale_snapshot(self):
        self.record(1)
        self.assertEqual(self.status(1)['status'],'no_current_direct_completion_claim')
        prior=self.ledger.get(self.i)
        self.record(2,'inconclusive')
        with self.assertRaises(ValueError):self.record(3,expected=prior)
        with self.assertRaises(ValueError):v.record(*self.args,'https://spokeo.com/other','explicit_listing_not_found',expected=self.ledger.get(self.i),attested=True)
    def test_handoff_and_revocation(self):
        seen=[]
        self.assertTrue(v.open_original(*self.args,confirmed=True,opener=lambda u:seen.append(u) or True))
        self.assertEqual(seen,[self.url])
        self.c.set_paused(True,confirmed=True)
        with self.assertRaises(ValueError):v.open_original(*self.args,confirmed=True,opener=lambda u:self.fail())
        self.v.revoke(self.profile)
        with self.assertRaises(ValueError):self.status(1)

    def test_report_correlates_only_selected_profile(self):
        from privacy_guardian.profile_report import report
        from privacy_guardian.risk_triage import prioritize
        def read(day):
            return report(self.root,self.v,self.profile,self.c.delivery,now=self.now+timedelta(days=day))
        self.assertEqual(read(0)['listing_verification'],{'no_current_direct_completion_claim':1})
        self.claim()
        self.assertEqual(read(0)['listing_verification'],{'post_claim_listing_review_required':1})
        self.assertIn('post_claim_review',[r['code'] for r in prioritize(read(0))['items']])
        self.record(1);self.record(2)
        result=read(2)
        self.assertEqual(result['listing_verification'],{'repeated_operator_observed_absence':1})
        self.assertEqual(result['verification']['independently_verified_backend_deletions'],0)
        self.assertNotIn(self.url,str(result))
        self.assertNotIn(self.profile,str(result))
        other=self.v.put({'legal_name':'Other Synthetic Person'},'self')
        self.assertEqual(report(self.root,self.v,other,self.c.delivery,now=self.now+timedelta(days=2))['listing_verification'],{})
        self.ledger.record(self.v,self.i,'present',attested=True,now=self.now+timedelta(days=3))
        result=read(3)
        self.assertEqual(result['listing_verification'],{'presence_observed_after_claim':1})
        self.assertEqual(next(r for r in prioritize(result)['items'] if r['code']=='presence_after_claim')['priority'],'High')
        self.v.revoke(self.profile)
        with self.assertRaises(ValueError):read(3)

    def test_derived_followup_schedule(self):
        from privacy_guardian.profile_report import report
        from privacy_guardian.listing_verification import followup_rows
        def read(day):
            return followup_rows(self.root,self.v,self.c.registry,self.c.delivery,self.profile,now=self.now+timedelta(days=day))
        self.assertEqual(read(0),[])
        self.claim()
        self.assertTrue(read(0)[0]['is_due'])
        self.assertEqual(read(0)[0]['reason'],'first_guided_review')
        self.record(1)
        self.assertFalse(read(1)[0]['is_due'])
        self.assertTrue(read(2)[0]['is_due'])
        self.assertEqual(read(2)[0]['reason'],'second_guided_absence_check')
        self.record(2)
        self.assertFalse(read(2)[0]['is_due'])
        self.assertTrue(read(32)[0]['is_due'])
        self.assertEqual(read(32)[0]['reason'],'routine_absence_recheck')
        self.record(33,'access_blocked')
        self.assertFalse(read(33)[0]['is_due'])
        self.assertTrue(read(40)[0]['is_due'])
        self.assertEqual(read(40)[0]['reason'],'retry_inconclusive_review')
        self.assertEqual(report(self.root,self.v,self.profile,self.c.delivery,now=self.now+timedelta(days=40))['post_claim_followups'],{'scheduled':1,'due':1,'upcoming':0})
        other=self.v.put({'legal_name':'Other Synthetic Person'},'self')
        self.assertEqual(followup_rows(self.root,self.v,self.c.registry,self.c.delivery,other,now=self.now+timedelta(days=40)),[])
        self.v.revoke(self.profile)
        with self.assertRaises(ValueError):read(40)

    def test_followup_queue_and_read_only_background_parity(self):
        from privacy_guardian.review_queue import queue
        from privacy_guardian.review_desk import Desk
        from privacy_guardian.service_review import review
        from privacy_guardian.backup_set import digest
        self.claim()
        def check(day,expected):
            now=self.now+timedelta(days=day)
            rows=[r for r in queue(self.root,self.v,now) if r['kind']=='post_claim_followup']
            self.assertEqual(len(rows),expected)
            paths=['registry.db','identity.vault','exposures.vault','operations.db','delivery.db']
            before={p:digest(self.root/p) for p in paths}
            counts,actions=review(self.root,self.v.key,now,detailed=True)
            self.assertEqual(counts['post_claim_followup'],expected)
            self.assertEqual(actions['post_claim_followup'],expected)
            self.assertEqual(before,{p:digest(self.root/p) for p in paths})
            if rows:
                desk=Desk(self.root,self.v,self.c.registry,self.c.delivery,self.c.operations)
                snap=desk.snapshot('post_claim_followup',self.i,now=now)
                self.assertEqual(snap['actions'],())
                self.assertEqual(snap['visit'],('listing',))
            return rows
        check(0,1)
        self.record(1);check(1,0);check(2,1)
        self.record(2);check(2,0);check(32,1)
        self.v.revoke(self.profile);check(32,0)

    def test_legacy_absence_not_used_as_bound_verification(self):
        self.claim();self.record(1)
        with self.ledger.db() as db:
            for row in db.execute('SELECT id,payload FROM observations WHERE exposure_id=?',(self.i,)).fetchall():
                data=self.ledger.decode(row['id'],row['payload']);data.pop('exposure_id',None)
                db.execute('UPDATE observations SET payload=? WHERE id=?',(self.ledger.seal(row['id'],data),row['id']))
        self.assertEqual(self.status(1)['guided_absence_checks'],0)
        self.assertEqual(self.status(1)['status'],'post_claim_listing_review_required')
        self.record(2)
        self.assertEqual(self.status(2)['guided_absence_checks'],1)
        self.assertEqual(self.status(2)['status'],'single_operator_observed_absence')

    def test_large_synthetic_directory_and_sparse_claim_history(self):
        from unittest.mock import patch
        from privacy_guardian.exposure import ExposureLedger
        from privacy_guardian.profile_report import report
        from privacy_guardian.service_review import review
        from privacy_guardian.backup_set import digest
        from privacy_guardian import service_review
        attrs=self.v.get(self.profile)['attributes']
        broker=self.c.broker('spokeo')
        # More than 1,000 directory entries already seeded by DesktopCore.
        self.assertGreater(len(self.c.registry.list()),1000)
        for n in range(100):
            self.ledger.add(self.v,self.profile,broker,'https://spokeo.com/synthetic-'+str(n),attrs,attested=True,now=self.now)
        original=ExposureLedger.history
        visits=[]
        def counted(ledger,vault,i):
            visits.append(i)
            return original(ledger,vault,i)
        def read():
            return report(self.root,self.v,self.profile,self.c.delivery,now=self.now)
        with patch.object(ExposureLedger,'history',counted):
            self.assertEqual(read()['listing_verification'],{'no_current_direct_completion_claim':101})
            self.assertEqual(visits,[])
            self.claim()
            result=read()
            self.assertEqual(result['listing_verification'],{'no_current_direct_completion_claim':100,'post_claim_listing_review_required':1})
            self.assertEqual(visits,[self.i])
            visits.clear()
            rows=v.all_followup_rows(self.root,self.v,self.c.registry,self.c.delivery,now=self.now)
            self.assertEqual([r['id'] for r in rows],[self.i])
            self.assertEqual(visits,[self.i])
        before=digest(self.root/'exposures.vault')
        original_decode=service_review.observation_data
        decoded=[]
        def observation(key,eid,parent,blob):
            decoded.append(parent)
            return original_decode(key,eid,parent,blob)
        with patch.object(service_review,'observation_data',side_effect=observation):
            self.assertEqual(review(self.root,self.v.key,self.now)['post_claim_followup'],1)
        self.assertEqual(decoded,[self.i])
        self.assertEqual(digest(self.root/'exposures.vault'),before)
        with self.ledger.db() as db:
            plan=db.execute('EXPLAIN QUERY PLAN SELECT id,payload FROM observations WHERE exposure_id=? ORDER BY rowid',(self.i,)).fetchall()
            self.assertTrue(any('observations_exposure' in row[3] for row in plan))

    def test_unresolved_claim_remains_due_without_external_action(self):
        from privacy_guardian.registry import Broker
        from privacy_guardian.review_queue import queue
        from privacy_guardian.review_desk import Desk
        from privacy_guardian.service_review import review
        from privacy_guardian.profile_report import report
        self.claim()
        old=self.c.broker('spokeo')
        self.c.registry.save(Broker('spokeo','Synthetic changed','example.invalid','people_search'))
        now=self.now+timedelta(days=1)
        rows=v.followup_rows(self.root,self.v,self.c.registry,self.c.delivery,self.profile,now=now)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['status'],'correlation_unavailable')
        self.assertTrue(rows[0]['is_due'])
        self.assertNotIn(self.url,str(rows))
        desk=Desk(self.root,self.v,self.c.registry,self.c.delivery,self.c.operations)
        snap=desk.snapshot('post_claim_followup',self.i,now=now)
        self.assertEqual(snap['visit'],())
        self.assertEqual(snap['actions'],())
        with self.assertRaises(ValueError):
            desk.visit(snap,'listing',confirmed=True,now=now,opener=lambda _:self.fail())
        self.assertEqual(review(self.root,self.v.key,now)['post_claim_followup'],1)
        self.assertEqual(report(self.root,self.v,self.profile,self.c.delivery,now=now)['post_claim_followups']['due'],1)
        self.c.registry.save(old)
        self.assertEqual(v.followup_rows(self.root,self.v,self.c.registry,self.c.delivery,self.profile,now=now)[0]['status'],'post_claim_listing_review_required')
        self.v.revoke(self.profile)
        self.assertEqual(v.all_followup_rows(self.root,self.v,self.c.registry,self.c.delivery,now=now),[])
        self.assertEqual(review(self.root,self.v.key,now)['post_claim_followup'],0)
