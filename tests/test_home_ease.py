import json,os,tempfile,unittest
from pathlib import Path
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.google_oauth import downloaded_client,AUTH,TOKEN
from privacy_guardian.privacy_home import installable,snapshot

def client():
    return json.dumps({'installed':{'client_id':'fictional.apps.googleusercontent.com','client_secret':'fictional','auth_uri':AUTH,'token_uri':TOKEN}})

class Downloads(unittest.TestCase):
    def test_newest_usable_google_file_only(self):
        with tempfile.TemporaryDirectory() as t:
            folder=Path(t)
            self.assertIsNone(downloaded_client(folder))
            for name,text,age in (('client_secret_old.json',client(),300),('client_secret_good.json',client(),200),
                                  ('client_secret_bad.json','{}',100),('other.json',client(),0)):
                (folder/name).write_text(text,encoding='utf-8')
                stamp=(folder/name).stat().st_mtime-age;os.utime(folder/name,(stamp,stamp))
            self.assertEqual(downloaded_client(folder).name,'client_secret_good.json')

class Home(unittest.TestCase):
    def test_install_is_offered_only_from_an_uninstalled_release_folder(self):
        with tempfile.TemporaryDirectory() as t:
            script=Path('versions','x','tools','overwatch.ps1')
            self.assertFalse(installable(None,t))
            self.assertTrue(installable(Path(t,'Downloads','Centurion')/script,t))
            self.assertFalse(installable(Path(t,'Programs','Centurion')/script,t))

    def test_new_vault_points_to_search(self):
        with tempfile.TemporaryDirectory() as t:
            core=DesktopCore(t);core.initialize_vault('fictional-long-passphrase')
            self.assertEqual(snapshot(core,[],[])[-1],'search')

    def test_details_stay_tucked_away_until_asked_for(self):
        import gc
        import tkinter as tk
        from privacy_guardian.desktop import App
        try:window=tk.Tk()
        except tk.TclError:self.skipTest('Tk display unavailable')
        self.addCleanup(gc.collect);self.addCleanup(window.destroy)
        with tempfile.TemporaryDirectory() as t:
            app=App(window,DesktopCore(t));home=app.overview
            table=app.pt.master
            self.assertFalse(table.winfo_manager())
            self.assertFalse(home.paused.winfo_manager())
            home.details.invoke()
            self.assertTrue(table.winfo_manager())
            home.details.invoke()
            self.assertFalse(table.winfo_manager())

    def test_one_highlighted_button_and_a_pause_is_said_once(self):
        import gc
        import tkinter as tk
        from tkinter import ttk
        from unittest import mock
        from privacy_guardian.desktop import App
        try:window=tk.Tk()
        except tk.TclError:self.skipTest('Tk display unavailable')
        self.addCleanup(gc.collect);self.addCleanup(window.destroy)
        def primary(w):
            return [x for c in w.winfo_children() for x in ([c] if isinstance(c,ttk.Button) and str(c.cget('style'))=='Primary.TButton' else primary(c))]
        with tempfile.TemporaryDirectory() as t,mock.patch('privacy_guardian.privacy_home.saved_listings',return_value=1):
            core=DesktopCore(t);core.initialize_vault('fictional-long-passphrase');core.set_paused(True,confirmed=True)
            app=App(window,core);home=app.overview
            self.assertEqual(primary(app.profiles),[home.next])
            self.assertEqual((home.next.cget('text'),home.paused.winfo_manager()),('Resume',''))
            # Due reviews come first, so the pause is said beside the other buttons instead.
            home.update([],[{'state':'recurrence'}])
            self.assertEqual((home.next.cget('text'),home.paused.winfo_manager()),('Needs attention','pack'))
            home.update([],[])
            with mock.patch('privacy_guardian.desktop.messagebox.askyesno',return_value=True):home.next.invoke()
            self.assertFalse(core.is_paused());self.assertEqual(home.next.cget('text'),"Do today's work")

    def test_update_is_first_on_home_and_says_what_happens_next(self):
        import gc
        import tkinter as tk
        from unittest import mock
        from privacy_guardian.desktop import App
        try:window=tk.Tk()
        except tk.TclError:self.skipTest('Tk display unavailable')
        self.addCleanup(gc.collect);self.addCleanup(window.destroy)
        with tempfile.TemporaryDirectory() as t:
            app=App(window,DesktopCore(t));home=app.overview;script=Path('versions','123456789abc','tools','overwatch.ps1')
            self.assertIs(app.profiles.pack_slaves()[0],home.update_card)
            title=lambda:home.update_title.cget('text')
            for status,shown in (('Different build published (build-x).','A new version is ready'),('Running the published build.','Centurion is up to date')):
                with mock.patch.object(app.update_watch,'poll',return_value=status):app.poll_updates()
                self.assertEqual(title(),shown)
            with mock.patch('privacy_guardian.one_folder.updater_script',return_value=script),mock.patch('privacy_guardian.one_folder.launch_update') as launch,\
                 mock.patch('privacy_guardian.desktop.messagebox.askyesno',side_effect=(False,True)):
                home.update_now.invoke();launch.assert_not_called()
                home.update_now.invoke();launch.assert_called_once_with(script)
            self.assertEqual(title(),'Updating in another window')

    def test_a_paused_new_vault_continues_setup(self):
        from privacy_guardian.controls import RECOVERY
        with tempfile.TemporaryDirectory() as t:
            core=DesktopCore(t);core.initialize_vault('fictional-long-passphrase');core.set_paused(True,confirmed=True)
            self.assertEqual(snapshot(core,[],[])[-1],'setup')
            (core.root/RECOVERY).touch();self.assertEqual(snapshot(core,[],[])[-1],'maintenance')

class Flow(unittest.TestCase):
    def test_tabs_lead_left_to_right_and_back_home(self):
        import gc
        import tkinter as tk
        from tkinter import ttk
        from privacy_guardian.desktop import App
        try:window=tk.Tk()
        except tk.TclError:self.skipTest('Tk display unavailable')
        self.addCleanup(gc.collect);self.addCleanup(window.destroy)
        def walk(w):
            for c in w.winfo_children():
                yield c;yield from walk(c)
        def button(parent,start):return next(w for w in walk(parent) if isinstance(w,ttk.Button) and w.cget('text').startswith(start))
        with tempfile.TemporaryDirectory() as t:
            app=App(window,DesktopCore(t));app.navigate('exposures')
            for following in ('planning','delivery','requests'):
                button(app.pages[app.active_page][0],'Next: ').invoke();self.assertEqual(app.active_page,following)
            button(app.requests,'Back to Home').invoke();self.assertEqual(app.active_page,'profiles')

if __name__=='__main__':
    unittest.main()
