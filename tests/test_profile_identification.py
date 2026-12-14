import tempfile
import unittest
from pathlib import Path
from privacy_guardian.vault import Vault,generate_key

class IdentificationTests(unittest.TestCase):
    def test_local_name_mapping_and_revocation(self):
        with tempfile.TemporaryDirectory() as tmp:
            v=Vault(Path(tmp)/'identity.vault',generate_key())
            a=v.put({'legal_name':'Synthetic Test Person','emails':'test@example.invalid'},'self')
            b=v.put({'legal_name':'Fictional Second Person','addresses':'123 Example St'},'self')
            rows={i:(name,auth) for i,name,auth in v.identification_rows()}
            self.assertEqual(rows,{a:('Synthetic Test Person','self'),b:('Fictional Second Person','self')})
            self.assertNotIn('test@example.invalid',str(rows))
            self.assertNotIn('123 Example St',str(rows))
            self.assertNotIn(b'Synthetic Test Person',v.path.read_bytes())
            v.revoke(a)
            self.assertEqual(dict((i,auth) for i,_,auth in v.identification_rows())[a],'revoked')
            v.delete(b)
            self.assertEqual(len(v.identification_rows()),1)
