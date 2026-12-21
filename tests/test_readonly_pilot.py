from pathlib import Path
import sqlite3
import tempfile
import unittest

from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.readonly_pilot import InspectionVault, summary


class LocalPilot(unittest.TestCase):
    def test_self_only_no_writes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            core = DesktopCore(root)
            secret = "fictional-local-pilot-passphrase"
            v = core.initialize_vault(secret)
            person = v.put({"legal_name": "Example", "emails": "test@example.invalid"}, "self")
            other = v.put({"legal_name": "Other"}, "explicit_subject_consent")
            core.delivery.reserve(other, "apollo-privacy")
            def snapshot():
                return {p.name: p.read_bytes() for p in root.iterdir() if p.is_file()}
            before = snapshot()
            readonly = InspectionVault(root, secret)
            self.assertEqual(summary(readonly, person), dict(name_present=True,
                             contact_present=True, delivery_records=0, paused=False,
                             recovery_hold=False))
            with self.assertRaises(ValueError):
                summary(readonly, other)
            with self.assertRaises(sqlite3.OperationalError):
                readonly.put({"legal_name": "Blocked"}, "self")
            self.assertEqual(snapshot(), before)
            (root / "identity.vault-journal").touch()
            with self.assertRaises(ValueError):
                summary(readonly, person)
