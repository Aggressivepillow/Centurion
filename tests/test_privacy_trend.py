import unittest
from datetime import date, timedelta
from privacy_guardian.profile_progress import privacy_trend

class Trend(unittest.TestCase):
    def test_windows(self):
        now = date(2026, 12, 21)
        rows = [((now-timedelta(days=n)).isoformat(), "private", "listing_observation", outcome)
                for n, outcome in [(0,"explicit_absence"), (29,"present"), (30,"present"),
                                   (59,"blocked"), (60,"explicit_absence"), (-1,"present")]]
        result = privacy_trend(rows, now)
        self.assertIn("50/100 (1/2)", result)
        self.assertIn("0/100 (0/1)", result)
        self.assertNotIn("private", result)
        self.assertIn("Unknown", privacy_trend([], now))
        self.assertIn("unavailable", privacy_trend(rows, now, 1))
