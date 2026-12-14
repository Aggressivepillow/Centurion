import tempfile
import unittest
from pathlib import Path
from datetime import date,datetime,timezone,timedelta
from privacy_guardian.mail_watch import watch
from privacy_guardian.review_queue import queue
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.outbound import build_request
from privacy_guardian.operations import PROCEDURES

class Store:
    def guard(self):pass
class WatchTests(unittest.TestCase):
    def test_bounded_poll(self):
        emitted=[];calls=[]
        n=watch(Store(),None,'gmail',confirmed=True,polls=2,interval=900,emit=emitted.append,sleep=lambda _:None,reviewer=lambda *a,**kw:calls.append(kw) or [{'private':'never output'}])
        self.assertEqual(n,2)
        self.assertEqual(len(calls),2)
        self.assertEqual(emitted[0]['candidate_count'],1)
        self.assertNotIn('private',str(emitted))
        self.assertFalse(emitted[0]['case_state_changed'])
    def test_refusal(self):
        for kw in ({},{'confirmed':True,'interval':5},{'confirmed':True,'polls':24,'interval':3600}):
            with self.assertRaises(ValueError):watch(Store(),None,'gmail',**kw)
    def test_stop_on_failure(self):
        def fail(*a,**kw):raise OSError('private-token')
        rows=[]
        self.assertEqual(watch(Store(),None,'gmail',confirmed=True,emit=rows.append,reviewer=fail),0)
        self.assertEqual(rows[0]['status'],'review_stopped')
        self.assertNotIn('private-token',str(rows))
    def test_stop_signal(self):
        self.assertEqual(watch(Store(),None,'gmail',confirmed=True,stop=lambda:True,reviewer=lambda *a,**kw:self.fail()),0)

class ProcedureQueueTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);self.core=DesktopCore(self.root);self.v=Vault(self.root/'identity.vault',generate_key())
        self.i=self.v.put({'legal_name':'Synthetic','emails':'me@example.invalid','phones':'5555550100'},'self')
    def test_catalog_and_email(self):
        self.assertEqual(PROCEDURES['pdl-sale-optout']['scope'],'sale_sharing_opt_out')
        self.assertNotEqual(PROCEDURES['pdl-privacy']['scope'],PROCEDURES['pdl-sale-optout']['scope'])
        msg=build_request(self.v,self.i,'zoominfo-profile','me@example.invalid',today=date(2026,12,13))
        self.assertEqual(str(msg['To']),'privacy@zoominfo.com')
        self.assertIn('individual Professional Profile',msg.get_content())
        self.assertNotIn('5555550100',msg.get_content())
    def test_queue_and_revocation(self):
        now=datetime(2026,12,13,tzinfo=timezone.utc)
        self.core.operations.start('pdl-sale-optout',now)
        self.core.operations.record('pdl-sale-optout','record_submitted',attested=True,now=now)
        req=self.core.delivery.reserve(self.i,'zoominfo-profile',now)
        self.core.delivery.finish(req,'smtp_accepted',now)
        self.core.exposure_ledger(self.v).add(self.v,self.i,self.core.broker('spokeo'),'https://spokeo.com/fictional-record',self.v.get(self.i)['attributes'],attested=True,now=now)
        self.assertEqual(queue(self.root,self.v,now),[])
        later=now+timedelta(days=31)
        self.assertEqual({x['kind'] for x in queue(self.root,self.v,later)},{'manual_request','email_review','listing_review'})
        self.v.revoke(self.i)
        self.assertEqual({x['kind'] for x in queue(self.root,self.v,later)},{'manual_request','authorization_review'})
