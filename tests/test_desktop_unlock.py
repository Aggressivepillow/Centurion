from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch, Mock

from privacy_guardian import desktop_unlock as saved, service_credentials
from privacy_guardian.desktop import App
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.controls import RECOVERY


class Remember(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "fixture"
        self.path = Path(temp.name) / "settings" / "desktop-unlock.bin"
        self.secret = "fictional-remember-test"
        self.core = DesktopCore(self.root)
        self.key = self.core.initialize_vault(self.secret).key
        self.assertIsNone(saved.location(self.root))
        location = patch.object(saved, "location", return_value=self.path)
        location.start()
        self.addCleanup(location.stop)

    def test_decline_and_forget(self):
        self.assertEqual(saved.state(self.root), "new")
        with self.assertRaises(ValueError):
            saved.remember(self.root, self.secret)
        with self.assertRaises(Exception):
            saved.remember(self.root, "incorrect-synthetic-secret", confirmed=True)
        self.assertFalse(self.path.exists())
        saved.forget(self.root)
        self.assertEqual(saved.state(self.root), "off")
        self.assertIsNone(saved.restore(self.root))

    def test_windows_account_round_trip(self):
        if sys.platform != "win32":
            with self.assertRaises(ValueError):
                saved.remember(self.root, self.secret, confirmed=True)
            return
        saved.remember(self.root, self.secret, confirmed=True)
        self.assertNotIn(self.key, self.path.read_bytes())
        self.assertNotIn(self.secret.encode(), self.path.read_bytes())
        self.assertFalse(service_credentials.available(self.root))
        self.assertEqual(saved.restore(self.root), self.key)
        (self.root / RECOVERY).touch()
        self.assertIsNone(saved.restore(self.root))
        (self.root / RECOVERY).unlink()
        self.core.change_passphrase(self.secret, "new-fictional-test-code", confirmed=True)
        self.assertIsNone(saved.restore(self.root))
        self.path.write_bytes(b"damaged")
        self.assertIsNone(saved.restore(self.root))
        saved.forget(self.root)
        self.assertIsNone(saved.restore(self.root))

    def test_prompt_and_reopen(self):
        app = App.__new__(App)
        app.core = self.core
        app.w = None
        app.ask_secret = Mock(return_value=self.secret)
        with (
            patch.object(saved.dpapi, "protect", return_value=b"synthetic"),
            patch.object(saved.dpapi, "unprotect", return_value=self.key),
            patch("privacy_guardian.desktop.messagebox.askyesnocancel", return_value=True) as confirm,
        ):
            self.assertEqual(app.open_desktop_vault().key, self.key)
            app.core = DesktopCore(self.root)
            self.assertEqual(app.open_desktop_vault().key, self.key)
            self.assertEqual(app.ask_secret.call_count, 1)
            confirm.assert_called_once()
            saved.forget(self.root)
            app.ask_secret.return_value = None
            self.assertIsNone(app.open_desktop_vault())
