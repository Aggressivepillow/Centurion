import json
import tempfile
import unittest
from pathlib import Path
from privacy_guardian.release_check import check,MAX_RESPONSE,REPO
from privacy_guardian.controls import set_paused

class ReleaseCheckTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name)
    def get(self,tag,**kwargs):
        data={'tag_name':tag,'draft':False,'prerelease':False,'html_url':'https://evil.invalid/','assets':[{'browser_download_url':'https://evil.invalid/'}]}|kwargs
        return check(self.root,confirmed=True,installed='0.43.0',transport=lambda:json.dumps(data).encode())
    def test_numeric_order_and_fixed_link(self):
        r=self.get('v0.100.0')
        self.assertEqual(r['status'],'newer_release_available')
        self.assertEqual(r['release_page'],REPO+'/releases/tag/v0.100.0')
        self.assertFalse(r['downloaded']);self.assertFalse(r['publisher_verified'])
        self.assertEqual(self.get('v0.9.0')['status'],'no_newer_release')
        self.assertEqual(list(self.root.iterdir()),[])
    def test_one_folder_build_tag(self):
        r=self.get('build-0123456789ab')
        self.assertEqual(r['status'],'one_folder_build_published')
        self.assertEqual(r['release_page'],REPO+'/releases/tag/build-0123456789ab')
        for tag in ('build-0123456789AB','build-0123456789a','build-0123456789abc','build-../x'):
            with self.assertRaises(ValueError):self.get(tag)
    def test_no_release(self):
        self.assertEqual(check(self.root,confirmed=True,transport=lambda:None)['status'],'no_public_release_found')
    def test_invalid_release(self):
        for tag in ('../../evil','v0.44.0-beta','0.044.0','https://evil.invalid'):
            with self.assertRaises(ValueError):self.get(tag)
        with self.assertRaises(ValueError):self.get('v0.44.0',draft=True)
        with self.assertRaises(ValueError):self.get('v0.44.0',prerelease=True)
        with self.assertRaises(ValueError):check(self.root,confirmed=True,transport=lambda:b'x'*(MAX_RESPONSE+1))
    def test_consent_and_pause(self):
        with self.assertRaises(ValueError):check(self.root,transport=lambda:self.fail())
        set_paused(self.root,True,confirmed=True)
        with self.assertRaises(ValueError):check(self.root,confirmed=True,transport=lambda:self.fail())
