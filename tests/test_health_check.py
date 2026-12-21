import tempfile,unittest,json
from datetime import datetime,timezone,timedelta
from pathlib import Path
from privacy_guardian.health_check import inspect,route_issues,routes
from privacy_guardian.desktop_core import DesktopCore

class Health(unittest.TestCase):
    def test_snapshot_only_known_urls(self):
        row=routes()[0]
        bad=dict(row,url='https://example.invalid',result='gone')
        self.assertIn('missing from report',str(route_issues([row],[bad])))
        self.assertNotIn('example.invalid',str(route_issues([row],[bad])))
        self.assertIn('Missing page',str(route_issues([row],[dict(row,result='gone')])))
        with self.assertRaises(ValueError):route_issues([row],{})
    def test_failed_job_and_stale_routes(self):
        now=datetime(2026,12,20,tzinfo=timezone.utc)
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);core=DesktopCore(root)
            (root/'recheck.json').touch()
            self.assertIn('Missing, stale',str(inspect(core,now)))
            (root/'recheck-status.json').write_text(json.dumps(dict(checked_at=now.isoformat(),status='unavailable')))
            self.assertIn('Failed',str(inspect(core,now)))
            self.assertIn('Procedure date',str(inspect(core,now+timedelta(days=120))))
