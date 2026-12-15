import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.cutover import cutover
from privacy_guardian.controls import require_running,set_paused,paused,MARKER,RETIRED,PENDING,RECOVERY
from privacy_guardian.backup_set import digest

class CutoverTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name)/'source';self.dest=Path(t.name)/'target'
        self.c=DesktopCore(self.root);self.old='synthetic-old-passphrase';self.new='synthetic-new-passphrase'
        self.v=self.c.initialize_vault(self.old)
        self.i=self.v.put({'legal_name':'Synthetic Person'},'self')
        self.request=self.c.delivery.reserve(self.i,'apollo-privacy')
    def run_cutover(self,**kwargs):
        opts={'confirmed':True,'reconciled':True}|kwargs
        return cutover(self.root,self.dest,self.old,self.new,**opts)
    def test_success_and_retired_source(self):
        before=digest(self.root/'identity.vault')
        result=self.run_cutover()
        self.assertTrue(result['source_retired'])
        self.assertTrue(result['destination_paused'])
        self.assertEqual(digest(self.root/'identity.vault'),before)
        for n in (MARKER,RETIRED,PENDING,RECOVERY):self.assertTrue((self.root/n).exists())
        self.assertFalse((self.dest/RECOVERY).exists())
        for r in (self.root,self.dest):
            with self.assertRaises(ValueError):require_running(r)
        with self.assertRaises(ValueError):set_paused(self.root,False,confirmed=True)
        target=DesktopCore(self.dest);v=target.unlock_vault(self.new)
        self.assertEqual(v.get(self.i),self.v.get(self.i))
        self.assertEqual(target.delivery.list(),self.c.delivery.list())
        with self.assertRaises(ValueError):target.delivery.reserve(self.i,'apollo-privacy')
        set_paused(self.dest,False,confirmed=True)
        require_running(self.dest)
        with self.assertRaises(ValueError):require_running(self.root)
    def test_requires_attestation(self):
        for opts in ({'confirmed':False},{'reconciled':False}):
            with self.assertRaises(ValueError):self.run_cutover(**opts)
        self.assertFalse(paused(self.root))
        self.assertFalse(self.dest.exists())
    def test_failure_after_pending_stays_blocked(self):
        with patch('privacy_guardian.cutover.stage',side_effect=OSError('synthetic')):
            with self.assertRaises(OSError):self.run_cutover()
        self.assertTrue((self.root/PENDING).exists())
        self.assertFalse(self.dest.exists())
        with self.assertRaises(ValueError):set_paused(self.root,False,confirmed=True)
        with self.assertRaises(ValueError):require_running(self.root)
    def test_interruption_after_retirement_keeps_target_blocked(self):
        from privacy_guardian import cutover as module
        original=module.fingerprint
        calls=0
        def changed(root):
            nonlocal calls
            calls+=1
            result=original(root)
            if calls==3:result['identity.vault']='changed'
            return result
        with patch('privacy_guardian.cutover.fingerprint',side_effect=changed):
            with self.assertRaises(ValueError):self.run_cutover()
        self.assertTrue((self.root/RETIRED).exists())
        self.assertTrue((self.dest/RECOVERY).exists())
        for r in (self.root,self.dest):
            with self.assertRaises(ValueError):require_running(r)
            with self.assertRaises(ValueError):set_paused(r,False,confirmed=True)

    def test_attempt_ledger_blocks_cutover_before_pending(self):
        from privacy_guardian.verification_attempts import Attempts
        from datetime import datetime,timezone
        a=Attempts(self.root)
        a.reserve('a'*64,'b'*64,now=datetime(2026,12,14,tzinfo=timezone.utc),interval_days=7)
        before=digest(self.root/'verification-attempts.db')
        with self.assertRaisesRegex(ValueError,'attempt history'):self.run_cutover()
        self.assertFalse(self.dest.exists())
        self.assertFalse(paused(self.root))
        self.assertFalse((self.root/PENDING).exists())
        self.assertEqual(before,digest(self.root/'verification-attempts.db'))
