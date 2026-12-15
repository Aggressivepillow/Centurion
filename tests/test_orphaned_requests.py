import tempfile
import unittest
from pathlib import Path
from datetime import datetime,timezone,timedelta
from uuid import uuid4
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.review_desk import Desk
from privacy_guardian.service_review import review
from privacy_guardian.profile_report import report
from privacy_guardian.removal_workbench import snapshot
from privacy_guardian.backup_set import digest

class OrphanedRequestTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);self.c=DesktopCore(self.root)
        self.v=Vault(self.root/'identity.vault',generate_key())
        self.attrs={'legal_name':'Synthetic Owner'}
        self.i=self.v.put(self.attrs,'self')
        self.j=self.v.put({'legal_name':'Other Synthetic'},'self')
        self.now=datetime(2026,12,15,tzinfo=timezone.utc)
        self.desk=Desk(self.root,self.v,self.c.registry,self.c.delivery,self.c.operations)
    def completed(self,profile,exposure):
        r=self.c.delivery.reserve(profile,'apollo-privacy',now=self.now,exposure_id=exposure)
        self.c.delivery.finish(r,'smtp_accepted',now=self.now)
        self.c.delivery.review(r,'completion_claimed',attested=True,now=self.now,vault=self.v)
        return r
    def rows(self):
        return [r for r in self.desk.items(self.now) if r['kind']=='orphaned_request_review']
    def test_missing_ledger_and_revocation(self):
        r=self.completed(self.i,str(uuid4()))
        self.assertEqual([x['id'] for x in self.rows()],[r])
        self.assertFalse((self.root/'exposures.vault').exists())
        snap=self.desk.snapshot('orphaned_request_review',r,now=self.now)
        self.assertEqual(snap['visit'],())
        self.assertEqual(snap['actions'],())
        with self.assertRaises(ValueError):self.desk.visit(snap,'listing',confirmed=True,now=self.now,opener=lambda _:self.fail())
        counts,actions=review(self.root,self.v.key,self.now,detailed=True)
        self.assertEqual(counts['orphaned_request_review'],1)
        self.assertEqual(actions['orphaned_request_review'],1)
        self.assertEqual(sum(counts.values()),sum(actions.values()))
        self.assertEqual(report(self.root,self.v,self.i,self.c.delivery,now=self.now)['request_link_health'],{'unavailable':1})
        self.assertEqual(report(self.root,self.v,self.j,self.c.delivery,now=self.now)['request_link_health'],{'unavailable':0})
        rows=snapshot(self.root,self.v,self.c.registry,self.c.delivery,self.i,now=self.now)['rows']
        self.assertTrue(rows[0]['due'])
        self.assertIn('do not resend',rows[0]['next_action'])
        self.v.revoke(self.i)
        self.assertEqual(self.rows(),[])
        self.assertEqual(review(self.root,self.v.key,self.now)['orphaned_request_review'],0)
    def test_wrong_owner_and_valid_link(self):
        ledger=self.c.exposure_ledger(self.v)
        e=ledger.add(self.v,self.j,self.c.broker('apollo'),'https://apollo.io/fictional',{'legal_name':'Other Synthetic'},attested=True,now=self.now)
        own=self.completed(self.j,e)
        wrong=self.completed(self.i,e)
        self.assertEqual([r['id'] for r in self.rows()],[wrong])
        before=digest(self.root/'exposures.vault')
        self.assertEqual(review(self.root,self.v.key,self.now)['orphaned_request_review'],1)
        self.assertEqual(digest(self.root/'exposures.vault'),before)
        self.assertNotIn(own,str(self.rows()))
