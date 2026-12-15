import unittest
from copy import deepcopy
from privacy_guardian.dependency_hashes import candidate

class DependencyHashesTests(unittest.TestCase):
    def setUp(self):
        self.installed=[{'name':'Synthetic_Package','version':'1.2.3'}]
        self.report={'version':'1','install':[{
            'metadata':{'name':'synthetic-package','version':'1.2.3'},
            'is_direct':False,'is_yanked':False,
            'download_info':{'url':'https://files.pythonhosted.org/packages/synthetic_package-1.2.3-py3-none-any.whl',
                             'archive_info':{'hashes':{'sha256':'a'*64}}}}]}
    def test_candidate(self):
        result=candidate(self.installed,[self.report])
        self.assertIn('synthetic-package==1.2.3 --hash=sha256:'+'a'*64,result)
    def test_incomplete_duplicate_and_mismatch(self):
        for reports in ([],[self.report,self.report]):
            with self.assertRaises(ValueError):candidate(self.installed,reports)
        with self.assertRaises(ValueError):candidate([{'name':'Synthetic_Package','version':'2'}],[self.report])
    def test_refuse_nonapproved_artifacts(self):
        for url in ('http://files.pythonhosted.org/x.whl','https://other.invalid/x.whl','https://files.pythonhosted.org/x.tar.gz'):
            report=deepcopy(self.report)
            report['install'][0]['download_info']['url']=url
            with self.assertRaises(ValueError):candidate(self.installed,[report])
        for field in ('is_direct','is_yanked'):
            report=deepcopy(self.report);report['install'][0][field]=True
            with self.assertRaises(ValueError):candidate(self.installed,[report])
        report=deepcopy(self.report)
        report['install'][0]['download_info']['archive_info']['hashes']['sha256']='invalid'
        with self.assertRaises(ValueError):candidate(self.installed,[report])
