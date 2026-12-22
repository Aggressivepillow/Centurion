import tempfile,unittest
from datetime import date
from privacy_guardian.planning import PLANNING_ROUTES,ROUTES
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.batch_review import prepare
from privacy_guardian.auto_send import DESTINATIONS
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.expanded_routes import EMAILS,ASSISTED,MANUAL_FORMS,PEOPLE_SEARCH

class Planning(unittest.TestCase):
    def test_manual_routes(self):
        from unittest.mock import patch
        from privacy_guardian.browser_assist import reviewed_url, PROCEDURES
        from privacy_guardian.playwright_assist import PREFILL
        self.assertEqual(PLANNING_ROUTES['leadiq.com'], ('form','leadiq-removal'))
        self.assertEqual(PLANNING_ROUTES['uplead.com'], ('form','uplead-deletion'))
        self.assertEqual(PLANNING_ROUTES['getcontact.com'], ('form','getcontact-visibility'))
        self.assertEqual(PLANNING_ROUTES['publicinfoservices.com'], ('form','publicinfoservices-deletion'))
        self.assertNotIn('privacy.leadiq.com', PLANNING_ROUTES)
        for domain, pid in (('mylife.com','mylife-deletion'), ('usa-people-search.com','usapeoplesearch-optout'),
                            ('searchpeoplefree.com','searchpeoplefree-optout'), ('peoplesearchnow.com','peoplesearchnow-optout'),
                            ('advancedbackgroundchecks.com','advancedbackgroundchecks-optout'), ('checkpeople.com','checkpeople-suppression'),
                            ('ufind.name','ufind-removal'), ('whitepages.com','whitepages-suppression'), ('rocketreach.co','rocketreach-removal'), ('swordfish.ai','swordfish-removal'),
                            ('salesintel.io','salesintel-optout'), ('coresignal.com','coresignal-privacy'),
                            ('hireez.com','hireez-sale-optout'), ('socialcatfish.com','socialcatfish-optout'),
                            ('spydialer.com','spydialer-optout'), ('searchbug.com','searchbug-optout'),
                            ('wiland.com','wiland-privacy'), ('melissa.com','melissa-privacy')):
            self.assertEqual(PLANNING_ROUTES[domain], ('form',pid))
        self.assertNotIn('apps.melissa.com', PLANNING_ROUTES)
        # The owner can pre-approve these emails, so they come before the same sites' manual forms.
        self.assertEqual(len(PEOPLE_SEARCH),11)
        for pid in PEOPLE_SEARCH:self.assertEqual(PLANNING_ROUTES[EMAILS[pid]['target']], ('email',pid))
        self.assertTrue(set(MANUAL_FORMS).isdisjoint(PREFILL))
        for pid, (_, url, _) in MANUAL_FORMS.items():
            self.assertEqual(reviewed_url(pid, date(2026,12,21)), url)
            with self.assertRaises(ValueError):
                reviewed_url(pid, date(2026,12,20))
            with patch.dict(PROCEDURES[pid], form=url+'/other'):
                with self.assertRaises(ValueError):
                    reviewed_url(pid, date(2026,12,21))

    def test_site_groups_added_december_21(self):
        from privacy_guardian.expanded_routes import COURT_RECORD_STATES
        from privacy_guardian.browser_assist import reviewed_url
        # One address answers for every state court-record site. The misspelled, unreachable directory entry stays out.
        self.assertEqual(len(set(COURT_RECORD_STATES)),48)
        for state in COURT_RECORD_STATES:self.assertEqual(PLANNING_ROUTES[state+'courtrecords.us'],('email','privacy-courtrecords-us'))
        self.assertNotIn('massachusetsscourtrecords.us',PLANNING_ROUTES)
        self.assertEqual(sum(d.endswith('arrests.org') for d in PLANNING_ROUTES),36)
        self.assertNotIn('ohioarrests-request',MANUAL_FORMS)
        for domain,pid in (('courtrec.com','courtrec-optout'),('publicrecords.us','publicrecordsus-optout'),('propertyrecs.com','propertyrecs-optout'),
                           ('fastpeoplesearch.com','fastpeoplesearch-optout'),('usphonebook.com','usphonebook-optout'),('alabamaarrests.org','alabamaarrests-request')):
            self.assertEqual(PLANNING_ROUTES[domain],('form',pid))
        self.assertEqual(reviewed_url('absolutepeoplesearch-optout',date(2026,12,21)),'https://absolutepeoplesearch.com/public.php?funct=optout')
        # Marketing additions were not approved for scheduled sending.
        for pid in ('privacy-semcasting-com','privacy-ventiveiq-com','privacy-anteriad-com','privacy-crunchbase-com'):
            self.assertIn(pid,EMAILS);self.assertNotIn(pid,DESTINATIONS)

    def test_review_ready_and_separate_from_automation(self):
        extra=set(PLANNING_ROUTES)-set(ROUTES)
        self.assertEqual(len(extra),216)
        # Only the owner-approved subset may be scheduled, each pinned to its reviewed address.
        self.assertEqual(len(set(EMAILS)&set(DESTINATIONS)),22)
        self.assertEqual(PEOPLE_SEARCH-set(DESTINATIONS),{'privacy-searchquarry-com'})  # not a registered broker
        self.assertEqual(ROUTES['zoominfo.com'],('form','zoominfo-assisted'))
        for pid in set(EMAILS)&set(DESTINATIONS):self.assertEqual(DESTINATIONS[pid],EMAILS[pid]['recipient'])
        with tempfile.TemporaryDirectory() as t:
            c=DesktopCore(t);v=Vault(c.vaultfile,generate_key())
            attrs={'legal_name':'Synthetic Owner','emails':'test@example.invalid','phones':'5555550100'}
            i=v.put(attrs,'self')
            brokers={b.domain:b for b in c.registry.list()}
            for domain in extra:
                c.exposure_ledger(v).add(v,i,brokers[domain],'https://'+domain+'/example',attrs,attested=True)
            args=c.root,v,c.registry,c.delivery,c.operations
            rows=prepare(*args,today=date(2026,12,21))['items']
            self.assertEqual(len(rows),216)
            for row in rows:
                pid=row['procedure_id'];preview=row['preview']
                if pid in EMAILS:self.assertEqual(preview['recipient'],EMAILS[pid]['recipient'])
                else:self.assertEqual(preview['form'],{**ASSISTED,**MANUAL_FORMS}[pid][1])
            self.assertEqual(prepare(*args,today=date(2027,4,1))['items'],[])
            c.set_paused(True,confirmed=True)
            self.assertEqual(prepare(*args,today=date(2026,12,21))['items'],[])
            self.assertFalse(c.delivery.list())
