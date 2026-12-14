import tempfile
import unittest
from pathlib import Path
from datetime import datetime,timezone,timedelta,date
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.renewal import eligible
from privacy_guardian.migration_inventory import validate_ledger

class RenewalTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);self.c=DesktopCore(self.root)
        self.v=Vault(self.root/'identity.vault',generate_key())
        self.attrs={'legal_name':'Synthetic Person','emails':'synthetic@example.invalid','phones':'5555550100'}
        self.i=self.v.put(self.attrs,'self')
        self.start=datetime(2026,12,13,tzinfo=timezone.utc)
        self.now=self.start+timedelta(days=35)
        self.l=self.c.exposure_ledger(self.v);self.b=self.c.broker('apollo')
        self.e=self.l.add(self.v,self.i,self.b,'https://apollo.io/fictional',self.attrs,attested=True,now=self.start)
        self.r=self.c.delivery.reserve(self.i,'apollo-privacy',self.start,message_id='<original@example.invalid>',exposure_id=self.e)
        self.c.delivery.finish(self.r,'smtp_accepted',self.start)
        self.c.delivery.review(self.r,'completion_claimed',attested=True,now=self.start+timedelta(days=14))
        self.l.record(self.v,self.e,'explicit_absence',attested=True,now=self.start+timedelta(days=20))
        self.l.record(self.v,self.e,'present',attested=True,now=self.now)
        self.sent=[]
    def send(self,**kwargs):
        opts={'approve':lambda m:True,'dedicated_confirmed':True,'mailbox_reviewed':True,'transport':lambda *a:self.sent.append(a[-1]),'now':self.now,'today':self.now.date()}|kwargs
        return self.c.renew_email(self.v,self.r,'gmail','sender@example.invalid','synthetic-token',**opts)
    def test_success_and_history(self):
        self.assertEqual(self.send()['state'],'renewal_smtp_accepted')
        msg=self.sent[0]
        self.assertIn('Renewed',str(msg['Subject']))
        self.assertEqual(self.c.delivery.by_message(str(msg['Message-ID']))['id'],self.r)
        self.assertEqual(self.c.delivery.by_message('<original@example.invalid>')['id'],self.r)
        self.assertIn('renewal_reserved',[r['state'] for r in self.c.delivery.history(self.r)])
        self.assertEqual(self.c.delivery.list()[0]['created'],self.start.isoformat(timespec='microseconds'))
        with self.assertRaises(ValueError):self.send()
        self.assertEqual(len(self.sent),1)
        validate_ledger(self.root/'delivery.db')
    def test_cancel_and_uncertain(self):
        self.assertEqual(self.send(approve=lambda m:False)['state'],'cancelled')
        self.assertIsNone(self.c.delivery.list()[0]['renewal_digest'])
        def fail(*a):raise OSError('synthetic')
        self.assertEqual(self.send(transport=fail)['state'],'renewal_delivery_uncertain')
        with self.assertRaises(ValueError):self.send()
        self.assertTrue(self.c.delivery.list()[0]['renewal_digest'])
    def test_requires_fresh_positive(self):
        with self.assertRaises(ValueError):self.send(now=self.now+timedelta(days=8),today=(self.now+timedelta(days=8)).date())
        self.l.record(self.v,self.e,'uncertain',attested=True,now=self.now)
        with self.assertRaises(ValueError):self.send()
    def test_revoke_during_approval(self):
        def revoke(m):self.v.revoke(self.i);return True
        with self.assertRaises(ValueError):self.send(approve=revoke)
        self.assertEqual(self.sent,[])
        self.assertIsNone(self.c.delivery.list()[0]['renewal_digest'])
    def test_requires_review(self):
        with self.assertRaises(ValueError):self.send(mailbox_reviewed=False)
        self.assertEqual(self.sent,[])

    def test_approval_requires_literal_true(self):
        self.assertEqual(self.send(approve=lambda m:'yes')['state'],'cancelled')
        for field in ('dedicated_confirmed','mailbox_reviewed'):
            with self.assertRaises(ValueError):self.send(**{field:1})
        self.assertEqual(self.sent,[])
        self.assertIsNone(self.c.delivery.list()[0]['renewal_digest'])

    def test_recheck_after_credential_guard(self):
        def guard():
            self.l.record(self.v,self.e,'uncertain',attested=True,now=self.now)
        with self.assertRaises(ValueError):self.send(credential_guard=guard)
        self.assertEqual(self.sent,[])
        self.assertIsNone(self.c.delivery.list()[0]['renewal_digest'])

    def test_absence_must_strictly_follow_completion_claim(self):
        # Use a later completion claim at the same instant as the only
        # absence observation; chronology is not established by equal times.
        with self.c.delivery.connect() as db:
            claim=(self.start+timedelta(days=20)).isoformat(timespec='microseconds')
            db.execute('UPDATE delivery SET updated=? WHERE id=?',(claim,self.r))
        with self.assertRaises(ValueError):self.send()
        self.assertEqual(self.sent,[])
        self.assertIsNone(self.c.delivery.list()[0]['renewal_digest'])

    def test_positive_must_follow_latest_inconclusive_observation(self):
        self.l.record(self.v,self.e,'uncertain',attested=True,now=self.now)
        # A fresh attested positive can restore eligibility.
        self.l.record(self.v,self.e,'present',attested=True,now=self.now+timedelta(seconds=1))
        later=self.now+timedelta(seconds=1)
        self.assertEqual(self.send(now=later)['state'],'renewal_smtp_accepted')

    def test_recurrence_is_due_before_freshness_expires(self):
        from privacy_guardian.review_queue import queue
        later=self.now+timedelta(days=1)
        self.assertIn(self.e,[r['id'] for r in queue(self.root,self.v,later) if r['kind']=='listing_review'])
        row,data=eligible(self.root,self.v,self.c.registry,self.c.delivery,self.c.operations,self.r,now=later,today=later.date())
        self.assertEqual(row['id'],self.r)
        self.assertEqual(data['state'],'observed_recurrence')
        stale=self.now+timedelta(days=8)
        with self.assertRaises(ValueError):
            eligible(self.root,self.v,self.c.registry,self.c.delivery,self.c.operations,self.r,now=stale,today=stale.date())
        self.assertEqual(self.sent,[])

    def test_readiness_is_local_and_expires(self):
        from privacy_guardian.renewal import readiness
        args=(self.root,self.v,self.c.registry,self.c.delivery,self.c.operations,self.r)
        before=self.c.delivery.list()
        result=readiness(*args,now=self.now,today=self.now.date())
        self.assertEqual(result['status'],'ready_for_review')
        self.assertEqual(result['evidence_expires'],(self.now+timedelta(days=7)).isoformat(timespec='microseconds'))
        self.assertFalse(result['send_authorized'])
        later=self.now+timedelta(days=8)
        self.assertEqual(readiness(*args,now=later,today=later.date())['status'],'not_ready')
        self.assertEqual(self.c.delivery.list(),before)
        self.assertEqual(self.sent,[])
        self.v.revoke(self.i)
        self.assertEqual(readiness(*args,now=self.now,today=self.now.date())['status'],'not_ready')

    def test_readiness_refuses_unresolved_followup(self):
        from privacy_guardian.renewal import readiness
        with self.c.delivery.connect() as db:
            db.execute("INSERT INTO followup VALUES (?,?,?,?,?)",(self.r,'a'*64,'smtp_accepted','delivery_uncertain',self.start.isoformat(timespec='microseconds')))
        self.assertEqual(readiness(self.root,self.v,self.c.registry,self.c.delivery,self.c.operations,self.r,now=self.now,today=self.now.date())['status'],'not_ready')
        with self.assertRaises(ValueError):self.send()
        self.assertEqual(self.sent,[])
