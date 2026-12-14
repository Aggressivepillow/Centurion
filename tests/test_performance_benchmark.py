import unittest
from privacy_guardian.performance_benchmark import run,measure

class BenchmarkTests(unittest.TestCase):
    def test_small_synthetic_workload(self):
        r=run(2,2,1)
        self.assertEqual(r['workload']['exposures'],4)
        self.assertEqual(r['mode'],'synthetic_only')
        self.assertEqual(r['external_actions'],0)
        self.assertTrue(r['checks']['review_count_parity'])
        self.assertTrue(r['checks']['read_only_database_bytes_unchanged'])
        self.assertGreater(r['total_database_bytes'],0)
        self.assertEqual(len(r['measurements']['selected_profile_report']['samples']),1)
        for sample in r['measurements'].values():
            self.assertGreaterEqual(sample['median_wall_seconds'],0)
            self.assertGreaterEqual(sample['median_cpu_seconds'],0)
            self.assertGreaterEqual(sample['max_python_peak_bytes'],0)
        self.assertNotIn('example.invalid',str(r))
    def test_bounds(self):
        for args in ((0,1,1),(True,1,1),(32,100,1),(1,1,6),(1,1,0)):
            with self.assertRaises(ValueError):run(*args)
