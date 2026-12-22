import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from datetime import datetime,timezone,timedelta
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.discovery_coverage import report
from privacy_guardian.guided_review import Session

class DiscoveryCoverageTests(unittest.TestCase):
    def setUp(self):
        t=TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name)
        self.c=DesktopCore(self.root);self.v=Vault(self.root/'identity.vault',generate_key())
        self.i=self.v.put({'legal_name':'Synthetic Person','emails':'synthetic@example.invalid'},'self')
        self.j=self.v.put({'legal_name':'Other Synthetic Person'},'self')
        self.now=datetime(2026,12,14,tzinfo=timezone.utc)
    def report(self,i,now=None):
        return report(self.root,self.v,self.c.registry,i,now=now or self.now)
    def test_coverage_and_isolation(self):
        a=self.report(self.i)
        self.assertGreater(a['counts']['directory_domains'],a['counts']['eligible_domains'])
        self.assertEqual(a['counts']['reviewed_domains'],0)
        watch=self.c.discovery_watch(self.v)
        w=watch.add(self.i,self.c.broker('apollo'),confirmed=True,now=self.now)
        watch.record(w,'no_results',attested=True,now=self.now)
        a=self.report(self.i)
        self.assertEqual(a['counts']['reviewed_domains'],1)
        self.assertEqual(a['outcomes']['no_results'],1)
        self.assertFalse(a['absence_verified'])
        self.assertEqual(self.report(self.j)['counts']['reviewed_domains'],0)
        self.assertGreater(self.report(self.i,self.now+timedelta(days=91))['counts']['ineligible_watched_domains'],0)
        self.v.revoke(self.i)
        with self.assertRaises(ValueError):self.report(self.i)
    def test_guided_contact_explicit_and_scoped(self):
        watch=self.c.discovery_watch(self.v)
        watch.add(self.i,self.c.broker('apollo'),confirmed=True,now=self.now)
        s=Session(self.root,self.v,self.c.registry,self.i,confirmed=True,now=self.now)
        seen=[]
        with self.assertRaises(ValueError):s.launch_contact('apollo','emails','synthetic@example.invalid','google',confirmed=True,now=self.now,opener=seen.append)
        with self.assertRaises(ValueError):s.launch_contact('apollo','emails','other@example.invalid','google',confirmed=True,contact_confirmed=True,now=self.now,opener=seen.append)
        self.assertTrue(s.launch_contact('apollo','emails','synthetic@example.invalid','google',confirmed=True,contact_confirmed=True,now=self.now,opener=lambda u:seen.append(u) or True))
        from urllib.parse import urlsplit,parse_qs
        query=parse_qs(urlsplit(seen[0]).query)['q'][0]
        self.assertIn('site:apollo.io',query);self.assertIn('synthetic@example.invalid',query);self.assertNotIn('Synthetic Person',query)
        s.record('apollo','potential_match',attested=True,now=self.now)
        self.assertEqual(self.report(self.i)['outcomes']['potential_match'],1)

    def test_changed_domain_conflict_not_counted_as_unenrolled(self):
        from privacy_guardian.registry import Broker
        watch=self.c.discovery_watch(self.v)
        watch.add(self.i,Broker('apollo','Synthetic changed','example.invalid','professional'),confirmed=True,now=self.now)
        a=self.report(self.i)
        row=next(r for r in a['rows'] if r['domain']=='apollo.io')
        self.assertEqual(row['watch'],'alias_conflict')
        self.assertFalse(row['reviewed'])
        self.assertIsNone(row['watch_id'])
        self.assertGreaterEqual(a['counts']['alias_conflict_domains'],1)

    def test_maturity_and_freshness_are_exclusive_and_conservative(self):
        initial=self.report(self.i)
        self.assertEqual(sum(initial['maturity'].values()),initial['counts']['directory_domains'])
        self.assertEqual(sum(initial['freshness'].values()),initial['counts']['eligible_domains'])
        self.assertGreater(initial['maturity']['current_documented_route'],0)
        self.assertGreater(initial['maturity']['directory_only'],0)
        w=self.c.discovery_watch(self.v)
        i=w.add(self.i,self.c.broker('apollo'),confirmed=True,now=self.now)
        self.assertEqual(self.report(self.i)['freshness']['enrolled_no_outcome'],1)
        w.record(i,'blocked',attested=True,now=self.now)
        self.assertEqual(self.report(self.i)['freshness']['inconclusive_or_deferred'],1)
        w.record(i,'no_results',attested=True,now=self.now+timedelta(days=1))
        self.assertEqual(self.report(self.i)['freshness']['invalid_or_future_review'],1)
        next_day=self.report(self.i,self.now+timedelta(days=1))
        self.assertEqual(next_day['freshness']['current_recorded_review'],1)
        self.assertFalse(next_day['absence_verified'])
        self.assertEqual(self.report(self.j)['freshness']['current_recorded_review'],0)
        later=self.report(self.i,self.now+timedelta(days=100))
        self.assertEqual(later['maturity']['current_documented_route'],0)
        self.assertGreater(later['maturity']['stale_documented_route'],0)
        self.assertEqual(sum(later['freshness'].values()),later['counts']['eligible_domains'])
