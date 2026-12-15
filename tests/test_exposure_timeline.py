import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import datetime,timezone,timedelta
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.exposure_timeline import snapshot
from privacy_guardian.service_cases import ServiceCases
from privacy_guardian.backup_set import digest

class TimelineTests(unittest.TestCase):
    def test_scope_order_evidence_and_no_mutation(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);c=DesktopCore(root);v=Vault(root/'identity.vault',generate_key())
            attrs={'legal_name':'Synthetic Person','emails':'private@example.invalid','phones':'5555550100'}
            i=v.put(attrs,'self');j=v.put(attrs,'self')
            now=datetime(2026,12,15,tzinfo=timezone.utc);old=now-timedelta(days=2)
            def view(**kw):return snapshot(root,v,c.registry,c.delivery,i,now=now,**kw)
            self.assertEqual(view()['rows'],[])
            self.assertFalse((root/'exposures.vault').exists())
            l=c.exposure_ledger(v)
            e=l.add(v,i,c.broker('apollo'),'https://apollo.io/private-path',attrs,attested=True,now=old)
            l.record(v,e,'explicit_absence',attested=True,now=old+timedelta(hours=1))
            l.record(v,e,'present',attested=True,now=old+timedelta(hours=2))
            l.add(v,j,c.broker('apollo'),'https://apollo.io/other-path',attrs,attested=True,now=old)
            w=c.discovery_watch(v);wid=w.add(i,c.broker('apollo'),confirmed=True,now=old)
            w.record(wid,'no_results',attested=True,now=old)
            req=c.delivery.reserve(i,'apollo-privacy',old,exposure_id=e)
            c.delivery.finish(req,'smtp_accepted',old)
            c.delivery.review(req,'completion_claimed',attested=True,now=old+timedelta(hours=3))
            c.delivery.reserve(j,'apollo-privacy',old)
            s=ServiceCases(root,v)
            form=s.add(i,'broker-form','https://apollo.io/private-path',confirmed=True,now=old)
            s.record(form,'submitted',attested=True,now=old)
            names=('identity.vault','exposures.vault','delivery.db')
            before={n:digest(root/n) for n in names}
            c.set_paused(True,confirmed=True)
            r=view()
            self.assertEqual(r['counts'],{'listing_observation':3,'discovery_review':1,'broker_form':2,'email_request':3})
            self.assertEqual(r['rows'][0]['outcome'],'completion_claimed')
            self.assertFalse(r['backend_deletion_verified'])
            self.assertEqual(r['external_actions'],0)
            for secret in (i,j,e,req,'private-path','private@example.invalid','5555550100'):
                self.assertNotIn(secret,str(r))
            self.assertEqual(before,{n:digest(root/n) for n in names})
            with self.assertRaises(ValueError):view(days=31)
            v.revoke(i)
            with self.assertRaises(ValueError):view()
