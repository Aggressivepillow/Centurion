import tempfile,unittest
from datetime import date,timedelta
from privacy_guardian.planning import PLANNING_ROUTES,ROUTES
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.batch_review import prepare
from privacy_guardian.auto_send import DESTINATIONS
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.expanded_routes import CHECKED,EMAILS,ASSISTED,FORM_REVIEWED,MANUAL_FORMS,NO_EMAIL,NOT_RETRIED,PEOPLE_SEARCH,RECHECKED,UNCONFIRMED,ADDED,MOVED,SHARES,AUDITED,NOT_OPENED,FORM_UNSEEN,EMAIL_NOTES,check_note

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
            day=date.fromisoformat(FORM_REVIEWED.get(pid,'2026-12-21'))
            self.assertEqual(reviewed_url(pid, day), url)
            with self.assertRaises(ValueError):
                reviewed_url(pid, day-timedelta(days=1))
            with patch.dict(PROCEDURES[pid], form=url+'/other'):
                with self.assertRaises(ValueError):
                    reviewed_url(pid, day)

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
        # The owner approved checked marketing companies for scheduled sending on January 1, 2027. Crunchbase offers this to Texans only.
        for pid in ('privacy-semcasting-com','privacy-ventiveiq-com','privacy-anteriad-com'):self.assertIn(pid,DESTINATIONS)
        self.assertIn('privacy-crunchbase-com',EMAILS);self.assertNotIn('privacy-crunchbase-com',DESTINATIONS)

    def test_registry_companies_are_by_hand_only(self):
        from urllib.parse import urlsplit
        from privacy_guardian.expanded_routes import REGISTRY_FORMS,REGISTRY_NOTES
        from privacy_guardian.operations import PROCEDURES
        from privacy_guardian.outbound import BY_EMAIL,PROCEDURES as LETTERS
        from privacy_guardian.playwright_assist import PREFILL
        self.assertEqual(len(REGISTRY_FORMS),82)
        # They join no approval the owner already gave: no email address, scheduled recipient or prefill.
        for group in (DESTINATIONS,BY_EMAIL,EMAILS,LETTERS,PREFILL,UNCONFIRMED):self.assertTrue(set(REGISTRY_FORMS).isdisjoint(group))
        routed={pid:domain for domain,(kind,pid) in PLANNING_ROUTES.items() if kind=='form' and domain!='tracers.com'}
        for pid,(_,url,_) in REGISTRY_FORMS.items():
            host=urlsplit(url).hostname;domain=routed[pid]
            self.assertTrue(host==domain or host.endswith('.'+domain),pid)
            self.assertIn(PROCEDURES[pid]['reviewed'],(CHECKED,RECHECKED,ADDED,MOVED))
            self.assertIn(REGISTRY_NOTES[pid],PROCEDURES[pid]['note'])
            self.assertIn(SHARES,PROCEDURES[pid]['note'])
        self.assertEqual(PLANNING_ROUTES['tracers.com'],('form','enformion-privacy'))
        self.assertIn('date of birth',PROCEDURES['peoplesearcher-privacy']['note'])

    def test_companies_that_refuse_email_get_their_form(self):
        from privacy_guardian.operations import PROCEDURES as FORMS
        from privacy_guardian.outbound import BY_EMAIL,PROCEDURES,build_request
        from privacy_guardian.route_check import routes
        self.assertTrue(set(NO_EMAIL)<=set(PROCEDURES))  # earlier requests keep their name
        self.assertFalse(set(NO_EMAIL)&(set(DESTINATIONS)|BY_EMAIL|{pid for _,pid in PLANNING_ROUTES.values()}))
        self.assertFalse(set(NO_EMAIL)&{r['procedure_id'] for r in routes()})
        for domain,pid in (('simiocloud.com','simiocloud-optout'),('clickagy.com','clickagy-privacy'),
                           ('datasys.com','datasys-privacy'),('statsocial.com','statsocial-optout'),('zoominfo.com','zoominfo-assisted')):
            self.assertEqual(PLANNING_ROUTES[domain],('form',pid))
        with tempfile.TemporaryDirectory() as t:
            v=Vault(DesktopCore(t).vaultfile,generate_key())
            i=v.put({'legal_name':'Synthetic Owner','emails':'test@example.invalid'},'self')
            for pid in NO_EMAIL:
                with self.assertRaisesRegex(ValueError,'by email'):build_request(v,i,pid,'test@example.invalid',today=date(2026,12,22))
        self.assertEqual(EMAILS['privacy-affinity-co']['recipient'],'support@affinity.co')
        # Every form says whether the last check reached it, and an unconfirmed one keeps its older review date.
        self.assertTrue(set(UNCONFIRMED)<=set(FORMS)|set(EMAILS))
        for pid,p in FORMS.items():
            if pid in UNCONFIRMED:text='Not confirmed on '+(CHECKED if pid in NOT_RETRIED else RECHECKED)
            elif pid in NOT_OPENED:text='The page last opened on '+FORM_REVIEWED.get(pid,CHECKED)+'. Not confirmed on '+AUDITED+': '+NOT_OPENED[pid]
            else:text='The page opened on '+AUDITED
            self.assertIn(text,p['note'])
            self.assertEqual(pid in FORM_UNSEEN,'Its form was not read that day' in p['note'])
        self.assertNotIn('mylife-deletion',UNCONFIRMED);self.assertIn('birth year',FORMS['mylife-deletion']['note'])
        for pid in UNCONFIRMED:self.assertLess({**FORMS,**EMAILS}[pid]['reviewed'],CHECKED)

    def test_broker_data_check(self):
        from privacy_guardian.operations import PROCEDURES as FORMS
        from privacy_guardian.form_fill import READY
        known=set(FORMS)|set(EMAILS)
        for group in (NOT_OPENED,FORM_UNSEEN,EMAIL_NOTES):self.assertTrue(set(group)<=known)
        # Each route has one result, and a form whose boxes were matched live is never called unread.
        self.assertFalse(set(NOT_OPENED)&(FORM_UNSEEN|set(UNCONFIRMED)))
        self.assertFalse(set(READY)&(set(NOT_OPENED)|FORM_UNSEEN|set(UNCONFIRMED)))
        self.assertEqual(EMAILS['privacy-ispot-tv']['recipient'],'privacy+ispot@ispot.tv')
        self.assertEqual(FORMS['acxiom-us-privacy']['form'],'https://www.acxiom.com/optout/')
        self.assertIn('read on '+AUDITED+' and gives this address',check_note('privacy-circana-com'))
        self.assertIn('Not confirmed on '+AUDITED,check_note('privacy-beenverified-com'))
        self.assertIn('advertising ID',check_note('privacy-azira-com'))
        # Nobody who needs an advertising ID, which the letter lacks, is emailed automatically.
        self.assertFalse({p for p,n in EMAIL_NOTES.items() if 'advertising ID' in n}&set(DESTINATIONS))

    def test_review_ready_and_separate_from_automation(self):
        extra=set(PLANNING_ROUTES)-set(ROUTES)
        self.assertEqual(len(extra),299)
        # Only the owner-approved subset may be scheduled, each pinned to its reviewed address.
        self.assertEqual(len(set(EMAILS)&set(DESTINATIONS)),31)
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
            rows=prepare(*args,today=date(2026,12,31))['items']
            self.assertEqual(len(rows),299)
            for row in rows:
                pid=row['procedure_id'];preview=row['preview']
                if pid in EMAILS:self.assertEqual(preview['recipient'],EMAILS[pid]['recipient'])
                else:self.assertEqual(preview['form'],{**ASSISTED,**MANUAL_FORMS}[pid][1])
            self.assertEqual(prepare(*args,today=date(2027,4,1))['items'],[])
            c.set_paused(True,confirmed=True)
            self.assertEqual(prepare(*args,today=date(2026,12,31))['items'],[])
            self.assertFalse(c.delivery.list())
