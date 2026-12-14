import tempfile
import unittest
from pathlib import Path
from datetime import datetime,timezone,timedelta,date
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.vault import Vault,generate_key

class FollowupTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);self.c=DesktopCore(self.root);self.v=Vault(self.root/'identity.vault',generate_key())
        attrs={'legal_name':'Synthetic Person','emails':'synthetic@example.invalid','phones':'5555550100'}
        self.profile=self.v.put(attrs,'self')
        self.exposure=self.c.add_listing(self.v,self.profile,'apollo','https://apollo.io/fictional',attrs,confirmed=True)
        self.start=datetime(2026,12,13,tzinfo=timezone.utc)
        self.today=date(2026,12,13)
        self.i=self.c.delivery.reserve(self.profile,'apollo-privacy',self.start,message_id='<original@example.invalid>',exposure_id=self.exposure)
        self.c.delivery.finish(self.i,'smtp_accepted',self.start)
        self.due=self.start+timedelta(days=14)
    def send(self,**kwargs):
        opts={'approve':lambda _:True,'dedicated_confirmed':True,'now':self.due,'today':self.today,'transport':lambda *a:None}|kwargs
        return self.c.followup_email(self.v,self.i,'gmail','sender@example.invalid','token',**opts)
    def test_success_and_reply_correlation(self):
        sent=[]
        r=self.send(transport=lambda *a:sent.append(a[3]))
        self.assertEqual(r['state'],'followup_smtp_accepted')
        self.assertEqual(str(sent[0]['To']),'privacy@apollo.io')
        self.assertIn('2026-12-13',sent[0].get_content())
        self.assertNotIn('5555550100',sent[0].get_content())
        self.assertEqual(self.c.delivery.by_message(str(sent[0]['Message-ID']))['id'],self.i)
        self.assertEqual(self.c.delivery.by_message('<original@example.invalid>')['id'],self.i)
        self.assertEqual(self.c.delivery.list()[0]['state'],'smtp_accepted')
        self.assertTrue(self.c.delivery.followup_used(self.i))
        with self.assertRaises(ValueError):self.send(now=self.due+timedelta(days=14),transport=lambda *a:self.fail())
    def test_early_cancel_and_uncertain(self):
        with self.assertRaises(ValueError):self.send(now=self.start)
        self.assertEqual(self.send(approve=lambda _:False)['state'],'cancelled')
        self.assertFalse(self.c.delivery.followup_used(self.i))
        def fail(*a):raise OSError('synthetic failure')
        self.assertEqual(self.send(transport=fail)['state'],'followup_delivery_uncertain')
        self.assertEqual(self.c.delivery.list()[0]['state'],'delivery_uncertain')
        with self.assertRaises(ValueError):self.send()
    def test_revocation_and_pause(self):
        self.c.set_paused(True,confirmed=True)
        with self.assertRaises(ValueError):self.send()
        self.c.set_paused(False,confirmed=True)
        self.v.revoke(self.profile)
        with self.assertRaises(ValueError):self.send()
    def test_recheck_after_approval(self):
        def approve(_):
            self.c.exposure_ledger(self.v).record(self.v,self.exposure,'explicit_absence',attested=True)
            return True
        with self.assertRaises(ValueError):self.send(approve=approve,transport=lambda *a:self.fail())
        self.assertFalse(self.c.delivery.followup_used(self.i))
    def test_crash_reservation_not_retried(self):
        row=self.c.delivery.list()[0]
        self.c.delivery.reserve_followup(self.i,row,'<followup@example.invalid>',self.due)
        self.assertEqual(self.c.delivery.due(self.due)[0]['state'],'followup_reserved')
        with self.assertRaises(ValueError):self.send()
        self.c.delivery.review(self.i,'manual_review',attested=True,now=self.due)
        self.assertTrue(self.c.delivery.followup_used(self.i))
