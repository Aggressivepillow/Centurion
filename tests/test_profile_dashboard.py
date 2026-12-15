import tempfile
import unittest
from pathlib import Path
from datetime import datetime,timezone
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.profile_dashboard import snapshot

class DashboardTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);self.core=DesktopCore(self.root)
        self.v=Vault(self.root/'identity.vault',generate_key())
        self.i=self.v.put({'legal_name':'Synthetic Owner'},'self')
        self.j=self.v.put({'legal_name':'Synthetic Other'},'self')
        self.now=datetime(2026,12,13,tzinfo=timezone.utc)
    def dashboard(self,i):
        return snapshot(self.root,self.v,self.core.registry,self.core.delivery,i,now=self.now)
    def test_no_records_does_not_imply_safety(self):
        d=self.dashboard(self.i)
        self.assertEqual(d['coverage'],'unknown')
        self.assertFalse(d['verified_deletion_inferred'])
        self.assertEqual(d['external_requests'],0)
        self.assertEqual([m['value'] for m in d['metrics']],[0,0,0,0])
        self.assertGreater(d['details']['discovery_coverage']['not_enrolled_domains'],0)
    def test_profile_scoped_counts(self):
        w=self.core.discovery_watch(self.v)
        b=self.core.broker('apollo')
        w.add(self.i,b,confirmed=True,now=self.now)
        w.add(self.j,b,confirmed=True,now=self.now)
        self.core.delivery.reserve(self.j,'apollo-privacy',now=self.now)
        d=self.dashboard(self.i)
        self.assertEqual([m['value'] for m in d['metrics']],[0,0,1,0])
        self.assertEqual(d['details']['email_review']['due'],0)
        self.assertEqual(d['details']['discovery_coverage']['due_domains'],1)
        self.assertNotIn(self.i,str(d));self.assertNotIn(self.j,str(d))
        self.assertNotIn('Synthetic Owner',str(d))
        self.assertEqual(self.dashboard(self.j)['details']['email_review']['due'],1)
    def test_revoked_and_directory_mismatch(self):
        self.v.revoke(self.i)
        with self.assertRaises(ValueError):self.dashboard(self.i)
        with tempfile.TemporaryDirectory() as other:
            c=DesktopCore(Path(other))
            with self.assertRaises(ValueError):snapshot(self.root,self.v,c.registry,self.core.delivery,self.j,now=self.now)

    def test_due_email_and_discovery_conflicts_are_prioritized(self):
        from privacy_guardian.registry import Broker
        self.core.delivery.reserve(self.i,'apollo-privacy',now=self.now)
        self.core.discovery_watch(self.v).add(self.i,Broker('apollo','Synthetic changed','example.invalid','professional'),confirmed=True,now=self.now)
        d=self.dashboard(self.i)
        priorities={row['code']:row for row in d['priorities']}
        self.assertEqual(priorities['due_email_reviews']['count'],1)
        self.assertGreaterEqual(priorities['discovery_alias_conflicts']['count'],1)
        self.assertNotIn('due_email_reviews',{r['code'] for r in self.dashboard(self.j)['priorities']})
        self.assertNotIn('discovery_alias_conflicts',{r['code'] for r in self.dashboard(self.j)['priorities']})
        self.assertFalse(d['verified_deletion_inferred'])

    def test_route_maturity_is_visible_without_claiming_removals(self):
        d=self.dashboard(self.i)
        maturity=d['details']['directory_route_maturity']
        freshness=d['details']['eligible_review_freshness']
        self.assertEqual(sum(maturity.values()),d['details']['discovery_coverage']['directory_domains'])
        self.assertEqual(sum(freshness.values()),d['details']['discovery_coverage']['eligible_domains'])
        self.assertEqual(freshness['current_recorded_review'],0)
        self.assertFalse(d['verified_deletion_inferred'])

    def test_consolidated_overview_counts_and_scope(self):
        from privacy_guardian.account_cleanup import add as account
        from privacy_guardian.breach_remediation import add as breach
        from privacy_guardian.custom_removal import intake
        account(self.root,self.v,self.i,'account.example.invalid',confirmed=True,consequences_reviewed=True,now=self.now)
        breach(self.root,self.v,self.i,'breach.example.invalid',confirmed=True,now=self.now)
        intake(self.root,self.v,self.core.registry,self.i,'https://custom.example.invalid/synthetic',confirmed=True,now=self.now)
        d=self.dashboard(self.i)
        rows={(r['area'],r['metric']):r for r in d['overview']}
        for key in (('Account cleanup','Due account cases'),('Breach remediation','Cases with pending steps'),('Custom removal','Due tracker rows')):
            self.assertEqual((rows[key]['value'],rows[key]['total']),(1,1))
        verified=rows['Verification','Independently verified backend deletions']
        self.assertEqual(verified['value'],0);self.assertIsNone(verified['total'])
        self.assertNotIn('example.invalid',str(d))
        other={(r['area'],r['metric']):r for r in self.dashboard(self.j)['overview']}
        self.assertEqual(other['Breach remediation','Cases with pending steps']['value'],0)
        self.assertEqual(other['Custom removal','Due tracker rows']['total'],0)
        self.assertFalse(d['verified_deletion_inferred'])
    def test_overview_rejects_inconsistent_local_counts(self):
        from privacy_guardian.dashboard_overview import overview
        d=self.dashboard(self.i)['details']
        d['account_cleanup']['due']=1
        with self.assertRaises(ValueError):overview(d)
