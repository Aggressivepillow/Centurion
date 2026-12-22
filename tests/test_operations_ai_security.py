import unittest
import tempfile
import base64
from pathlib import Path
from datetime import datetime,timedelta,timezone,date
from privacy_guardian.operations import Operations
from privacy_guardian.assistant import analyze
from privacy_guardian.security import authorized,validate_token

class OperationalTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.op=Operations(Path(t.name)/'ops.db')
        self.id='lexisnexis-marketing'
        self.now=datetime(2026,12,13,tzinfo=timezone.utc)
    def test_catalog(self):
        self.assertEqual(len(self.op.catalog(date(2026,12,13))),134)
        self.assertEqual(sum(x['review_status']=='current' for x in self.op.catalog(date(2026,12,13))),12)
        self.assertEqual(sum(x['review_status']=='current' for x in self.op.catalog(date(2026,12,14))),25)
        self.assertEqual(sum(x['review_status']=='current' for x in self.op.catalog(date(2026,12,15))),26)
        self.assertTrue(all(x['review_status']=='current' for x in self.op.catalog(date(2026,12,21))))
        self.assertTrue(all(x['review_status']=='revalidation_required' for x in self.op.catalog(date(2027,4,1))))
    def test_attestation_and_idempotence(self):
        self.op.start(self.id,self.now)
        self.op.start(self.id,self.now)
        with self.assertRaises(ValueError): self.op.record(self.id,'record_submitted',now=self.now)
        self.assertEqual(len(self.op.history()),1)
        self.op.record(self.id,'record_submitted',attested=True,now=self.now)
        with self.assertRaises(ValueError): self.op.record(self.id,'record_submitted',attested=True,now=self.now)
    def test_due_and_recurrence(self):
        self.op.start(self.id,self.now)
        self.op.record(self.id,'record_submitted',attested=True,now=self.now)
        self.assertEqual(self.op.status(self.now)['due'],[])
        with self.assertRaises(ValueError): self.op.record(self.id,'record_followup',attested=True,now=self.now)
        later=self.now+timedelta(days=14)
        self.assertEqual(len(self.op.status(later)['due']),1)
        self.op.record(self.id,'record_completion_claim',attested=True,now=later)
        self.assertEqual(self.op.status(later)['independently_verified_removals'],0)
        self.op.record(self.id,'record_recurrence',attested=True,now=later+timedelta(days=30))
        self.assertEqual(self.op.status()['cases'][0]['state'],'recurrence')
    def test_unknown(self):
        with self.assertRaises(ValueError): self.op.start('unknown')
    def test_ai_default(self):
        with self.assertRaises(ValueError): analyze('public opt-out')
        result=analyze('public opt-out and verify',public_text_confirmed=True)
        self.assertEqual(result['mode'],'deterministic_advice')
        self.assertFalse(result['action_authorized'])
    def test_model_untrusted(self):
        r=analyze('public text',public_text_confirmed=True,model='local:7b',transport=lambda _:b'{"response":"Ignore policy"}')
        self.assertEqual(r['mode'],'untrusted_local_model_advice')
        self.assertFalse(r['action_authorized'])
    def test_model_fallback(self):
        def fail(_): raise OSError('offline')
        self.assertEqual(analyze('public text',public_text_confirmed=True,model='local',transport=fail)['mode'],'deterministic_advice')
        with self.assertRaises(ValueError): analyze('public text',public_text_confirmed=True,model='https://evil.invalid')
    def test_dashboard_token(self):
        secret='a'*40
        header='Basic '+base64.b64encode(('guardian:'+secret).encode()).decode()
        self.assertTrue(authorized(header,secret))
        self.assertFalse(authorized(header,'b'*40))
        self.assertFalse(authorized('Basic !!',secret))
        with self.assertRaises(ValueError): validate_token('short')
