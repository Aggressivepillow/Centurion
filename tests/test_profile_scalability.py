import tempfile
import unittest
from pathlib import Path
from datetime import datetime,timezone,timedelta
from unittest.mock import patch
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.discovery_watch import DiscoveryWatch
from privacy_guardian.profile_report import report

class ProfileScalabilityTests(unittest.TestCase):
    def test_multi_profile_local_list_work_and_scope(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);core=DesktopCore(root)
            vault=Vault(root/'identity.vault',generate_key())
            ledger=core.exposure_ledger(vault)
            watches=DiscoveryWatch(root,vault)
            now=datetime(2026,12,13,tzinfo=timezone.utc)
            broker=core.broker('spokeo')
            subjects=[]
            for n in range(12):
                attrs={'legal_name':'Synthetic Person '+str(n),'emails':'test'+str(n)+'@example.invalid','phones':'5555550100'}
                i=vault.put(attrs,'self')
                subjects.append(i)
                for k in range(8):
                    ledger.add(vault,i,broker,'https://spokeo.com/synthetic-'+str(n)+'-'+str(k),attrs,attested=True,now=now)
                w=watches.add(i,broker,confirmed=True,now=now)
                watches.record(w,'potential_match',attested=True,now=now+timedelta(minutes=1))
            adult=vault.put({'legal_name':'Synthetic Adult'},'explicit_subject_consent')
            vault.revoke(subjects[0]);vault.delete(subjects[1])
            self.assertEqual(vault.active_self_ids(),frozenset(subjects[2:]))
            self.assertNotIn(adult,vault.active_self_ids())
            with patch.object(vault,'active_self_ids',wraps=vault.active_self_ids) as snapshots,patch.object(vault,'get',wraps=vault.get) as gets:
                rows=ledger.list(vault,now)
                self.assertEqual(len(rows),96)
                self.assertEqual(sum(r['state']=='authorization_unavailable' for r in rows),16)
                self.assertEqual(len(ledger.list(vault,now,profile_id=subjects[2])),8)
                watch_rows=watches.list(now)
                self.assertEqual(sum(r['state']=='authorization_unavailable' for r in watch_rows),2)
                self.assertTrue(all(r['last_outcome'] is None and not r['due'] for r in watch_rows if r['state']=='authorization_unavailable'))
                self.assertEqual(snapshots.call_count,3)
                self.assertEqual(gets.call_count,0)
            result=report(root,vault,subjects[2],core.delivery,now=now+timedelta(days=1))
            self.assertEqual(result['exposures']['total'],8)
            self.assertEqual(result['discovery']['tracked'],1)
            self.assertNotIn(subjects[2],str(result))
            vault.revoke(subjects[2])
            self.assertTrue(all(not r['due'] for r in ledger.list(vault,now,profile_id=subjects[2])))
            with self.assertRaises(ValueError):report(root,vault,subjects[2],core.delivery,now=now)
