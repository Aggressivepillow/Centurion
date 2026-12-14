import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from privacy_guardian.registry import Registry
from privacy_guardian.incogni_benchmark import DOMAINS,import_benchmark_gaps

class IncogniBenchmarkTests(unittest.TestCase):
    def test_import_only_unverified_and_idempotent(self):
        with TemporaryDirectory() as tmp:
            r=Registry(Path(tmp)/'registry.db')
            self.assertEqual(len(set(DOMAINS)),63)
            self.assertEqual(import_benchmark_gaps(r),len(DOMAINS))
            self.assertEqual(import_benchmark_gaps(r),0)
            for b in r.list():
                self.assertEqual(b.readiness(),'unverified')
                self.assertEqual(b.method,'unknown')
                self.assertEqual(b.opt_out_url,'')
                self.assertFalse(b.allowed_fields)
                self.assertEqual(b.adapter,'')
