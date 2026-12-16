import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from privacy_guardian.vault import Vault,generate_key

class ProfileDetailsTests(unittest.TestCase):
    def test_atomic_edit_preserves_identity_and_isolation(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/'identity.vault';key=generate_key();v=Vault(path,key)
            attrs={'legal_name':'Fictional Person','emails':'private@example.invalid','phones':'5555550100','birth_date':'2000-01-01'}
            i=v.put(attrs,'self')
            other=v.put({'legal_name':'Other Fictional','emails':'other@example.invalid'},'self')
            other_before=v.get(other)
            v._update_local_profile(i,lambda d:d.update({'local_test_metadata':{'retained':True}}))
            before=v.get(i)
            v.edit_search_fields(i,{'aliases':['Fictional Alias'],'addresses':['123 Fictional Street'],'usernames':['synthetic.user']},confirmed=True,expected=before)
            recovered=Vault(path,key).get(i)
            for field,value in attrs.items():self.assertEqual(recovered['attributes'][field],value)
            self.assertEqual(recovered['attributes']['aliases'],['Fictional Alias'])
            self.assertEqual(recovered['attributes']['addresses'],['123 Fictional Street'])
            self.assertEqual(recovered['attributes']['usernames'],['synthetic.user'])
            self.assertEqual(recovered['authorization'],'self')
            self.assertEqual(recovered['local_test_metadata'],{'retained':True})
            self.assertEqual(v.get(other),other_before)
            self.assertNotIn(b'private@example.invalid',path.read_bytes())
            self.assertNotIn(b'123 Fictional Street',path.read_bytes())
            with self.assertRaises(ValueError):v.edit_search_fields(i,{'addresses':[]},confirmed=True,expected=before)
            v.edit_search_fields(i,{'addresses':[]},confirmed=True,expected=recovered)
            self.assertNotIn('addresses',v.get(i)['attributes'])

    def test_reject_invalid_and_unauthorized_edits_without_mutation(self):
        with TemporaryDirectory() as tmp:
            v=Vault(Path(tmp)/'identity.vault',generate_key())
            i=v.put({'legal_name':'Fictional Person'},'self')
            original=v.get(i)
            for changes in ({'emails':['x@example.invalid']},{'aliases':['Valid Alias'],'usernames':['bad@host']},{'addresses':['bad\naddress']},{'aliases':['']},{'usernames':['x']},{'authorization':['self']}):
                with self.assertRaises(ValueError):v.edit_search_fields(i,changes,confirmed=True,expected=original)
                self.assertEqual(v.get(i),original)
            with self.assertRaises(ValueError):v.edit_search_fields(i,{'aliases':['Valid Alias']},expected=original)
            adult=v.put({'legal_name':'Other Fictional'},'explicit_subject_consent')
            with self.assertRaises(ValueError):v.edit_search_fields(adult,{'aliases':['Valid Alias']},confirmed=True,expected=v.get(adult))
            v.revoke(i)
            with self.assertRaises(ValueError):v.edit_search_fields(i,{'aliases':['Valid Alias']},confirmed=True,expected=v.get(i))

if __name__=='__main__':unittest.main()
