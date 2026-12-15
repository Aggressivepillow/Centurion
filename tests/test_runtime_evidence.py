import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from privacy_guardian.runtime_evidence import collect,write,compare

class RuntimeEvidenceTests(unittest.TestCase):
    def test_collect_only_runtime_metadata(self):
        d=collect()
        self.assertEqual(d['format'],'PG-RUNTIME-EVIDENCE-1')
        self.assertTrue(d['sqlite']['compile_options'])
        self.assertTrue(d['sqlite']['trusted_schema_off_supported'])
        self.assertTrue(d['sqlite']['secure_delete_on_supported'])
        self.assertFalse(d['advisory_review_complete'])
        self.assertIn('OpenSSL',d['cryptography_openssl'])
    def test_exclusive_write(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/'runtime.json'
            d=write(p)
            self.assertEqual(json.loads(p.read_text()),d)
            with self.assertRaises(FileExistsError):write(p)
    def test_compare_rejects_mismatch(self):
        a=collect()
        b=dict(a,frozen=True)
        self.assertTrue(compare(a,b))
        for change in ({'sqlite':dict(a['sqlite'],version='0.0.0')},{'cryptography_openssl':'changed'},{'frozen':False},{'extra':'unexpected'}):
            with self.assertRaises(ValueError):compare(a,dict(b,**change))
