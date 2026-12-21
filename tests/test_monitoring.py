import tempfile,unittest,json
from pathlib import Path
from datetime import datetime,timezone,timedelta
from privacy_guardian.monitoring import recent,save,settings,DEFAULTS

class Alerts(unittest.TestCase):
    def test_preferences_and_window(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertEqual(settings(t),DEFAULTS)
            save(t,dict(DEFAULTS,watch=True,bell=False))
            self.assertTrue(settings(t)['watch']);self.assertFalse(settings(t)['bell'])
            with self.assertRaises(ValueError):save(t,dict(DEFAULTS,bell=1))
            now=datetime.now(timezone.utc)
            (Path(t)/'recheck-status.json').write_text(json.dumps(dict(status='ok',may_be_back=2,checked_at=now.isoformat())))
            self.assertEqual(recent(t,now),(0,0,2,0))
            self.assertFalse(any(recent(t,now+timedelta(days=1))))
            self.assertFalse(any(recent(t,now-timedelta(days=1))))
