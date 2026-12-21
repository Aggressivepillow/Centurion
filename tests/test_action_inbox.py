import tempfile,unittest
from datetime import datetime,timezone,timedelta
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.action_inbox import items
from privacy_guardian.vault import Vault,generate_key

class Inbox(unittest.TestCase):
    def test_unresolved_and_due(self):
        with tempfile.TemporaryDirectory() as t:
            c=DesktopCore(t);v=Vault(c.vaultfile,generate_key())
            i=v.put({'legal_name':'Example Person'},'self')
            now=datetime.now(timezone.utc)
            for pid,state in [('apollo-privacy','delivery_uncertain'),('zoominfo-profile','smtp_accepted')]:
                key=c.delivery.reserve(i,pid,now);c.delivery.finish(key,state,now)
            self.assertEqual([r[0] for r in items(c,v,now)],['Delivery'])
            self.assertEqual([r[0] for r in items(c,v,now+timedelta(days=15))],['Delivery','Follow-up'])
            v.revoke(i)
            self.assertFalse(items(c,v))
