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

    def test_current_stale_and_failed_head_lookup(self):
        import shutil,subprocess,textwrap
        bash=Path(r'C:\Program Files\Git\bin\bash.exe')
        if not bash.is_file():bash=shutil.which('bash')
        if not bash:self.skipTest('Bash required for release gate')
        workflow=(Path(__file__).resolve().parents[1]/'.github/workflows/windows-release.yml').read_text()
        gate=workflow[workflow.index('          head=$(gh api'):workflow.index('          gh release create')]
        # Substitute only the GitHub lookup. No credentials or repository access.
        script='''set -euo pipefail
GITHUB_REPOSITORY=test/fixture
GITHUB_STEP_SUMMARY=/dev/null
COMMIT=$1
ID=$1
latest=$2
gh() {
  [[ "$1" == api && "$2" == repos/test/fixture/git/ref/heads/main ]] || return 1
  [[ "$latest" != unavailable ]] || return 1
  echo "$latest"
}
'''+textwrap.dedent(gate)+'echo publish'
        for latest,ok,output in [('a'*40,True,'publish'),('b'*40,True,''),('bad',False,''),('unavailable',False,'')]:
            with self.subTest(latest=latest):
                r=subprocess.run([bash,'--noprofile','--norc','-c',script,'gate','a'*40,latest],
                                 capture_output=True,text=True,timeout=10)
                self.assertEqual((r.returncode==0,r.stdout.strip()),(ok,output),r.stderr)

    def test_every_main_head_and_rerun(self):
        wf=(Path(__file__).resolve().parents[1]/'.github/workflows/windows-browser-build.yml').read_text()
        self.assertNotIn('paths:',wf.split('permissions:')[0])
        self.assertIn('name: PrivacyGuardian-Windows-x64-browser\n          overwrite: true',wf)
