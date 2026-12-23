import tempfile
import unittest
from pathlib import Path
from datetime import datetime,timezone,timedelta,date
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.discovery_workbench import record_candidate
from privacy_guardian.reply_detail import preview
from privacy_guardian.reply_review import prepare,record
from privacy_guardian.listing_verification import record as observe,review
from privacy_guardian.rotation import stage
from privacy_guardian.recovery_rehearsal import compare
from privacy_guardian.cutover import fingerprint

class LifecycleTests(unittest.TestCase):
    def test_discover_request_confirm_recheck_recur_recover(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)/'active';dest=Path(t)/'inspection';c=DesktopCore(root)
            old='synthetic-original-passphrase';new='synthetic-rotated-passphrase'
            v=c.initialize_vault(old)
            attrs={'legal_name':'Synthetic Person','emails':'test@example.invalid','phones':'5555550100'}
            profile=v.put(attrs,'self');url='https://apollo.io/fictional'
            today=date(2026,12,14);now=datetime.now(timezone.utc)
            found=record_candidate(root,v,c.registry,profile,'apollo',url,'Synthetic Person test@example.invalid 555-555-0100',confirmed=True,today=today,now=now)
            i=found['id'];self.assertIsNotNone(i)
            sent=[]
            result=c.send_plan_item(v,i,'gmail','sender@example.invalid','synthetic-token',approve=lambda _:True,dedicated_confirmed=True,today=today,transport=lambda *args:sent.append(args[3]))
            self.assertEqual(result['state'],'smtp_accepted')
            self.assertEqual(len(sent),1)
            req=result['id'];mid=str(sent[0]['Message-ID'])
            raw=('From: privacy@apollo.io\r\nIn-Reply-To: '+mid+'\r\nSubject: Privacy request\r\n\r\nYour information has been removed.').encode()
            detail=preview(raw,c.delivery,req)
            claim=datetime.fromisoformat(c.delivery.list()[0]['updated'])+timedelta(seconds=1)
            record(v,c.delivery,prepare(v,c.delivery,detail),'completion_claimed',attested=True,independently_reviewed=True,now=claim)
            args=(root,v,c.registry,c.delivery,i);ledger=c.exposure_ledger(v)
            for n in (1,2):
                observe(*args,url,'explicit_listing_not_found',expected=ledger.get(i),attested=True,now=claim+timedelta(days=n))
            self.assertEqual(review(*args,now=claim+timedelta(days=2))['status'],'repeated_operator_observed_absence')
            self.assertFalse(review(*args,now=claim+timedelta(days=2))['backend_deletion_verified'])
            for n in (31,32):
                self.assertEqual(ledger.record(v,i,'present',attested=True,now=claim+timedelta(days=n)),'observed_recurrence')
            self.assertEqual(review(*args,now=claim+timedelta(days=32))['status'],'presence_observed_after_claim')
            with self.assertRaises(ValueError):
                c.send_plan_item(v,i,'gmail','sender@example.invalid','synthetic-token',approve=lambda _:True,dedicated_confirmed=True,today=today,transport=lambda *args:self.fail('duplicate'))
            c.set_paused(True,confirmed=True);before=fingerprint(root)
            stage(root,dest,old,new,confirmed=True,include_operations=True)
            r=compare(root,dest,old,new,confirmed=True)
            self.assertEqual(r['profiles_compared'],1)
            self.assertEqual(r['encrypted_records_compared']['exposures'],1)
            self.assertIn('delivery.db',r['operational_ledgers_compared'])
            self.assertEqual(fingerprint(root),before)
            self.assertFalse(r['activation_authorized'])
            recovered=DesktopCore(dest);rv=recovered.unlock_vault(new)
            self.assertEqual(recovered.delivery.list(),c.delivery.list())
            with self.assertRaises(ValueError):
                recovered.send_plan_item(rv,i,'gmail','sender@example.invalid','synthetic-token',approve=lambda _:True,dedicated_confirmed=True,today=today,transport=lambda *args:self.fail('recovery must not send'))
            with self.assertRaises(ValueError):recovered.set_paused(False,confirmed=True)
            self.assertEqual(len(sent),1)

    def test_supervised_form_lifecycle_and_recurring_review(self):
        from datetime import date
        from privacy_guardian.vault import Vault,generate_key
        from privacy_guardian.listing_requests import start
        from privacy_guardian.service_cases import ServiceCases
        from privacy_guardian.listing_verification import record,review
        from privacy_guardian.review_queue import queue
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);c=DesktopCore(root)
            v=Vault(root/'identity.vault',generate_key())
            attrs={'legal_name':'Synthetic Person','emails':'synthetic@example.invalid','phones':'5555550100'}
            profile=v.put(attrs,'self');now=datetime(2026,12,22,tzinfo=timezone.utc)
            l=c.exposure_ledger(v)
            url='https://inmar.com/fictional'
            i=l.add(v,profile,c.broker('inmar'),url,attrs,attested=True,now=now)
            self.assertEqual(c.inspect_plan_item(v,i,today=now.date())['recommended_action'],'review_official_form')
            seen=[]
            self.assertTrue(c.open_plan_form(v,i,confirmed=True,today=now.date(),opener=lambda u:seen.append(u) or True))
            self.assertEqual(seen,['https://inmar.bigidprivacy.cloud/consumer/#/N13fbJBDTu/1'])
            cases=ServiceCases(root,v)
            req=start(root,v,c.registry,i,confirmed=True,now=now)
            cases.record(req,'submitted',attested=True,now=now)
            claim=now+timedelta(days=1)
            cases.record(req,'provider_claimed',attested=True,now=claim)
            args=(root,v,c.registry,c.delivery,i)
            for days in (2,3):
                record(*args,url,'explicit_listing_not_found',expected=l.get(i),attested=True,now=now+timedelta(days=days))
            self.assertEqual(review(*args,now=now+timedelta(days=3))['status'],'repeated_operator_observed_absence')
            later=now+timedelta(days=35)
            l.record(v,i,'present',attested=True,now=later)
            self.assertEqual(review(*args,now=later)['status'],'presence_observed_after_claim')
            self.assertIn(i,[row['id'] for row in queue(root,v,later+timedelta(days=1)) if row['kind']=='listing_review'])
            self.assertFalse(review(*args,now=later)['backend_deletion_verified'])
            self.assertEqual(c.delivery.list(),[])
            v.revoke(profile)
            with self.assertRaises(ValueError):l.target(v,i)
            self.assertNotIn(i,[row['id'] for row in queue(root,v,later+timedelta(days=1))])
