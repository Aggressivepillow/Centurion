import unittest
from types import SimpleNamespace
from privacy_guardian.build_sbom import inventory

def dist(name,version):
    return SimpleNamespace(metadata={'Name':name},version=version)

class SBOMTests(unittest.TestCase):
    def test_inventory(self):
        result=inventory([dist('Z_Project','1.0'),dist('A.Project','2.0+local')],'a'*40)
        self.assertEqual(result['bomFormat'],'CycloneDX')
        self.assertEqual(result['specVersion'],'1.6')
        self.assertEqual(result['metadata']['component']['version'],'a'*40)
        self.assertEqual([x['name'] for x in result['components']],['a-project','z-project'])
        self.assertEqual(result['components'][0]['purl'],'pkg:pypi/a-project@2.0%2Blocal')
    def test_fail_closed(self):
        for rows,commit in (([],'a'*40),([dist('A','1'),dist('a','2')],'a'*40),
                            ([dist('bad/name','1')],'a'*40),([dist('A','1')],'main')):
            with self.assertRaises(ValueError):inventory(rows,commit)
