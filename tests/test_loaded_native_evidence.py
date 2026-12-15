import unittest
from privacy_guardian.loaded_native_evidence import NAMES, verify

class LoadedNativeEvidenceTests(unittest.TestCase):
    def test_verify_requires_every_exact_local_module(self):
        expected={name:'a'*64 for name in NAMES}
        rows=[dict(name=name,loaded=True,app_local=True,sha256=digest) for name,digest in expected.items()]
        report=dict(format='PG-LOADED-NATIVE-1',components=rows,advisory_review_complete=False)
        self.assertTrue(verify(report,expected))
        for change in ({'loaded':False},{'app_local':False},{'sha256':'b'*64}):
            with self.assertRaises(ValueError):verify(dict(report,components=[dict(rows[0],**change)]+rows[1:]),expected)
        with self.assertRaises(ValueError):verify(dict(report,components=rows[:-1]),expected)
        with self.assertRaises(ValueError):verify(dict(report,components=[rows[0],rows[0],rows[2]]),expected)

    def test_system_mode_requires_exact_system_crt_and_local_sqlite(self):
        expected={name:'a'*64 for name in NAMES}
        rows=[dict(name=name,loaded=True,app_local=name=='sqlite3.dll',system_local=name!='sqlite3.dll',sha256=digest) for name,digest in expected.items()]
        report=dict(format='PG-LOADED-NATIVE-1',components=rows,advisory_review_complete=False)
        self.assertTrue(verify(report,expected,system_crt=True))
        with self.assertRaises(ValueError):verify(report,expected)
        for change in ({'system_local':False},{'app_local':True},{'sha256':'b'*64}):
            with self.assertRaises(ValueError):verify(dict(report,components=[dict(rows[0],**change)]+rows[1:]),expected,system_crt=True)
