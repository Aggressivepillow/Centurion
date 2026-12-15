import unittest
from scripts.vc_runtime_regression import expected_modules

class VCRuntimeRegressionEvidenceTests(unittest.TestCase):
    def test_exact_module_rows(self):
        names=('vcruntime140.dll','vcruntime140_1.dll','sqlite3.dll')
        rows=[{'name':name,'sha256':str(i)*64} for i,name in enumerate(names)]
        self.assertEqual(expected_modules(rows),{row['name']:row['sha256'] for row in rows})
        invalid=([{'name':None,'sha256':None}]*3,
                 rows[:2],
                 [rows[0],rows[0],rows[2]],
                 [dict(rows[0],sha256='x'*64)]+rows[1:],
                 [dict(rows[0],sha256=None)]+rows[1:],
                 [dict(rows[0],name='unknown.dll')]+rows[1:],
                 [dict(rows[0],extra=True)]+rows[1:],
                 {'name':'sqlite3.dll','sha256':'a'*64})
        for value in invalid:
            with self.subTest(value=value),self.assertRaises(ValueError):
                expected_modules(value)
