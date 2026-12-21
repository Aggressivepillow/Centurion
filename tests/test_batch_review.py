"""Batch approval queue: read-only preparation with stale-item detection."""
import socket
import tempfile
import unittest
from datetime import datetime,timezone,date
from pathlib import Path
from unittest import mock
from privacy_guardian.batch_review import prepare,still_current
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.vault import Vault,generate_key

TODAY=date(2026,12,16)

class BatchReviewTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);self.c=DesktopCore(self.root)
        self.v=Vault(self.root/'identity.vault',generate_key())
        self.attrs={'legal_name':'Fictional Batch Subject','emails':'batch@example.invalid','phones':'5555550100'}
        self.i=self.v.put(self.attrs,'self')
        self.now=datetime(2026,12,16,tzinfo=timezone.utc)
    def add(self,broker,attrs=None):
        b=self.c.broker(broker)
        return self.c.exposure_ledger(self.v).add(self.v,self.i,b,'https://'+b.domain+'/fictional',attrs or self.attrs,attested=True,now=self.now)
    def prep(self):
        return prepare(self.root,self.v,self.c.registry,self.c.delivery,self.c.operations,today=TODAY)

    def test_ready_items_held_items_and_previews_without_profile_values(self):
        email=self.add('apollo');form=self.add('intelius');held=self.add('spokeo')
        with mock.patch.object(socket,'create_connection',side_effect=AssertionError('network')):
            result=self.prep()
        self.assertEqual(result['status'],'ready')
        by_id={i['exposure_id']:i for i in result['items']}
        self.assertEqual(set(by_id),{email,form})
        self.assertEqual(by_id[email]['preview']['route'],'email')
        self.assertIn('@',by_id[email]['preview']['recipient'])
        self.assertEqual(by_id[form]['preview']['route'],'official_form')
        self.assertTrue(by_id[form]['preview']['form'].startswith('https://'))
        self.assertEqual([h['exposure_id'] for h in result['held']],[held])
        self.assertEqual(result['held'][0]['reason'],'research_procedure')
        text=repr(result)
        for value in self.attrs.values():self.assertNotIn(value,text)
        self.assertEqual(result['items'][0]['exposure_id'],form)
        self.assertEqual(by_id[form]['priority'],'Public listing')
        from privacy_guardian.batch_review import priority
        data={'confidence':'high_confidence','state':'observed_recurrence'}
        self.assertEqual(priority(data,self.c.broker('apollo')),'Returned')
        data['confidence']='manual_review'
        self.assertEqual(priority(data,self.c.broker('apollo')),'Verify identity')
        # Preparing never reserves requests or trackers.
        self.assertEqual(self.c.delivery.list(),[]);self.assertEqual(self.c.operations.status()['cases'],[])

    def test_pause_and_recovery_prepare_nothing(self):
        self.add('apollo')
        self.c.set_paused(True,confirmed=True)
        self.assertEqual(self.prep(),{'status':'external_actions_paused','items':[],'held':[]})
        self.c.set_paused(False,confirmed=True)
        (self.root/'RECOVERY_REVIEW_REQUIRED').touch()
        self.assertEqual(self.prep()['status'],'inspection_recovery')

    def test_item_goes_stale_when_plan_or_evidence_changes(self):
        self.add('apollo')
        item=self.prep()['items'][0]
        args=(self.root,self.v,self.c.registry,self.c.delivery,self.c.operations)
        self.assertTrue(still_current(*args,item,today=TODAY))
        self.c.delivery.reserve(self.i,'apollo-privacy',self.now)
        self.assertFalse(still_current(*args,item,today=TODAY))

    def test_revoked_profile_not_ready(self):
        self.add('apollo')
        self.v.revoke(self.i)
        result=self.prep()
        self.assertEqual(result['items'],[])
        self.assertEqual(result['held'][0]['reason'],'authorization_review')

    def test_empty_plan(self):
        self.assertEqual(self.prep()['status'],'nothing_planned')

if __name__=='__main__':
    unittest.main()
