import io
import tarfile
import unittest

from scripts.container_setuptools_inventory import inventory

class SetuptoolsInventoryTests(unittest.TestCase):
    def test_metadata_and_wheel_and_link_without_extraction(self):
        stream=io.BytesIO()
        with tarfile.open(fileobj=stream,mode='w') as tar:
            for name,data in (
                ('usr/local/lib/setuptools-84.2.1.dist-info/METADATA',b'Name: setuptools\nVersion: 84.2.1\n\n'),
                ('opt/old/setuptools-70.3.0-py3-none-any.whl',b'wheel bytes'),
                ('usr/local/lib/unrelated.dist-info/METADATA',b'Name: other\nVersion: 1\n\n'),
                ('usr/local/lib/setuptools/main.py',b'code')):
                entry=tarfile.TarInfo(name);entry.size=len(data)
                tar.addfile(entry,io.BytesIO(data))
            link=tarfile.TarInfo('opt/setuptools');link.type=tarfile.SYMTYPE
            link.linkname='/outside';tar.addfile(link)
        stream.seek(0)
        result=inventory(stream)
        rows=result['setuptools_paths']
        self.assertEqual(len(rows),3)
        self.assertEqual([r['version'] for r in rows if 'version' in r],['84.2.1'])
        self.assertEqual([r['target'] for r in rows if 'target' in r],['/outside'])
        self.assertFalse(result['security_clearance'])

    def test_empty_inventory_is_not_clearance(self):
        stream=io.BytesIO()
        with tarfile.open(fileobj=stream,mode='w'):pass
        stream.seek(0)
        self.assertEqual(inventory(stream)['setuptools_paths'],[])
