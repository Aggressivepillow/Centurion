"""Sites added after comparing the catalog with a public opt-out checklist, and the order they are shown in. No network."""
import unittest
from datetime import date
from unittest import mock
from privacy_guardian import by_hand,search_flow
from privacy_guardian.auto_send import DESTINATIONS
from privacy_guardian.expanded_routes import STATE_LIMIT
from privacy_guardian.operations import PROCEDURES as FORMS
from privacy_guardian.outbound import BY_EMAIL,PROCEDURES as EMAILS
from privacy_guardian.planning import DO_FIRST,PLANNING_ROUTES,first_rank
from privacy_guardian.research_handoff import LEADS
from privacy_guardian.self_search import sites
from tests import test_self_search as base

READ={'radaris.com':'radaris-removal','unpan.org':'unpan-optout','thisnation.com':'thisnation-removal','unmask.com':'unmask-optout',
      'truepeoplesearch.net':'truepeoplesearchnet-removal','veripages.com':'veripages-optout'}
NOT_READ=('smartbackgroundchecks.com','411.com','clustal.org','nictusa.com','menstoppingviolence.org','spyfly.com','unitedstatesphonebook.com','voterrecords.com')

class Checklist(base.Base):
    def test_added_sites_can_be_searched_and_are_by_hand_only(self):
        listed={b.domain:known for b,known in sites(self.core.registry,today=date(2026,12,31))}
        for domain,pid in READ.items():
            self.assertEqual(PLANNING_ROUTES[domain],('form',pid));self.assertTrue(listed[domain]);self.assertIn(pid,FORMS)
        for domain in NOT_READ:
            # Nobody could read these forms, so they stay leads and never count as a confirmed route.
            self.assertNotIn(domain,PLANNING_ROUTES);self.assertIn(domain,LEADS);self.assertFalse(listed[domain])
        for group in (EMAILS,BY_EMAIL,DESTINATIONS):self.assertFalse(set(READ.values())&set(group))
        self.assertFalse(any(p['target'] in (*READ,*NOT_READ) for p in EMAILS.values()))
        for domain in ('addresses.com','publicrecords.com'):self.assertEqual(PLANNING_ROUTES[domain],('form','peopleconnect-suppression'))

    def test_do_first_order(self):
        listed=[b.domain for b,_ in sites(self.core.registry,today=date(2026,12,31))]
        self.assertEqual(listed[:len(DO_FIRST)],list(DO_FIRST));self.assertEqual(len(set(DO_FIRST)),len(DO_FIRST))
        self.assertEqual(first_rank('unknown.example'),len(DO_FIRST))
        for domain in DO_FIRST:self.assertTrue(domain in PLANNING_ROUTES or domain in LEADS,domain)

    def test_next_steps_follow_the_order_and_explain(self):
        brokers={b.domain:b for b in self.core.registry.list()}
        pages=[(brokers[d],{'url':f'https://{d}/fictional','profile_id':self.pid}) for d in
               ('unpan.org','truepeoplesearch.com','clustal.org','infotracer.com','spokeo.com','beenverified.com','fastpeoplesearch.com')]
        with mock.patch.object(search_flow,'saved',return_value=pages):
            emails,manual=search_flow.steps(mock.Mock(core=self.core),self.v,self.pid,today=date(2026,12,31))
        self.assertEqual(list(emails),['privacy-beenverified-com','privacy-infotracer-com'])
        rows=list(manual.values())
        self.assertEqual([r['domain'] for r in rows],['spokeo.com','truepeoplesearch.com','clustal.org','unpan.org','fastpeoplesearch.com'])
        self.assertEqual([r['first'] for r in rows],[True,True,True,False,False])
        self.assertTrue(rows[1]['note'].startswith(STATE_LIMIT));self.assertIn(STATE_LIMIT,rows[4]['note'])
        self.assertIn('could not confirm',rows[2]['note'])
        self.assertEqual(by_hand.asks('x',rows[2]),(('page','email'),by_hand.GUIDES))
        self.assertEqual(by_hand.asks('unpan-optout',rows[3]),(('page','email'),by_hand.KNOWN))

if __name__=='__main__':unittest.main()
