import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from datetime import datetime,timezone,timedelta
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.breach_remediation import add,snapshot,record,STEPS
from privacy_guardian.service_cases import ServiceCases
from privacy_guardian.profile_report import report
from privacy_guardian.risk_triage import prioritize
from privacy_guardian.rotation import stage
from privacy_guardian.local_keys import unlock
from privacy_guardian.vault import Vault

class BreachRemediationTests(unittest.TestCase):
    def setUp(self):
        t=TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name)/'active';self.core=DesktopCore(self.root)
        self.secret='synthetic-breach-passphrase'
        self.v=self.core.initialize_vault(self.secret)
        self.i=self.v.put({'legal_name':'Synthetic Owner'},'self')
        self.j=self.v.put({'legal_name':'Other Synthetic'},'self')
        self.now=datetime(2026,12,15,tzinfo=timezone.utc)
    def view(self,i=None):
        return snapshot(self.root,self.v,i or self.i,now=self.now)
    def add(self,host='example.invalid'):
        return add(self.root,self.v,self.i,host,confirmed=True,now=self.now)
    def record(self,row,step,status,**kw):
        return record(self.root,self.v,self.i,row,step,status,now=self.now,**kw)
    def test_scoped_encrypted_steps_and_report(self):
        self.core.set_paused(True,confirmed=True)
        a=self.add();self.assertEqual(self.add()['id'],a['id'])
        row=self.view()['rows'][0]
        self.assertEqual(row['pending'],len(STEPS))
        self.assertEqual(self.view(self.j)['rows'],[])
        with self.assertRaises(ValueError):self.record(row,'password_reset','completed')
        with self.assertRaises(ValueError):self.record(row,'password_reset','password123',attested=True)
        with self.assertRaises(ValueError):record(self.root,self.v,self.j,row,'password_reset','completed',attested=True,now=self.now)
        result=self.record(row,'password_reset','completed',attested=True)
        self.assertFalse(result['breach_verified'])
        with self.assertRaises(ValueError):self.record(row,'mfa_review','completed',attested=True)
        updated=self.view()['rows'][0]
        self.assertEqual(updated['pending'],len(STEPS)-1)
        self.assertEqual(updated['state'],'planned')
        self.assertEqual(updated['next_review'],row['next_review'])
        self.assertNotIn(b'example.invalid',(self.root/'exposures.vault').read_bytes())
        d=report(self.root,self.v,self.i,self.core.delivery,now=self.now)
        self.assertEqual(d['breach_remediation']['pending_cases'],1)
        self.assertIn('pending_breach_remediation',{x['code'] for x in prioritize(d)['items']})
        self.v.revoke(self.i)
        with self.assertRaises(ValueError):self.view()
    def test_rotation_preserves_progress(self):
        a=self.add();self.record(self.view()['rows'][0],'notice_review','completed',attested=True)
        dest=self.root.parent/'rotated';new='new-synthetic-breach-passphrase'
        stage(self.root,dest,self.secret,new,confirmed=True)
        v=Vault(dest/'identity.vault',unlock(dest/'identity.key',new))
        self.assertEqual(snapshot(dest,v,self.i,now=self.now),self.view())
    def test_host_validation(self):
        for host in ('example.invalid/path','user@example.invalid','example.invalid?x=1','example.invalid:443'):
            with self.subTest(host=host),self.assertRaises(ValueError):self.add(host)

    def test_authenticated_malformed_remediation_rejected_by_diagnostics_and_backup(self):
        from privacy_guardian.maintenance import authenticated_diagnostics
        from privacy_guardian.backup_set import check_db
        a=self.add()
        store=ServiceCases(self.root,self.v)
        original=store.get(a['id'])
        path=self.root/'exposures.vault'
        for invalid in (
            {'notice_review':None},
            {'notice_review':{'status':'completed','at':'2026-12-15'}},
            {'notice_review':{'status':'completed','at':'2026-12-15T01:00:00.000000+01:00'}},
            {'notice_review':{'status':'completed','at':None}},
            {'unknown_step':{'status':'completed','at':'2026-12-15T00:00:00.000000+00:00'}},
            {'notice_review':{'status':'password123','at':'2026-12-15T00:00:00.000000+00:00'}},
        ):
            with self.subTest(invalid=invalid):
                data=dict(original,remediation=invalid)
                with store.ledger.db() as db:
                    db.execute('UPDATE service_cases SET payload=? WHERE id=?',(store.ledger.seal(a['id'],data),a['id']))
                with self.assertRaises(ValueError):check_db(path,self.v.key,True)
                with self.assertRaises(ValueError):authenticated_diagnostics(self.root,self.v.key)
                with self.assertRaises(ValueError):self.view()
        dest=self.root.parent/'invalid-backup'
        with self.assertRaises(ValueError):self.core.backup_identity(dest,self.secret,include_operations=True)
        self.assertFalse(dest.exists())
        with store.ledger.db() as db:
            db.execute('UPDATE service_cases SET payload=? WHERE id=?',(store.ledger.seal(a['id'],original),a['id']))
        check_db(path,self.v.key,True)
        self.assertEqual(self.view()['rows'][0]['pending'],len(STEPS))

    def test_remediation_not_allowed_on_other_service_cases(self):
        from privacy_guardian.breach_remediation import validate_payload
        with self.assertRaises(ValueError):validate_payload({'service_id':'account','remediation':{}})
        validate_payload({'service_id':'account'})
