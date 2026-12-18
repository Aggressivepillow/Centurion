"""The light/dark choice is remembered per data folder and never blocks startup."""
import json
import os
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from privacy_guardian.desktop import App,load_theme,save_theme,UI_SETTINGS
from privacy_guardian.desktop_core import DesktopCore

class ThemePreferenceTests(unittest.TestCase):
    def test_default_save_and_reload(self):
        with tempfile.TemporaryDirectory() as root:
            self.assertEqual(load_theme(root),'dark')
            save_theme(root,'light')
            self.assertEqual(load_theme(root),'light')
            self.assertEqual(json.loads((Path(root)/UI_SETTINGS).read_text()),{'theme':'light'})
            if os.name!='nt':self.assertEqual((Path(root)/UI_SETTINGS).stat().st_mode&0o777,0o600)
            save_theme(root,'dark');self.assertEqual(load_theme(root),'dark')
            save_theme(root,'purple');self.assertEqual(load_theme(root),'dark')
            self.assertEqual(sorted(p.name for p in Path(root).iterdir()),[UI_SETTINGS])

    def test_corrupt_or_odd_settings_fall_back_to_dark(self):
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/UI_SETTINGS
            for content in ('not json','[]','{"theme":"blue"}','{"theme":1}',''):
                path.write_text(content)
                self.assertEqual(load_theme(root),'dark',content)
            path.unlink();path.mkdir()
            self.assertEqual(load_theme(root),'dark')

    def test_app_remembers_choice_across_restart(self):
        try:window=tk.Tk()
        except tk.TclError as error:raise unittest.SkipTest('No Tk display available: '+str(error))
        with tempfile.TemporaryDirectory() as tmp:
            core=DesktopCore(tmp)
            try:
                app=App(window,core);window.update_idletasks()
                self.assertEqual(app.theme_mode,'dark')
                app.toggle_theme()
            finally:window.destroy()
            window=tk.Tk()
            try:
                app=App(window,DesktopCore(tmp));window.update_idletasks()
                self.assertEqual(app.theme_mode,'light')
                self.assertEqual(app.theme_button.cget('text'),'Switch to dark mode')
            finally:window.destroy()

if __name__=='__main__':
    unittest.main()
