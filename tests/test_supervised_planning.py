import tempfile,unittest
from datetime import date
from privacy_guardian.planning import PLANNING_ROUTES,ROUTES
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.batch_review import prepare
from privacy_guardian.auto_send import DESTINATIONS
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.expanded_routes import EMAILS,ASSISTED

class Planning(unittest.TestCase):
    def test_review_ready_and_separate_from_automation(self):
        extra=set(PLANNING_ROUTES)-set(ROUTES)
        self.assertEqual(len(extra),69)
        self.assertTrue(set(EMAILS).isdisjoint(DESTINATIONS))
        with tempfile.TemporaryDirectory() as t:
            c=DesktopCore(t);v=Vault(c.vaultfile,generate_key())
            attrs={'legal_name':'Synthetic Owner','emails':'test@example.invalid','phones':'5555550100'}
            i=v.put(attrs,'self')
            brokers={b.domain:b for b in c.registry.list()}
            for domain in extra:
                c.exposure_ledger(v).add(v,i,brokers[domain],'https://'+domain+'/example',attrs,attested=True)
            args=c.root,v,c.registry,c.delivery,c.operations
            rows=prepare(*args,today=date(2026,12,21))['items']
            self.assertEqual(len(rows),69)
            for row in rows:
                pid=row['procedure_id'];preview=row['preview']
                if pid in EMAILS:self.assertEqual(preview['recipient'],EMAILS[pid]['recipient'])
                else:self.assertEqual(preview['form'],ASSISTED[pid][1])
            self.assertEqual(prepare(*args,today=date(2027,4,1))['items'],[])
            c.set_paused(True,confirmed=True)
            self.assertEqual(prepare(*args,today=date(2026,12,21))['items'],[])
            self.assertFalse(c.delivery.list())
