"""Centurion is dark only. A light choice saved by an older version is ignored and never blocks startup."""
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from tkinter import ttk
from privacy_guardian.desktop import App
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.desktop_theme import PALETTE

def texts(widget):
    for child in widget.winfo_children():
        if isinstance(child,ttk.Button):yield str(child.cget('text'))
        yield from texts(child)

class DarkOnlyTests(unittest.TestCase):
    def test_older_saved_settings_open_in_dark(self):
        for content in ('{"theme": "light"}','{"theme": "dark"}','not json',''):
            with self.subTest(content=content),tempfile.TemporaryDirectory() as tmp:
                saved=Path(tmp)/'ui-settings.json';saved.write_text(content)
                try:window=tk.Tk()
                except tk.TclError as error:raise unittest.SkipTest('No Tk display available: '+str(error))
                try:
                    app=App(window,DesktopCore(tmp));window.update_idletasks()
                    self.assertEqual(window.cget('background'),PALETTE['bg'])
                    self.assertEqual(app.page_canvas.cget('background'),PALETTE['bg'])
                    self.assertEqual(ttk.Style(window).lookup('TLabel','foreground'),PALETTE['text'])
                    self.assertFalse([t for t in texts(window) if 'light' in t.casefold() or 'dark' in t.casefold()])
                finally:window.destroy()
                self.assertEqual(saved.read_text(),content)

if __name__=='__main__':
    unittest.main()
