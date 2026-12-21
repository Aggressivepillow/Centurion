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
""", encoding="ascii")
            subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive",
                            "-ExecutionPolicy", "Bypass", "-File", str(script)],
                           check=True, timeout=30)
