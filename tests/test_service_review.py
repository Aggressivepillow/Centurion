import tempfile
import unittest
import hashlib
from pathlib import Path
from datetime import datetime,timezone,timedelta
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.service_credentials import enroll,load,revoke,NAME
from privacy_guardian.service_review import run
from privacy_guardian.controls import set_paused
from privacy_guardian.local_keys import change_passphrase
from privacy_guardian.backup_set import digest

class Fake:
    # Synthetic-only stand-in for operating-system protection.
    key=AESGCM.generate_key(bit_length=256)
    @classmethod
    def protect(cls,raw,entropy):
        import os
        n=os.urandom(12);return n+AESGCM(cls.key).encrypt(n,raw,entropy)
    @classmethod
    def unprotect(cls,raw,entropy):
        return AESGCM(cls.key).decrypt(raw[:12],raw[12:],entropy)

class ServiceReviewTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);self.c=DesktopCore(self.root)
        self.secret='synthetic-passphrase-only';self.v=self.c.initialize_vault(self.secret)
        self.i=self.v.put({'legal_name':'Synthetic Person'},'self')
        self.now=datetime(2026,12,13,tzinfo=timezone.utc)
    def enroll(self):
        return enroll(self.root,self.secret,confirmed=True,now=self.now,backend=Fake)
    def run_review(self,now=None):
        return run(self.root,now=now or self.now,backend=Fake)
    def test_read_only_due_counts(self):
        self.c.discovery_watch(self.v).add(self.i,self.c.broker('apollo'),confirmed=True,now=self.now)
        self.c.delivery.reserve(self.i,'apollo-privacy',self.now)
        self.enroll()
        self.assertNotIn(self.v.key,(self.root/NAME).read_bytes())
        names=('identity.vault','exposures.vault','operations.db','delivery.db')
        before={n:digest(self.root/n) for n in names}
        r=self.run_review()
        self.assertEqual(r['status'],'ok')
        self.assertEqual(r['due_counts']['discovery_review'],1)
        self.assertEqual(r['due_counts']['email_review'],1)
        self.assertNotIn(self.i,str(r))
        for n,h in before.items():self.assertEqual(digest(self.root/n),h)
        self.v.revoke(self.i)
        r=self.run_review()
        self.assertEqual(r['due_counts']['discovery_review'],0)
        self.assertEqual(r['due_counts']['authorization_review'],1)
    def test_expiry_and_revoke(self):
        self.assertEqual(self.run_review()['status'],'unavailable')
        self.enroll()
        self.assertEqual(self.run_review(self.now+timedelta(days=30))['status'],'unavailable')
        revoke(self.root,confirmed=True)
        self.assertFalse((self.root/NAME).exists())
        self.assertEqual(self.run_review()['status'],'unavailable')
    def test_rewrap_invalidates(self):
        self.enroll()
        change_passphrase(self.root/'identity.key',self.secret,'new-synthetic-passphrase',confirmed=True)
        self.assertEqual(self.run_review()['status'],'unavailable')
    def test_pause_and_recovery(self):
        self.enroll()
        set_paused(self.root,True,confirmed=True)
        self.assertEqual(self.run_review()['status'],'unavailable')
        set_paused(self.root,False,confirmed=True)
        (self.root/'MIGRATION_RETIRED').touch()
        self.assertEqual(self.run_review()['status'],'unavailable')
    def test_explicit_enrollment_and_no_overwrite(self):
        with self.assertRaises(ValueError):enroll(self.root,self.secret,now=self.now,backend=Fake)
        self.enroll()
        with self.assertRaises(FileExistsError):self.enroll()
        self.assertEqual(load(self.root,now=self.now,backend=Fake),self.v.key)

    def test_action_breakdown_and_changed_credential(self):
        from unittest.mock import patch
        from privacy_guardian.service_review import review,calculate
        self.c.delivery.reserve(self.i,'apollo-privacy',self.now)
        self.c.discovery_watch(self.v).add(self.i,self.c.broker('apollo'),confirmed=True,now=self.now)
        self.enroll()
        r=self.run_review()
        self.assertEqual(r['review_counts']['uncertain_delivery_review'],1)
        self.assertEqual(r['review_counts']['discovery_review'],1)
        self.assertEqual(sum(r['review_counts'].values()),sum(r['due_counts'].values()))
        def changed(*args,**kwargs):
            result=review(*args,**kwargs)
            revoke(self.root,confirmed=True)
            self.enroll()
            return result
        with patch('privacy_guardian.service_review.review',side_effect=changed):
            r=calculate(self.root,now=self.now,backend=Fake)
        self.assertEqual(r['status'],'unavailable')
        self.assertIsNone(r['review_counts'])

    def test_verification_health_read_only_and_fail_closed(self):
        from privacy_guardian import verification_readiness as r,verification_execution_state as e
        self.enroll()
        expected={'readiness':'not_configured','rehearsal':'not_configured','external_authorized':False}
        self.assertEqual(self.run_review()['verification_health'],expected)
        self.assertFalse((self.root/r.LEDGER).exists())
        self.assertFalse((self.root/e.LOCK).exists())
        (self.root/r.NAME).write_text('{}')
        (self.root/e.NAME).write_text('{}')
        before={name:digest(self.root/name) for name in (r.NAME,e.NAME)}
        result=self.run_review()
        self.assertEqual(result['status'],'ok')
        self.assertEqual(result['verification_health'],{'readiness':'unavailable','rehearsal':'unavailable','external_authorized':False})
        self.assertEqual(before,{name:digest(self.root/name) for name in before})
        self.assertFalse((self.root/r.LEDGER).exists())
        self.assertFalse((self.root/e.LOCK).exists())
        revoke(self.root,confirmed=True)
        self.assertIsNone(self.run_review()['verification_health'])

    def test_scheduled_publication_health(self):
        from privacy_guardian.service_runs import scheduled,publication_status
        self.enroll()
        r=scheduled(self.root,backend=Fake,clock=lambda:self.now)
        self.assertEqual(r['status'],'ok')
        health=publication_status(self.root,now=self.now)['verification_health']
        self.assertEqual(health,{'readiness':'not_configured','rehearsal':'not_configured','external_authorized':False})
        self.assertEqual(publication_status(self.root,now=self.now+timedelta(hours=2)),{'publication':'stale'})

    def test_final_wrapped_key_generation_recheck(self):
        from unittest.mock import patch
        from privacy_guardian.service_credentials import check_db as original
        self.enroll()
        def changed(*args,**kwargs):
            original(*args,**kwargs)
            change_passphrase(self.root/'identity.key',self.secret,'new-synthetic-passphrase',confirmed=True)
        with patch('privacy_guardian.service_credentials.check_db',side_effect=changed):
            with self.assertRaises(ValueError):load(self.root,now=self.now,backend=Fake)
    def test_oversized_protected_payload_refused(self):
        from unittest.mock import patch
        self.enroll()
        with patch.object(Fake,'unprotect',return_value=b'x'*16385):
            with self.assertRaises(ValueError):load(self.root,now=self.now,backend=Fake)
