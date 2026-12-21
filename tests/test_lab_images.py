from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]


class LabImages(unittest.TestCase):
    def test_same_service_and_candidate_base(self):
        lab = (ROOT / ".github/workflows/postgres-lab.yml").read_text()
        candidate = (ROOT / "deploy/postgres/Dockerfile.security-candidate").read_text()
        pin = re.findall(r"FROM (postgres:16-alpine@sha256:[a-f0-9]{64}) AS integration$", candidate, re.M)
        self.assertEqual(len(pin), 1)
        self.assertIn("--target integration -f deploy/postgres/Dockerfile.security-candidate", lab)
        self.assertIn("gosu nobody", candidate)

    def test_runtime_has_no_package_installers(self):
        docker = (ROOT / "Dockerfile").read_text()
        self.assertIn("COPY --from=builder /opt/guardian-venv", docker)
        self.assertEqual(docker.count("pip uninstall -y pip"), 2)
        self.assertIn("USER 10001:10001", docker)

    def test_scans_include_unfixed(self):
        audit = (ROOT / ".github/workflows/container-audit.yml").read_text()
        self.assertIn("ignore-unfixed: 'false'", audit)
        self.assertIn("if findings['HIGH'] or findings['CRITICAL']", audit)
        self.assertIn("stage=integration", audit)
