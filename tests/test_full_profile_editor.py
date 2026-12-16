"""Synthetic full-profile editing regression tests."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.controls import set_paused,paused,RECOVERY,PENDING,RETIRED

class FullProfileEditTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.path=self.root/'identity.vault'
        self.key=generate_key();self.v=Vault(self.path,self.key)
        self.i=self.v.put({'legal_name':'Fictional Person','emails':'old@example.invalid','phones':'5555550100','education':'Fictional College'},'self')
        self.other=self.v.put({'legal_name':'Another Fictional Person'},'self')
        self.v._update_local_profile(self.i,lambda d:d.update({'local_test_metadata':{'keep':True}}))
        self.original=self.v.get(self.i)
        self.other_original=self.v.get(self.other)
        set_paused(self.root,True,confirmed=True)

    def edit(self,changes,**kwargs):
        options={'confirmed':True,'same_subject':True,'expected':self.original}
        options.update(kwargs)
        self.v.edit_profile_fields(self.i,changes,**options)

    def test_all_fields_and_reopen(self):
        changes={'legal_name':['Updated Fictional Person'],'aliases':['Fictional Alias'],'emails':['one@example.invalid','two@example.invalid'],'phones':['+1 (555) 555-0101','+44 20 7946 0958'],'addresses':['123 Fictional Street','456 Synthetic Avenue'],'usernames':['fictional.user','fictional_other'],'birth_date':['2000-01-01'],'employers':['Fictional Employer'],'education':['Synthetic University'],'websites':['https://example.invalid','second.example.invalid']}
        self.edit(changes)
        recovered=Vault(self.path,self.key).get(self.i)
        expected=dict(changes);expected['legal_name']=changes['legal_name'][0];expected['birth_date']=changes['birth_date'][0]
        self.assertEqual(recovered['attributes'],expected)
        self.assertEqual(recovered['authorization'],'self')
        self.assertEqual(recovered['local_test_metadata'],{'keep':True})
        self.assertEqual(self.v.get(self.other),self.other_original)
        self.assertEqual(set(self.v.list_profiles()),{self.i,self.other})
        self.assertTrue(paused(self.root))
        raw=self.path.read_bytes()
        for values in changes.values():
            for value in values:self.assertNotIn(value.encode(),raw)
        self.edit({'emails':['two@example.invalid'],'birth_date':[]},expected=recovered)
        actual=self.v.get(self.i)['attributes']
        self.assertEqual(actual['emails'],['two@example.invalid'])
        self.assertNotIn('birth_date',actual)

    def test_unmodified_fields_preserve_original_representation(self):
        self.edit({'websites':['https://example.invalid']})
        attrs=self.v.get(self.i)['attributes']
        self.assertEqual({k:v for k,v in attrs.items() if k!='websites'},self.original['attributes'])

    def test_invalid_edits_atomic(self):
        for changes in ({'legal_name':[]},{'legal_name':['One Name','Two Names']},{'emails':['bad']},{'phones':['abc']},{'addresses':['bad\nvalue']},{'birth_date':['2000-02-30']},{'birth_date':['2999-01-01']},{'birth_date':['20000101']},{'usernames':['bad@name']},{'aliases':['']},{'education':['same','same']},{'phones':['1']*9},{'websites':['x'*501]},{'authorization':['self']},{'emails':['new@example.invalid'],'birth_date':['bad']}):
            with self.subTest(changes=changes):
                with self.assertRaises(ValueError):self.edit(changes)
                self.assertEqual(self.v.get(self.i),self.original)
        for options in ({'confirmed':False},{'same_subject':False},{'expected':None}):
            with self.assertRaises(ValueError):self.edit({'emails':['new@example.invalid']},**options)
            self.assertEqual(self.v.get(self.i),self.original)

    def test_stale_and_consent_boundaries(self):
        self.edit({'emails':['new@example.invalid']})
        updated=self.v.get(self.i)
        with self.assertRaises(ValueError):self.edit({'phones':['5555550102']})
        self.assertEqual(self.v.get(self.i),updated)
        adult=self.v.put({'legal_name':'Consenting Fictional Adult'},'explicit_subject_consent')
        for i in (adult,self.i):
            if i==self.i:self.v.revoke(i)
            before=self.v.get(i)
            with self.assertRaises(ValueError):
                self.v.edit_profile_fields(i,{'emails':['new@example.invalid']},confirmed=True,same_subject=True,expected=before)
            self.assertEqual(self.v.get(i),before)

    def test_pause_recovery_and_migration(self):
        set_paused(self.root,False,confirmed=True)
        with self.assertRaises(ValueError):self.edit({'emails':['new@example.invalid']})
        set_paused(self.root,True,confirmed=True)
        for marker in (RECOVERY,PENDING,RETIRED):
            path=self.root/marker;path.touch()
            with self.assertRaises(ValueError):self.edit({'emails':['new@example.invalid']})
            path.unlink()
        self.assertEqual(self.v.get(self.i),self.original)

if __name__=='__main__':unittest.main()
