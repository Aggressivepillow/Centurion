import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from privacy_guardian import libffi_release as r
class LibffiReleaseTests(unittest.TestCase):
    def test_package_requires_exact_license_dll_and_proof(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);dll=root/r.NAME
            dll.write_bytes(b'dll');(root/r.LICENSE_FILE).write_bytes(b'license')
            commit='a'*40
            (root/r.PROOF_FILE).write_text(json.dumps(r.proof(commit)),encoding='utf-8')
            with patch.object(r,'digest',side_effect=lambda p:r.DLL_SHA if Path(p)==dll else r.LICENSE_SHA):
                self.assertTrue(r.verify_package(root,commit,dll))
                with self.assertRaises(ValueError):r.verify_package(root,'b'*40,dll)
            with self.assertRaises(ValueError):r.verify_package(root,commit,dll)
    def test_changed_loaded_identity_refused(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/'evidence.json'
            with self.assertRaises(ValueError):r.write(p,{'a':1},{'a':2})
            self.assertFalse(p.exists())
            r.write(p,{'a':1},{'a':1})
            self.assertFalse(json.loads(p.read_text())['production_approved'])
