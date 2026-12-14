import unittest
import tempfile
from pathlib import Path
from datetime import date,datetime,timezone,timedelta
from privacy_guardian.research import load,import_research
from privacy_guardian.registry import Registry
from privacy_guardian.browser_assist import open_procedure,reviewed_url
from privacy_guardian.operations import Operations
from privacy_guardian.reminders import due_summary

class ResearchAssistTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root=Path(t.name)
    def test_attributed_directory(self):
        meta,rows=load()
        self.assertEqual(meta['license'],'CC BY 4.0')
        self.assertGreaterEqual(len(rows),900)
        self.assertTrue(all(x.readiness()=='unverified' for x in rows))
        self.assertEqual(len({x.id for x in rows}),len(rows))
    def test_import_idempotent(self):
        r=Registry(self.root/'r.db')
        r.seed()
        first=import_research(r)
        self.assertGreaterEqual(first['coverage']['known'],900)
        self.assertEqual(first['coverage']['live_integrations'],0)
        self.assertEqual(import_research(r)['added'],0)
        self.assertEqual(first['coverage']['known'],len(r.list()))
    def test_browser_handoff(self):
        seen=[]
        d=date(2026,12,13)
        self.assertTrue(open_procedure('peopleconnect-suppression',confirmed=True,today=d,opener=lambda u:seen.append(u) or True))
        self.assertEqual(seen,['https://suppression.peopleconnect.us/login'])
        with self.assertRaises(ValueError): open_procedure('peopleconnect-suppression',today=d,opener=lambda u:seen.append(u))
        with self.assertRaises(ValueError): reviewed_url('peopleconnect-suppression',date(2027,4,1))
        with self.assertRaises(ValueError): reviewed_url('research-unknown',d)
        self.assertEqual(len(seen),1)
    def test_due_reminder(self):
        op=Operations(self.root/'ops.db')
        t=datetime(2026,12,13,tzinfo=timezone.utc)
        op.start('peopleconnect-suppression',t)
        op.record('peopleconnect-suppression','record_submitted',attested=True,now=t)
        self.assertEqual(due_summary(op,t)['due_count'],0)
        self.assertEqual(due_summary(op,t+timedelta(days=14))['due_count'],1)
