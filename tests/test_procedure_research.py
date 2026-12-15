import tempfile
import unittest
from pathlib import Path
from datetime import date,timedelta
from privacy_guardian.registry import Registry
from privacy_guardian.procedure_research import Research,public_url
from privacy_guardian.controls import set_paused
from privacy_guardian.planning import ROUTES

class ProcedureResearchTests(unittest.TestCase):
    def test_revision_export_and_no_promotion(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);reg=Registry(root/'registry.db');reg.seed()
            r=Research(root,reg);day=date(2026,12,14)
            data=dict(policy='https://www.spokeo.com/privacy',form='https://www.spokeo.com/optout',scope='listing_suppression',requirements=['email','captcha'],outcome='policy_and_form_observed',today=day)
            with self.assertRaises(ValueError):r.record('spokeo',**data)
            self.assertEqual(r.record('spokeo',**data,attested=True),1)
            self.assertEqual(r.record('spokeo',**data,attested=True),1)
            self.assertEqual(r.record('spokeo',**(data|{'requirements':['email'],'today':day+timedelta(days=1)}),attested=True),2)
            self.assertEqual(len(r.history('spokeo',today=day+timedelta(days=1))),2)
            self.assertEqual(r.history('spokeo',today=day+timedelta(days=92))[0]['review_status'],'revalidation_required')
            with self.assertRaises(ValueError):r.record('spokeo',**data,attested=True)
            output=root/'public.json';result=r.export('spokeo',output,confirmed=True)
            self.assertFalse(result['submission_enabled']);self.assertFalse(result['independently_verified'])
            self.assertNotIn('spokeo.com',ROUTES)
            self.assertFalse((root/'identity.vault').exists())
            with self.assertRaises(FileExistsError):r.export('spokeo',output,confirmed=True)
            seen=[]
            self.assertTrue(r.visit('spokeo','homepage',confirmed=True,opener=lambda url:seen.append(url) or True))
            self.assertEqual(seen,['https://spokeo.com/'])
            set_paused(root,True,confirmed=True)
            with self.assertRaises(ValueError):r.visit('spokeo','homepage',confirmed=True,opener=lambda u:self.fail())
    def test_url_and_schema_restrictions(self):
        for url in ('https://evil.invalid/privacy','https://www.spokeo.com@evil.invalid/privacy','https://www.spokeo.com/privacy?email=x','https://spokeo.com/record/123','https://spokeo.com/privacy#x','https://spokeo.com/%61','http://spokeo.com/privacy','https://spokeo.com/privacy?'):
            with self.assertRaises(ValueError):public_url('spokeo.com',url)
        self.assertEqual(public_url('spokeo.com','https://www.spokeo.com/privacy-policy'),'https://www.spokeo.com/privacy-policy')
