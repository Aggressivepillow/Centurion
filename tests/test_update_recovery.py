import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "deploy/windows/onefolder/overwatch.ps1"


class Recovery(unittest.TestCase):
    def test_package_repair_after_tamper(self):
        workflow = (ROOT / ".github/workflows/windows-release.yml").read_text()
        self.assertLess(workflow.index("Tampered payload was started"),
                        workflow.index("Repaired payload failed validation"))

    @unittest.skipUnless(shutil.which("powershell.exe"), "Windows PowerShell")
    def test_pointer_swap_and_move_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tools = root / "versions/aaaaaaaaaaaa/tools"
            tools.mkdir(parents=True)
            script = tools / "recovery.ps1"
            script.write_text(SCRIPT.read_text().split("# Scheduled jobs.")[0] + """
Write-Id 'current.txt' 'aaaaaaaaaaaa'
Write-Id 'current.txt' 'bbbbbbbbbbbb'
Write-Id 'current.txt' 'bbbbbbbbbbbb'
if ((Read-Id 'previous.txt') -cne 'aaaaaaaaaaaa') { throw 'Lost previous' }
Write-Id 'current.txt' (Read-Id 'previous.txt')
if ((Read-Id 'current.txt') -cne 'aaaaaaaaaaaa') { throw 'Rollback failed' }
if ((Read-Id 'previous.txt') -cne 'bbbbbbbbbbbb') { throw 'Lost reverse target' }
$target = Join-Path $VersionsDir 'cccccccccccc'
[void][IO.Directory]::CreateDirectory($target)
[IO.File]::WriteAllText((Join-Path $target 'marker'), 'old')
$failed = $false
try { Install-VerifiedDirectory (Join-Path $VersionsDir 'missing') $target }
catch { $failed = $true }
if (-not $failed -or (Get-Content (Join-Path $target 'marker')) -ne 'old') { throw 'Restore failed' }
Remove-RetiredVersion 'cccccccccccc'
if (-not (Test-Path (Join-Path $target 'marker'))) { throw 'Unrecognized version removed' }
function Say([string]$m) { $script:notice = $m }
Show-RollbackStatus
if ($script:notice -notlike 'Rollback unavailable*') { throw 'Bad rollback advertised' }
function New-Fixture([string]$id) {
    $dir = Join-Path $VersionsDir $id
    $app = Join-Path $dir 'app'
    [void][IO.Directory]::CreateDirectory($app)
    [void][IO.Directory]::CreateDirectory((Join-Path $dir 'tools'))
    [IO.File]::WriteAllText((Join-Path $dir 'tools/overwatch.ps1'), '# fixture')
    $commit = $id + ('0' * 28)
    $exe = Join-Path $app 'PrivacyGuardian.exe'
    [IO.File]::WriteAllText($exe, 'test')
    $manifest = Join-Path $app 'package-manifest.json'
    @{format='PG-PACKAGE-1';source_commit=$commit;files=@{'PrivacyGuardian.exe'=@{bytes=4;sha256=(Get-Sha256 $exe)}}} | ConvertTo-Json -Depth 5 | Set-Content $manifest
    @{format='OVERWATCH-RELEASE-1';id=$id;source_commit=$commit;manifest_sha256=(Get-Sha256 $manifest)} | ConvertTo-Json | Set-Content (Join-Path $dir 'release.json')
}
New-Fixture 'bbbbbbbbbbbb'
Show-RollbackStatus
if ($script:notice -notlike 'Rollback available*') { throw 'Missing valid rollback' }
Remove-RetiredVersion 'bbbbbbbbbbbb'
if (-not (Test-Path "$VersionsDir/bbbbbbbbbbbb")) { throw 'Rollback removed' }
New-Fixture 'dddddddddddd'
New-Fixture 'eeeeeeeeeeee'
Remove-RetiredVersion 'dddddddddddd'
if ((Test-Path "$VersionsDir/dddddddddddd") -or -not (Test-Path "$VersionsDir/eeeeeeeeeeee")) { throw 'Wrong cleanup target' }
""", encoding="ascii")
            subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive",
                            "-ExecutionPolicy", "Bypass", "-File", str(script)],
                           env={k:v for k,v in os.environ.items() if k.upper() != "PSMODULEPATH"},
                           check=True, timeout=30)
