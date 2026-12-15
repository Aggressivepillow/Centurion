import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from privacy_guardian.runtime_evidence import collect,write,compare,require_windows_parsers

class RuntimeEvidenceTests(unittest.TestCase):
    def test_collect_only_runtime_metadata(self):
        d=collect()
        self.assertEqual(d['format'],'PG-RUNTIME-EVIDENCE-1')
        self.assertTrue(d['sqlite']['compile_options'])
        self.assertTrue(d['sqlite']['trusted_schema_off_supported'])
        self.assertTrue(d['sqlite']['secure_delete_on_supported'])
        self.assertFalse(d['advisory_review_complete'])
        self.assertIn('OpenSSL',d['cryptography_openssl'])
        self.assertEqual(len(d['parser_versions']['expat']),3)
    def test_reviewed_windows_parser_versions(self):
        require_windows_parsers({'expat':[2,11,0],'zstd':[1,6,0]})
        for row in ({'expat':[2,10,0],'zstd':[1,6,0]},{'expat':[2,11,0],'zstd':[1,5,7]},{'expat':[2,11,0],'zstd':None},{}):
            with self.assertRaises(ValueError):require_windows_parsers(row)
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
        for change in ({'sqlite':dict(a['sqlite'],version='0.0.0')},{'cryptography_openssl':'changed'},{'parser_versions':{'expat':[0,0,0],'zstd':None}},{'frozen':False},{'extra':'unexpected'}):
            with self.assertRaises(ValueError):compare(a,dict(b,**change))
