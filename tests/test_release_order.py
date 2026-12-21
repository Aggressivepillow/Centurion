import unittest
from pathlib import Path

class ReleaseOrder(unittest.TestCase):
    def test_guard_is_inside_serial_publisher(self):
        root=Path(__file__).resolve().parents[1]/'.github/workflows'
        package,publish=(root/'windows-release.yml').read_text().split('  publish:\n    needs: package')
        self.assertNotIn('group: overwatch-release',package)
        for value in ('head_repository.full_name','head_branch -cne','info.path -cne','head_sha == github.sha'):
            self.assertIn(value,package)
        parts=['group: overwatch-release','queue: max','sha256sum -c','git/ref/heads/main',
               'if [[ "$head" != "$COMMIT" ]]','exit 0','gh release create','--latest']
        for token in parts:publish=publish.split(token,1)[1]

    def test_every_main_head_and_rerun(self):
        wf=(Path(__file__).resolve().parents[1]/'.github/workflows/windows-browser-build.yml').read_text()
        self.assertNotIn('paths:',wf.split('permissions:')[0])
        self.assertIn('name: PrivacyGuardian-Windows-x64-browser\n          overwrite: true',wf)
