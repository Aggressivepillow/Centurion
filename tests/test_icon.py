import base64
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest
from privacy_guardian.desktop_theme import ICON,icon_images

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/'deploy/windows/onefolder/overwatch.ps1'

class IconTests(unittest.TestCase):
    def test_icon_holds_square_png_pictures(self):
        sizes=[]
        for png in icon_images():
            self.assertEqual(png[:8],b'\x89PNG\r\n\x1a\n')
            width,height=struct.unpack('>II',png[16:24])
            self.assertEqual(width,height);sizes.append(width)
        self.assertEqual(sizes,[16,20,24,30,32,36,40,48,60,64,72,96,128,256])
        self.assertTrue(ICON.is_file())

    def test_shipped_builds_embed_the_icon(self):
        for name in ('windows-build.yml','windows-browser-build.yml'):
            text=(ROOT/'.github/workflows'/name).read_text(encoding='utf-8')
            self.assertIn('--icon privacy_guardian/data/centurion.ico',text)

    @unittest.skipUnless(os.name=='nt','Windows shortcuts')
    def test_shortcuts_are_made_once_and_others_are_kept(self):
        run=r'''
$ErrorActionPreference='Stop'; Set-StrictMode -Version Latest
$ast=[Management.Automation.Language.Parser]::ParseFile($env:PS_SCRIPT,[ref]$null,[ref]$null)
foreach($f in $ast.FindAll({$args[0] -is [Management.Automation.Language.FunctionDefinitionAst] -and $args[0].Name -in 'Test-Reparse','Update-Shortcuts'},$true)){Invoke-Expression $f.Extent.Text}
$r=$env:FIXTURE; $ow="$r\ow"; $desk="$r\desk"; $up="$r\up"
foreach($d in $ow,$desk,$up){New-Item -ItemType Directory -Path $d|Out-Null}
$cmd="$ow\Start Centurion.cmd"; Set-Content $cmd 'x'; $shell=New-Object -ComObject WScript.Shell
function Show($d){ if(Test-Path "$d\Centurion.lnk"){$l=$shell.CreateShortcut("$d\Centurion.lnk"); "$($l.TargetPath -ieq $cmd) $($l.IconLocation)"}else{'none'} }
Update-Shortcuts $cmd "$r\one.exe" $ow $desk $up
Show $ow; Show $desk; Show $up
Remove-Item "$desk\Centurion.lnk"
Update-Shortcuts $cmd "$r\two.exe" $ow $desk $up
Show $ow; Show $desk
$own=$shell.CreateShortcut("$desk\Centurion.lnk"); $own.TargetPath="$r\ow"; $own.IconLocation="$r\mine.ico,0"; $own.Save()
Update-Shortcuts $cmd "$r\two.exe" $ow $desk $up
Show $desk
'''
        with tempfile.TemporaryDirectory(dir=Path.home()) as folder:
            env=dict(os.environ,PS_SCRIPT=str(SCRIPT),FIXTURE=folder)
            encoded=base64.b64encode(run.encode('utf-16-le')).decode('ascii')
            done=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-EncodedCommand',encoded],env=env,capture_output=True,text=True,timeout=60)
            self.assertEqual(done.returncode,0,done.stderr)
            got=done.stdout.split('\n')
        self.assertTrue(got[0].startswith('True ') and got[0].endswith('one.exe,0'),got)
        self.assertEqual(got[1],got[0]);self.assertEqual(got[2],'none')
        self.assertTrue(got[3].endswith('two.exe,0'),got);self.assertEqual(got[4],'none')
        self.assertTrue(got[5].startswith('False ') and got[5].endswith('mine.ico,0'),got)

    @unittest.skipUnless(os.name=='nt','Windows shortcuts')
    def test_installed_start_menu_icon_follows_the_active_build(self):
        run=r'''
$ErrorActionPreference='Stop'; Set-StrictMode -Version Latest
$ast=[Management.Automation.Language.Parser]::ParseFile($env:PS_SCRIPT,[ref]$null,[ref]$null)
foreach($f in $ast.FindAll({$args[0] -is [Management.Automation.Language.FunctionDefinitionAst] -and $args[0].Name -in 'Test-Reparse','Update-InstalledIcon'},$true)){Invoke-Expression $f.Extent.Text}
$r=$env:FIXTURE; $shell=New-Object -ComObject WScript.Shell
$l=$shell.CreateShortcut("$r\Centurion.lnk"); $l.TargetPath="$r\Start Centurion.cmd"; $l.IconLocation="$r\old.exe,0"; $l.Save()
Update-InstalledIcon "$r\new.exe" $r 'HKCU:\Software\Centurion-test-missing'
$shell.CreateShortcut("$r\Centurion.lnk").IconLocation
'''
        with tempfile.TemporaryDirectory(dir=Path.home()) as folder:
            env=dict(os.environ,PS_SCRIPT=str(SCRIPT),FIXTURE=folder)
            encoded=base64.b64encode(run.encode('utf-16-le')).decode('ascii')
            done=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-EncodedCommand',encoded],env=env,capture_output=True,text=True,timeout=60)
            self.assertEqual(done.returncode,0,done.stderr)
        self.assertTrue(done.stdout.strip().endswith('new.exe,0'),done.stdout)

if __name__=='__main__':unittest.main()
