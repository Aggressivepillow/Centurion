import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from datetime import datetime,timezone,timedelta
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian import prevention_checklist as p
from privacy_guardian.service_cases import ServiceCases,FIXED_TARGETS
from privacy_guardian.profile_dashboard import snapshot as dashboard
from privacy_guardian.backup_set import digest

class PreventionTests(unittest.TestCase):
    def test_shared_cases_and_authorization(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);c=DesktopCore(root);v=Vault(root/'identity.vault',generate_key())
            i=v.put({'legal_name':'Synthetic Owner'},'self')
            j=v.put({'legal_name':'Other Synthetic'},'self')
            now=datetime(2026,12,15,tzinfo=timezone.utc)
            def view(profile=i,at=now):return p.snapshot(root,v,profile,now=at)
            def row(profile=i,at=now):return next(r for r in view(profile,at)['rows'] if r['service_id']=='freeze-chexsystems')
            self.assertEqual(view()['total_items'],15)
            self.assertEqual(view()['counts']['not_tracked'],15)
            self.assertFalse((root/'exposures.vault').exists())
            chosen=row()
            with self.assertRaises(ValueError):p.enroll(root,v,i,chosen,confirmed=True,now=now)
            c.set_paused(True,confirmed=True)
            ident=p.enroll(root,v,i,chosen,confirmed=True,consequences_reviewed=True,now=now)
            self.assertEqual(row()['case_id'],ident)
            self.assertEqual(row(j)['status'],'not_tracked')
            with self.assertRaises(ValueError):p.enroll(root,v,i,chosen,confirmed=True,consequences_reviewed=True,now=now)
            with self.assertRaises(ValueError):p.guide(root,v,i,row(),confirmed=True,now=now,opener=lambda u:self.fail())
            with self.assertRaises(ValueError):p.record(root,v,i,row(),observed=True,now=now)
            p.record(root,v,i,row(),observed=True,attested=True,now=now)
            s=ServiceCases(root,v)
            self.assertEqual(s.get(ident)['state'],'specialty_report_freeze_observed')
            self.assertEqual(row()['status'],'review_recorded')
            self.assertEqual(row(at=now+timedelta(days=30))['status'],'review_due')
            before=digest(root/'exposures.vault');view();self.assertEqual(before,digest(root/'exposures.vault'))
            d=dashboard(root,v,c.registry,c.delivery,i,now=now)
            self.assertEqual(d['details']['prevention']['review_recorded'],1)
            self.assertFalse(view()['protection_verified'])
            c.set_paused(False,confirmed=True)
            opened=[]
            self.assertTrue(p.guide(root,v,i,row(),confirmed=True,now=now,opener=lambda u:opened.append(u) or True))
            self.assertEqual(opened,[FIXED_TARGETS['freeze-chexsystems']])
            p.record(root,v,i,row(),observed=False,attested=True,now=now)
            self.assertEqual(row()['status'],'action_needed')
            v.revoke(i)
            with self.assertRaises(ValueError):view()
