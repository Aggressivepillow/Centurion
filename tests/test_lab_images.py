from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]


class LabImages(unittest.TestCase):
    def test_same_service_and_candidate_base(self):
        lab = (ROOT / ".github/workflows/postgres-lab.yml").read_text()
        candidate = (ROOT / "deploy/postgres/Dockerfile.security-candidate").read_text()
        pin = re.findall(r"image: (postgres:16-alpine@sha256:[a-f0-9]{64})$", lab, re.M)
        self.assertEqual(len(pin), 1)
        self.assertIn("FROM " + pin[0] + "\n", candidate)
        self.assertIn("gosu nobody", candidate)

    def test_scans_include_unfixed(self):
        audit = (ROOT / ".github/workflows/container-audit.yml").read_text()
        self.assertIn("ignore-unfixed: 'false'", audit)
        self.assertIn("if findings['HIGH'] or findings['CRITICAL']", audit)
        self.assertIn("postgres:16-alpine@sha256:", audit)
