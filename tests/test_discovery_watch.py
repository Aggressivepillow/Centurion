import tempfile
import unittest
from pathlib import Path
from datetime import datetime,timezone,timedelta
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.review_queue import queue
from privacy_guardian.backup_set import check_db
from privacy_guardian.registry import Broker
from cryptography.exceptions import InvalidTag

class WatchTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);self.c=DesktopCore(self.root)
        self.v=Vault(self.root/'identity.vault',generate_key())
        self.i=self.v.put({'legal_name':'Synthetic Person'},'self')
        self.w=self.c.discovery_watch(self.v);self.b=self.c.broker('apollo')
        self.now=datetime(2026,12,13,tzinfo=timezone.utc)
    def add(self):
        return self.w.add(self.i,self.b,confirmed=True,now=self.now)
    def test_enroll_and_schedule(self):
        i=self.add();self.assertEqual(i,self.add())
        self.assertTrue(self.w.list(self.now)[0]['due'])
        self.assertEqual(queue(self.root,self.v,self.now)[0]['kind'],'discovery_review')
        with self.assertRaises(ValueError):self.w.record(i,'reviewed',now=self.now)
        self.w.record(i,'reviewed',attested=True,now=self.now)
        self.assertFalse(self.w.list(self.now)[0]['due'])
        self.assertTrue(self.w.list(self.now+timedelta(days=30))[0]['due'])
        self.assertEqual(self.c.exposure_ledger(self.v).list(self.v),[])
    def test_launch_and_pause(self):
        i=self.add();urls=[]
        self.assertTrue(self.w.launch(i,self.c.registry,confirmed=True,opener=lambda u:urls.append(u) or True))
        self.assertIn('apollo.io',urls[0])
        self.assertTrue(self.w.list(self.now)[0]['due'])
        self.c.set_paused(True,confirmed=True)
        with self.assertRaises(ValueError):self.w.launch(i,self.c.registry,confirmed=True,opener=lambda _:self.fail())
    def test_revocation_and_removal(self):
        i=self.add();self.v.revoke(self.i)
        self.assertFalse(self.w.list(self.now)[0]['due'])
        self.assertEqual(queue(self.root,self.v,self.now),[])
        with self.assertRaises(ValueError):self.w.record(i,'reviewed',attested=True,now=self.now)
        self.assertTrue(self.w.remove(i,confirmed=True))
    def test_domain_change(self):
        i=self.add();self.c.registry.save(Broker('apollo','Synthetic changed','example.invalid','professional'))
        with self.assertRaises(ValueError):self.w.launch(i,self.c.registry,confirmed=True,opener=lambda _:self.fail())
    def test_encryption_and_backup_integrity(self):
        self.add();p=self.root/'exposures.vault'
        self.assertNotIn(b'apollo.io',p.read_bytes())
        check_db(p,self.v.key,True)
        with self.w.ledger.db() as db:db.execute("UPDATE discovery_watch SET payload=zeroblob(length(payload))")
        with self.assertRaises((ValueError,InvalidTag)):check_db(p,self.v.key,True)

    def test_review_time_and_stale_snapshot(self):
        i=self.add();before=self.w.get(i)
        with self.assertRaises(ValueError):
            self.w.record(i,'reviewed',attested=True,now=self.now-timedelta(seconds=1))
        due=self.w.record(i,'reviewed',attested=True,now=self.now,expected=before)
        self.assertEqual(self.w.list(self.now)[0]['last_review'],self.now.isoformat(timespec='microseconds'))
        for time in (self.now,self.now-timedelta(days=1)):
            with self.assertRaises(ValueError):
                self.w.record(i,'deferred',attested=True,now=time)
        with self.assertRaises(ValueError):
            self.w.record(i,'deferred',attested=True,now=self.now+timedelta(days=1),expected=before)
        self.assertEqual(self.w.get(i)['next_review'],due)
        next_time=self.now+timedelta(days=1)
        self.assertEqual(self.w.record(i,'blocked',attested=True,now=next_time),
                         (next_time+timedelta(days=7)).isoformat(timespec='microseconds'))

    def test_legacy_review_timestamp(self):
        i=self.add()
        self.w.record(i,'reviewed',attested=True,now=self.now)
        data=self.w.get(i);del data['last_review']
        with self.w.ledger.db() as db:
            db.execute('UPDATE discovery_watch SET payload=? WHERE id=?',(self.w.ledger.seal(i,data),i))
        self.assertEqual(self.w.list(self.now)[0]['last_review'],self.now.isoformat(timespec='microseconds'))
        with self.assertRaises(ValueError):
            self.w.record(i,'reviewed',attested=True,now=self.now)
        self.w.record(i,'deferred',attested=True,now=self.now+timedelta(seconds=1))
        self.assertIn('last_review',self.w.get(i))

    def test_strict_confirmation_and_directory(self):
        i=self.add()
        with self.assertRaises(ValueError):self.w.add(self.i,self.b,confirmed='yes')
        with self.assertRaises(ValueError):self.w.record(i,'reviewed',attested=1,now=self.now)
        with self.assertRaises(ValueError):self.w.remove(i,confirmed=1)
        with self.assertRaises(ValueError):self.w.launch(i,self.c.registry,confirmed=1,opener=lambda _:self.fail())
        with tempfile.TemporaryDirectory() as other:
            c=DesktopCore(Path(other))
            with self.assertRaises(ValueError):self.w.launch(i,c.registry,confirmed=True,opener=lambda _:self.fail())

    def test_history_patterns_and_authorization(self):
        i=self.add()
        self.w.record(i,'no_results',attested=True,now=self.now)
        self.w.record(i,'potential_match',attested=True,now=self.now+timedelta(days=1))
        result=self.w.history(i,self.i)
        self.assertEqual([r['outcome'] for r in result['events']],['no_results','potential_match'])
        self.assertEqual(self.w.pattern(self.w.get(i)),'potential_match_after_no_results')
        self.assertFalse(result['absence_verified']);self.assertFalse(result['removal_verified'])
        other=self.v.put({'legal_name':'Other Synthetic Person'},'self')
        with self.assertRaises(ValueError):self.w.history(i,other)
        self.v.revoke(self.i)
        with self.assertRaises(ValueError):self.w.history(i,self.i)

    def test_history_retention_and_legacy(self):
        i=self.add();self.w.record(i,'no_results',attested=True,now=self.now)
        data=self.w.get(i);data.pop('review_history');data.pop('history_dropped')
        with self.w.ledger.db() as db:
            db.execute('UPDATE discovery_watch SET payload=? WHERE id=?',(self.w.ledger.seal(i,data),i))
        self.assertEqual(self.w.history(i,self.i)['events'][0]['source'],'legacy_last_result')
        from unittest.mock import patch
        with patch('privacy_guardian.discovery_watch.HISTORY_LIMIT',3):
            for n in range(1,5):self.w.record(i,'blocked',attested=True,now=self.now+timedelta(days=n))
        result=self.w.history(i,self.i)
        self.assertEqual(len(result['events']),3);self.assertEqual(result['dropped'],2)
        self.assertEqual(self.w.pattern(self.w.get(i)),'repeated_access_limit')
        check_db(self.root/'exposures.vault',self.v.key,True)
        self.assertTrue(self.w.remove(i,confirmed=True))
        with self.assertRaises(KeyError):self.w.history(i,self.i)

    def test_list_patterns_profile_scope_and_revocation(self):
        i=self.add()
        other=self.v.put({'legal_name':'Other Synthetic'},'self')
        other_watch=self.w.add(other,self.b,confirmed=True,now=self.now)
        self.w.record(i,'no_results',attested=True,now=self.now)
        self.w.record(i,'potential_match',attested=True,now=self.now+timedelta(days=1))
        rows=self.w.list(self.now+timedelta(days=8),profile_id=self.i)
        self.assertEqual([r['id'] for r in rows],[i])
        self.assertEqual(rows[0]['pattern'],'potential_match_after_no_results')
        self.assertEqual(rows[0]['review_priority'],0)
        self.assertEqual(self.w.list(profile_id=other)[0]['id'],other_watch)
        self.v.revoke(self.i)
        row=self.w.list(profile_id=self.i)[0]
        self.assertIsNone(row['pattern']);self.assertIsNone(row['review_priority'])
        self.assertFalse(row['due'])

    def batch_selection(self):
        from privacy_guardian.discovery_workbench import routes
        brokers=routes(self.c.registry,today=self.now.date(),include_research=True)
        self.assertGreaterEqual(len(brokers),2)
        return [(b.id,b.domain,b.interval_days) for b in brokers[:2]]

    def test_batch_enroll_idempotent_and_profile_isolation(self):
        selection=self.batch_selection()
        r=self.w.add_batch(self.i,self.c.registry,selection,confirmed=True,now=self.now)
        self.assertEqual((r['added'],r['existing'],r['external_requests']),(2,0,0))
        i=r['watch_ids'][0]
        self.w.record(i,'potential_match',attested=True,now=self.now)
        before=self.w.get(i)
        r=self.w.add_batch(self.i,self.c.registry,selection,confirmed=True,now=self.now)
        self.assertEqual((r['added'],r['existing']),(0,2))
        self.assertEqual(self.w.get(i),before)
        other=self.v.put({'legal_name':'Other Synthetic'},'self')
        self.w.add_batch(other,self.c.registry,selection,confirmed=True,now=self.now)
        self.assertEqual(len(self.w.list(profile_id=other)),2)
        self.assertEqual(len(self.w.list(profile_id=self.i)),2)

    def test_batch_rejects_stale_duplicate_and_unauthorized(self):
        selection=self.batch_selection()
        with self.assertRaises(ValueError):self.w.add_batch(self.i,self.c.registry,selection,now=self.now)
        with self.assertRaises(ValueError):self.w.add_batch(self.i,self.c.registry,[selection[0],selection[0]],confirmed=True,now=self.now)
        bad=[selection[0],(selection[1][0],selection[1][1],999)]
        with self.assertRaises(ValueError):self.w.add_batch(self.i,self.c.registry,bad,confirmed=True,now=self.now)
        self.assertEqual(self.w.list(),[])
        self.v.revoke(self.i)
        with self.assertRaises(ValueError):self.w.add_batch(self.i,self.c.registry,selection,confirmed=True,now=self.now)

    def test_batch_conflict_rolls_back_prior_insert(self):
        selection=self.batch_selection()
        alias=Broker('synthetic-alias','Synthetic Alias',selection[1][1],'people_search')
        self.w.add(self.i,alias,confirmed=True,now=self.now)
        before=self.w.list()
        with self.assertRaises(ValueError):self.w.add_batch(self.i,self.c.registry,selection,confirmed=True,now=self.now)
        self.assertEqual(self.w.list(),before)

    def test_scoped_removal_rejects_stale_or_wrong_profile(self):
        i=self.add()
        previous=self.w.get(i)
        self.w.record(i,'potential_match',attested=True,now=self.now)
        current=self.w.get(i)
        other=self.v.put({'legal_name':'Other Synthetic'},'self')
        with self.assertRaises(ValueError):self.w.remove(i,confirmed=True,expected=previous,profile_id=self.i)
        with self.assertRaises(ValueError):self.w.remove(i,confirmed=True,expected=current,profile_id=other)
        with self.assertRaises(ValueError):self.w.remove(i,confirmed=True,profile_id=self.i)
        self.assertEqual(self.w.get(i),current)
        self.assertTrue(self.w.remove(i,confirmed=True,expected=current,profile_id=self.i))
        with self.assertRaises(ValueError):self.w.remove(i,confirmed=True,expected=current,profile_id=self.i)

    def test_scoped_removal_revocation_and_explicit_local_cleanup(self):
        i=self.add();current=self.w.get(i)
        self.v.revoke(self.i)
        with self.assertRaises(ValueError):self.w.remove(i,confirmed=True,expected=current,profile_id=self.i)
        # The existing explicit unscoped local cleanup remains available after revocation.
        self.assertTrue(self.w.remove(i,confirmed=True))
