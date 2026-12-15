import tempfile
import unittest
from pathlib import Path
from datetime import datetime,timezone
from cryptography.exceptions import InvalidTag
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.vault import Vault
from privacy_guardian.local_keys import unlock
from privacy_guardian.exposure import ExposureLedger
from privacy_guardian.discovery_watch import DiscoveryWatch
from privacy_guardian.oauth_store import OAuthStore
from privacy_guardian.rotation import stage
from privacy_guardian.backup_set import digest

class RotationTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name)/'active';self.dest=Path(t.name)/'rotated'
        self.c=DesktopCore(self.root)
        self.old='synthetic-old-passphrase';self.new='synthetic-new-passphrase'
        self.v=self.c.initialize_vault(self.old)
        self.attrs={'legal_name':'Synthetic Person','emails':'synthetic@example.invalid','phones':'5555550100'}
        self.i=self.v.put(self.attrs,'self')
    def rotate(self):
        return stage(self.root,self.dest,self.old,self.new,confirmed=True)
    def test_full_copy_and_new_indices(self):
        b=self.c.broker('apollo')
        url='https://apollo.io/fictional'
        l=self.c.exposure_ledger(self.v)
        i=l.add(self.v,self.i,b,url,self.attrs,attested=True)
        l.record_excerpt(self.v,i,b,url,'Synthetic Person\nsynthetic@example.invalid\n5555550100',attested=True)
        w=self.c.discovery_watch(self.v).add(self.i,b,confirmed=True)
        OAuthStore(self.root,self.v).write('gmail',{'mailbox':'synthetic@example.invalid'})
        before={n:digest(self.root/n) for n in ('identity.key','identity.vault','exposures.vault','oauth.vault')}
        r=self.rotate()
        self.assertTrue(r['data_key_rotated_in_copy'])
        self.assertEqual(r['counts'],{'profiles':1,'exposures':1,'observations':2,'discovery_watch':1})
        self.assertFalse((self.dest/'oauth.vault').exists())
        self.assertFalse((self.dest/'delivery.db').exists())
        for n,h in before.items():self.assertEqual(digest(self.root/n),h)
        key=unlock(self.dest/'identity.key',self.new)
        self.assertNotEqual(key,self.v.key)
        with self.assertRaises(InvalidTag):unlock(self.dest/'identity.key',self.old)
        with self.assertRaises(InvalidTag):Vault(self.dest/'identity.vault',self.v.key)
        v=Vault(self.dest/'identity.vault',key)
        self.assertEqual(v.get(self.i),self.v.get(self.i))
        ledger=ExposureLedger(self.dest/'exposures.vault',key)
        self.assertEqual(ledger.get(i),l.get(i))
        self.assertEqual(ledger.history(v,i)[-1]['evidence']['digest_key_status'],'prior_key_historical_only')
        self.assertEqual(ledger.add(v,self.i,b,url,self.attrs,attested=True),i)
        self.assertEqual(DiscoveryWatch(self.dest,v).add(self.i,b,confirmed=True),w)
        with self.assertRaises(ValueError):v.require_external_actions()
    def test_revoked_preserved(self):
        self.v.revoke(self.i)
        self.rotate()
        v=Vault(self.dest/'identity.vault',unlock(self.dest/'identity.key',self.new))
        self.assertEqual(v.get(self.i)['authorization'],'revoked')
    def test_refusals(self):
        for dest,new,confirmed in ((self.root,self.new,True),(self.root/'copy',self.new,True),(self.dest,self.old,True),(self.dest,self.new,False)):
            with self.assertRaises(ValueError):stage(self.root,dest,self.old,new,confirmed=confirmed)
        self.assertFalse(self.dest.exists())
    def test_sidecar_refusal(self):
        (self.root/'identity.vault-wal').touch()
        with self.assertRaises(ValueError):self.rotate()
        self.assertFalse(self.dest.exists())
    def test_invalid_index_cleanup(self):
        l=self.c.exposure_ledger(self.v)
        l.add(self.v,self.i,self.c.broker('apollo'),'https://apollo.io/fictional',self.attrs,attested=True)
        with l.db() as db:db.execute("UPDATE exposures SET fingerprint='invalid'")
        before=digest(self.root/'exposures.vault')
        with self.assertRaises(ValueError):self.rotate()
        self.assertFalse(self.dest.exists())
        self.assertEqual(digest(self.root/'exposures.vault'),before)

    def test_attempt_history_prevents_rotation(self):
        from privacy_guardian.verification_attempts import Attempts
        a=Attempts(self.root)
        a.reserve('a'*64,'b'*64,now=datetime(2026,12,14,tzinfo=timezone.utc),interval_days=7)
        names=('identity.key','identity.vault','verification-attempts.db')
        before={n:digest(self.root/n) for n in names}
        with self.assertRaisesRegex(ValueError,'attempt history'):
            self.rotate()
        with self.assertRaisesRegex(ValueError,'attempt history'):
            self.v.rotate(b'x'*32)
        self.assertFalse(self.dest.exists())
        self.assertEqual(before,{n:digest(self.root/n) for n in names})

    def test_orphan_attempt_sidecar_blocks_rotation(self):
        (self.root/'verification-attempts.db-wal').touch()
        with self.assertRaisesRegex(ValueError,'attempt history'):self.rotate()
        self.assertFalse(self.dest.exists())
