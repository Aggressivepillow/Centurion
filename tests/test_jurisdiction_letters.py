import tempfile
import unittest
from datetime import date
from pathlib import Path
from privacy_guardian import laws
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.outbound import DeliveryLedger,send_approved,build_request
from privacy_guardian import followup

DAY=date(2026,12,17)

class LawCatalogueTests(unittest.TestCase):
    def test_entries_are_complete_and_official(self):
        for key,entry in laws.JURISDICTIONS.items():
            route=laws.complaint_route(key,DAY)
            self.assertTrue(route['complaint_url'].startswith('https://'))
            self.assertIn(entry['deadline_days'],(30,45))
            self.assertNotIn('\n',entry['paragraph'])
    def test_stale_or_unknown_refused(self):
        with self.assertRaises(ValueError):laws.jurisdiction('california',date(2027,7,1))
        with self.assertRaises(ValueError):laws.jurisdiction('california',date(2026,12,1))
        with self.assertRaises(ValueError):laws.jurisdiction('atlantis',DAY)
    def test_us_states_cite_their_own_sections(self):
        expected={'california':'1798.105','colorado':'6-1-1306(1)(d)','connecticut':'42-518(a)(3)','oregon':'646A.574(1)(c)',
                  'texas':'541.051(b)(3)','virginia':'59.1-577(A)(3)','eu':'Article 17(1)','uk':'Article 17(1)','canada':'4.5.3',
                  'delaware':'12D-104(a)(3)','kentucky':'367.3615(2)(c)','maryland':'14-4705(b)(4)','minnesota':'325M.14, subd. 1(d)','montana':'30-14-2808(1)(c)',
                  'nebraska':'87-1107(2)(c)','new_hampshire':'507-H:4, I(c)','new_jersey':'56:8-166.10(a)(3)','rhode_island':'6-48.1-5(e)(2)',
                  'indiana':'24-15-3-1(b)(3)','tennessee':'2023 Tenn. Pub. Acts ch. 408'}
        for key,cite in expected.items():self.assertIn(cite,laws.JURISDICTIONS[key]['paragraph'])
        self.assertEqual(set(expected)|{'us_other'},set(laws.JURISDICTIONS))
    def test_state_letters_keep_one_readable_shape(self):
        for key in ('delaware','kentucky','maryland','minnesota','montana','nebraska','new_hampshire','new_jersey','rhode_island','indiana','tennessee'):
            entry=laws.JURISDICTIONS[key];text=entry['paragraph']
            self.assertTrue(text.startswith(('I am a ' if key!='indiana' else 'I am an ')+entry['label']+' resident'));self.assertIn('delete personal data',text);self.assertIn('I opt out',text)
            self.assertTrue(text.endswith(laws.US_TAIL));self.assertNotIn('https://',text)

class JurisdictionLetterTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name)
        self.v=Vault(self.root/'identity.vault',generate_key())
        self.i=self.v.put({'legal_name':'Synthetic Person','emails':'person@example.invalid','phones':'5555550100'},'self')
        self.l=DeliveryLedger(self.root/'delivery.db')
    def build(self,**kw):
        return build_request(self.v,self.i,'traackr-influencer','sender@example.invalid',today=DAY,**kw).get_content()
    def test_generic_by_default(self):
        body=self.build()
        self.assertNotIn('Act',body)
        self.assertEqual(body,self.build(jurisdiction=None))
    def test_stored_choice_is_cited_and_minimal(self):
        self.l.set_jurisdiction(self.i,'virginia')
        body=self.build()
        self.assertIn('59.1-577(A)(3)',body)
        self.assertIn('Name: Synthetic Person',body)
        self.assertNotIn('5555550100',body)
        self.assertNotIn('oag.state.va.us',body)  # the complaint route is for the user, never the broker
        self.l.set_jurisdiction(self.i,None)
        self.assertEqual(self.build(),self.build(jurisdiction=None))
    def test_choice_is_local_and_validated(self):
        with self.assertRaises(ValueError):self.l.set_jurisdiction(self.i,'atlantis')
        with self.assertRaises(ValueError):self.l.set_jurisdiction('not-a-profile','uk')
        self.l.set_jurisdiction(self.i,'uk')
        self.assertEqual(self.l.jurisdiction(self.i),'uk')
        self.assertNotIn(b'Synthetic Person',(self.root/'delivery.db').read_bytes())
    def test_send_rechecks_with_same_wording(self):
        self.l.set_jurisdiction(self.i,'eu')
        sent=[]
        result=send_approved(self.v,self.l,self.i,'traackr-influencer','gmail','sender@example.invalid','test-token',approve=lambda m:True,
                             dedicated_confirmed=True,transport=lambda *a:sent.append(a),today=DAY)
        self.assertEqual(result['state'],'smtp_accepted')
        self.assertIn('Article 17(1)',sent[0][3].get_content())
    def test_change_during_approval_is_rejected(self):
        self.l.set_jurisdiction(self.i,'eu')
        def switch(_):self.l.set_jurisdiction(self.i,'uk');return True
        with self.assertRaises(ValueError):
            send_approved(self.v,self.l,self.i,'traackr-influencer','gmail','sender@example.invalid','test-token',approve=switch,
                          dedicated_confirmed=True,transport=lambda *a:self.fail('sent'),today=DAY)
    def test_followup_still_extracts_identifiers(self):
        self.l.set_jurisdiction(self.i,'texas')
        msg=followup.build(self.v,{'profile_id':self.i,'procedure_id':'traackr-influencer','created':'2026-12-17T00:00:00Z'},'sender@example.invalid',today=DAY)
        body=msg.get_content()
        self.assertIn('Name: Synthetic Person',body)
        self.assertNotIn('541.051',body)

    def test_ledger_validation_accepts_old_and_new_schema(self):
        import sqlite3
        from privacy_guardian.migration_inventory import validate_ledger
        self.l.set_jurisdiction(self.i,'oregon')
        self.assertEqual(validate_ledger(self.root/'delivery.db')['letter_jurisdiction'],1)
        db=sqlite3.connect(self.root/'delivery.db');db.execute('DROP TABLE letter_jurisdiction');db.commit();db.close()
        self.assertNotIn('letter_jurisdiction',validate_ledger(self.root/'delivery.db'))
        db=sqlite3.connect(self.root/'delivery.db')
        db.execute('CREATE TABLE letter_jurisdiction(profile_id TEXT PRIMARY KEY, jurisdiction TEXT NOT NULL, updated TEXT NOT NULL)')
        db.execute("INSERT INTO letter_jurisdiction VALUES ('x','atlantis','t')");db.commit();db.close()
        with self.assertRaises(ValueError):validate_ledger(self.root/'delivery.db')

if __name__=='__main__':unittest.main()

class LetterLawDialogTests(unittest.TestCase):
    def test_dialog_saves_choice(self):
        try:
            import tkinter as tk
            root=tk.Tk()
        except Exception:
            self.skipTest('No Tk display')
        # Collect Tk variables on the UI thread before the next threaded API test.
        import gc
        self.addCleanup(gc.collect)
        self.addCleanup(root.destroy)
        from unittest import mock
        from privacy_guardian import desktop
        from privacy_guardian.desktop import App
        from privacy_guardian.desktop_core import DesktopCore
        with tempfile.TemporaryDirectory() as tmp:
            core=DesktopCore(Path(tmp))
            app=App(root,core)
            pid='3f2504e0-4f89-41d3-9a0c-0305e82c3301'
            with mock.patch.object(app,'selected',return_value=pid),mock.patch.object(desktop.messagebox,'showinfo') as info:
                app.letter_law()
                dialog=[w for w in root.winfo_children() if isinstance(w,tk.Toplevel)][-1]
                widgets=[]
                stack=list(dialog.winfo_children())
                while stack:
                    w=stack.pop();widgets.append(w);stack.extend(w.winfo_children())
                from tkinter import ttk
                box=next(w for w in widgets if isinstance(w,ttk.Combobox))
                box.set('Texas');box.event_generate('<<ComboboxSelected>>');root.update()
                next(w for w in widgets if isinstance(w,ttk.Button) and w.cget('text')=='Save').invoke()
            self.assertEqual(core.delivery.jurisdiction(pid),'texas')
            self.assertTrue(info.called)
