import unittest, tempfile
from datetime import date
from pathlib import Path
from privacy_guardian.monthly_summary import render, export
from privacy_guardian.desktop_core import DesktopCore

class Monthly(unittest.TestCase):
    def test_rollover(self):
        html=render({("2025-12","email_request","smtp_accepted"):601},date(2026,1,1))
        self.assertIn("<td>601</td><td>0</td>",html)
        self.assertNotIn("http",html)

    def test_private_export(self):
        with tempfile.TemporaryDirectory() as t:
            core=DesktopCore(Path(t)/"live")
            v=core.initialize_vault("fictional-report-passphrase")
            pid=v.put({"legal_name":"Hidden Owner"},"self")
            path=Path(t)/"test.html"
            export(core,v,pid,path,confirmed=True)
            text=path.read_text("utf8")
            self.assertNotIn(pid,text)
            self.assertNotIn("Hidden Owner",text)
            with self.assertRaises(FileExistsError):export(core,v,pid,path,confirmed=True)
            with self.assertRaises(ValueError):export(core,v,pid,core.root/"bad.html",confirmed=True)
