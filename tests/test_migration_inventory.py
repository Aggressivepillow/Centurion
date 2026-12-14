import tempfile
import unittest
from pathlib import Path
from datetime import datetime,timezone,timedelta
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.rotation import stage
from privacy_guardian.migration_inventory import verify
from privacy_guardian.search_api import SearchBudget
from privacy_guardian.outbound import DeliveryLedger
from privacy_guardian.backup_set import digest
from privacy_guardian.vault import Vault
from privacy_guardian.local_keys import unlock

class MigrationTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name)/'source';self.dest=Path(t.name)/'migration'
        self.c=DesktopCore(self.root);self.old='synthetic-old-passphrase';self.new='synthetic-new-passphrase'
        self.v=self.c.initialize_vault(self.old)
        self.i=self.v.put({'legal_name':'Synthetic Person'},'self')
        self.now=datetime(2026,12,13,tzinfo=timezone.utc)
    def migrate(self):
        return stage(self.root,self.dest,self.old,self.new,confirmed=True,include_operations=True)
    def test_preserves_request_and_budget(self):
        l=self.c.delivery
        i=l.reserve(self.i,'apollo-privacy',self.now,message_id='<synthetic@example.invalid>')
        l.finish(i,'smtp_accepted',self.now)
        l.reserve_followup(i,l.list()[0],'<followup@example.invalid>',self.now+timedelta(days=14))
        self.c.operations.start('epsilon-dms',self.now)
        self.c.operations.record('epsilon-dms','record_submitted',attested=True,now=self.now)
        SearchBudget(self.root).reserve(self.now)
        before={n:digest(self.root/n) for n in ('identity.key','identity.vault','registry.db','operations.db','delivery.db','search-budget.db')}
        r=self.migrate()
        self.assertTrue(r['operational_ledgers_copied'])
        self.assertTrue(r['inventory']['inventory_authenticated'])
        self.assertFalse(r['inventory']['activation_authorized'])
        self.assertEqual(verify(self.dest,self.new)['ledger_counts']['delivery.db']['followup'],1)
        for n,h in before.items():self.assertEqual(digest(self.root/n),h)
        copy=DeliveryLedger(self.dest/'delivery.db')
        self.assertEqual(copy.list(),l.list())
        self.assertEqual(copy.history(i),l.history(i))
        self.assertTrue(copy.followup_used(i))
        self.assertEqual(copy.by_message('<followup@example.invalid>')['id'],i)
        with self.assertRaises(ValueError):copy.reserve(self.i,'apollo-privacy')
        with self.assertRaises(ValueError):SearchBudget(self.dest).reserve(self.now)
        v=Vault(self.dest/'identity.vault',unlock(self.dest/'identity.key',self.new))
        with self.assertRaises(ValueError):v.require_external_actions()
    def test_tampered_file_rejected(self):
        self.migrate()
        p=self.dest/'registry.db'
        with p.open('ab') as f:f.write(b'tamper')
        with self.assertRaises(ValueError):verify(self.dest,self.new)
    def test_missing_ledger_rejected(self):
        (self.root/'delivery.db').unlink()
        with self.assertRaises(ValueError):self.migrate()
        self.assertFalse(self.dest.exists())
    def test_manifest_authentication(self):
        import json
        self.migrate()
        p=self.dest/'migration-manifest.json'
        data=json.loads(p.read_text());data['inventory']['oauth_copied']=True
        p.write_text(json.dumps(data))
        with self.assertRaises(ValueError):verify(self.dest,self.new)
