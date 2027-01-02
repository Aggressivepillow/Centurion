import re
import subprocess
import tempfile
import unittest
from pathlib import Path

from privacy_guardian.one_folder import launch_job, launch_update, updater_script

ROOT = Path(__file__).resolve().parents[1]
ONEFOLDER = ROOT / 'deploy' / 'windows' / 'onefolder'


class UpdaterLocationTests(unittest.TestCase):
    def layout(self, base, with_tools=True, with_release=True):
        version = base / 'Centurion' / 'versions' / '0123456789ab'
        (version / 'app').mkdir(parents=True)
        exe = version / 'app' / 'PrivacyGuardian.exe'
        exe.write_bytes(b'')
        if with_tools:
            (version / 'tools').mkdir()
            (version / 'tools' / 'overwatch.ps1').write_text('#')
        if with_release:
            (version / 'release.json').write_text('{}')
        return exe, version

    def test_found_only_in_frozen_windows_one_folder_layout(self):
        with tempfile.TemporaryDirectory() as d:
            exe, version = self.layout(Path(d))
            self.assertEqual(updater_script(exe, 'win32', True), version.resolve() / 'tools' / 'overwatch.ps1')
            self.assertIsNone(updater_script(exe, 'win32', False))
            self.assertIsNone(updater_script(exe, 'linux', True))

    def test_missing_pieces_or_other_layouts_fall_back(self):
        with tempfile.TemporaryDirectory() as d:
            exe, _ = self.layout(Path(d), with_tools=False)
            self.assertIsNone(updater_script(exe, 'win32', True))
        with tempfile.TemporaryDirectory() as d:
            exe, _ = self.layout(Path(d), with_release=False)
            self.assertIsNone(updater_script(exe, 'win32', True))
        with tempfile.TemporaryDirectory() as d:
            portable = Path(d) / 'PrivacyGuardian' / 'PrivacyGuardian.exe'
            portable.parent.mkdir()
            portable.write_bytes(b'')
            self.assertIsNone(updater_script(portable, 'win32', True))

    def test_launch_uses_system_powershell_with_update_action_only(self):
        calls = []
        launch_update(Path('C:/OW/versions/0123456789ab/tools/overwatch.ps1'),
                      popen=lambda args, **kw: calls.append((args, kw)), system_root='C:/Windows')
        args, kw = calls[0]
        self.assertTrue(args[0].replace('\\', '/').endswith('System32/WindowsPowerShell/v1.0/powershell.exe'))
        self.assertEqual(args[1:6], ['-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', args[5]])
        self.assertEqual(args[-4:], ['-Action', 'Update', '-Confirmed', '-PauseAtEnd'])
        self.assertEqual(kw['creationflags'], getattr(subprocess, 'CREATE_NEW_CONSOLE', 0))


class JobLauncherTests(unittest.TestCase):
    def test_only_known_jobs_and_actions(self):
        calls = []
        launch_job(Path('C:/OW/versions/0123456789ab/tools/overwatch.ps1'), 'Schedule', 'AutoSend',
                   popen=lambda args, **kw: calls.append(args), system_root='C:/Windows')
        self.assertEqual(calls[0][-5:], ['-Action', 'Schedule', '-Job', 'AutoSend', '-PauseAtEnd'])
        launch_job(Path('x.ps1'), 'Unschedule', 'Inbox', popen=lambda args, **kw: calls.append(args), system_root='C:/Windows')
        self.assertEqual(calls[1][-5:], ['-Action', 'Unschedule', '-Job', 'Inbox', '-PauseAtEnd'])
        launch_job(Path('x.ps1'), 'Schedule', 'Backup', popen=lambda args, **kw: calls.append(args), system_root='C:/Windows')
        self.assertIn('Backup', calls[-1])
        launch_job(Path('x.ps1'), 'Schedule', 'AutoSend', popen=lambda args, **kw: calls.append(args),
                   system_root='C:/Windows', confirmed=True)
        self.assertEqual(calls[-1][-2:], ['-Confirmed', '-PauseAtEnd'])
        launch_job(Path('x.ps1'), 'Schedule', 'Daily', popen=lambda args, **kw: calls.append(args), system_root='C:/Windows', confirmed=True)
        self.assertEqual(calls[-1][-4:], ['-Job', 'Daily', '-Confirmed', '-PauseAtEnd'])
        for action, job in (('Unschedule', 'Daily'), ('Task', 'AutoSend'), ('Task', 'Inbox'), ('Schedule', 'Other'), ('Update', 'AutoSend')):
            with self.assertRaises(ValueError):
                launch_job(Path('x.ps1'), action, job, popen=lambda *a, **k: self.fail())


class OneFolderScriptContractTests(unittest.TestCase):
    """Static guards: the PowerShell flow is exercised on Windows by windows-release.yml."""

    def setUp(self):
        self.ps = (ONEFOLDER / 'overwatch.ps1').read_text(encoding='utf-8')

    def test_release_assets_match_the_centurion_updater(self):
        from privacy_guardian import release_check
        repo = 'Aggressivepillow/Centurion'
        self.assertEqual(release_check.REPO, 'https://github.com/' + repo)
        self.assertEqual(release_check.ENDPOINT, 'https://api.github.com/repos/' + repo + '/releases/latest')
        self.assertIn("$Repo = '" + repo + "'", self.ps)
        self.assertIn("$AssetName = 'Centurion-Windows-x64.zip'", self.ps)
        wf = (ROOT / '.github/workflows/windows-release.yml').read_text(encoding='utf-8')
        self.assertIn('gh release create "build-$ID" Centurion-Windows-x64.zip ', wf)
        self.assertIn("'out/Centurion'", wf)

    def test_updater_verifies_before_switching(self):
        order = [self.ps.index(k) for k in (
            "function Invoke-Update", "Get-Sha256 $download) -cne $latest.Sha256", "Assert-ZipEntries $zipPath $id",
            "$count = Assert-Payload $newDir $release", "Test-Build $newDir", "Write-Id 'current.txt' $id")]
        self.assertEqual(order, sorted(order))
        self.assertIn("'^build-([0-9a-f]{12})$'", self.ps)
        self.assertIn('https://github.com/$Repo/releases/download/build-$id/$AssetName', self.ps)
        self.assertIn('$r.draft -or $r.prerelease', self.ps)

    def test_runtime_comes_from_microsoft_and_is_signature_checked(self):
        self.assertIn("$RuntimeUrl = 'https://aka.ms/vc14/vc_redist.x64.exe'", self.ps)
        self.assertEqual(self.ps.count('O=Microsoft Corporation'), 2)
        self.assertIn("[Version]'14.52.37029.0'", self.ps)
        self.assertIn('This build bundles its own runtime', self.ps)
        self.assertIn('Confirm-Step "Download it from $RuntimeUrl', self.ps)

    def test_every_exit_path_can_pause_for_the_in_app_window(self):
        body = self.ps.split('function Exit-Centurion', 1)[1]
        self.assertNotRegex(body.split('\n', 4)[-1], r'(?m)^\s*exit \d')
        self.assertIn("if ($PauseAtEnd) { [void](Read-Host 'Press Enter to close this window') }", self.ps)

    def test_scheduled_send_needs_typed_consent_and_follows_current_build(self):
        self.assertIn("[ValidateSet('AutoSend', 'Inbox', 'Recheck', 'Discovery', 'Backup', 'Forms', 'Daily', 'Times')][string]$Job", self.ps)
        # Daily registers only these, after one agreement. Times moves the ones already registered. Neither is something to run or remove.
        self.assertIn("$DailyJobs = @('AutoSend', 'Inbox', 'Recheck', 'Forms')", self.ps)
        self.assertEqual(self.ps.count("if (-not $Job -or $Job -in 'Daily', 'Times') { throw 'Choose one job.' }"), 2)
        self.assertIn("(Read-Host 'Type REGISTER to turn on these daily runs') -cne 'REGISTER'", self.ps)
        self.assertIn("Flags = @('--inbox-auto-once')", self.ps)
        self.assertIn("'PrivacyGuardian-InboxAuto'", self.ps)
        self.assertIn("$AtGiven = $PSBoundParameters.ContainsKey('At')", self.ps)
        self.assertIn("Flags = @('--recheck-once')", self.ps)
        self.assertIn("$j.ContainsKey('DefaultAt')", self.ps)
        self.assertIn("Confirm = 'REGISTER'", self.ps)
        # -Confirmed answers only the first question; a repair or a runtime download still asks.
        self.assertIn('if (-not (Confirm-Step "Installed files failed verification.', self.ps)
        self.assertIn('if (-not (Confirm-Step "Download it from $RuntimeUrl', self.ps)
        self.assertIn('SENDS REAL EMAILS', self.ps)
        self.assertIn("Flags = @('--auto-send-once')", self.ps)
        self.assertIn("throw 'Scheduled run is not using the active build.'", self.ps)
        task = self.ps.split('function Invoke-Task', 1)[1].split('function ', 1)[0]
        self.assertLess(task.index('Assert-Payload'), task.index('Start-Process'))
        self.assertNotIn('Install-Runtime', task)

    def test_browser_edition_self_test_runs_when_present(self):
        self.assertIn("if (Test-Path -LiteralPath (Join-Path $Dir 'app\\browser-edition.txt')) { $modes += '--browser-smoke-test' }", self.ps)

    def test_never_touches_vault_data(self):
        self.assertNotIn('.privacy-guardian\\', self.ps.split('#>', 1)[1])
        self.assertNotRegex(self.ps.split('#>', 1)[1], r'(?i)--root|vault\.db|Remove-Item[^\n]*\$HOME')

    def test_root_launchers_are_crlf_and_call_the_active_build(self):
        for name, action in (('Start Centurion.cmd', 'Start'), ('Update Centurion.cmd', 'Update'),
                             ('Roll back Centurion.cmd', 'Rollback')):
            raw = (ONEFOLDER / name).read_bytes()
            self.assertNotIn(b'\n', raw.replace(b'\r\n', b''), name)
            text = raw.decode('ascii')
            self.assertIn('set /p CUR=<"%OW%current.txt"', text)
            self.assertIn('versions\\%CUR%\\tools\\overwatch.ps1" -Action ' + action, text)
            self.assertIn('%SystemRoot%\\System32\\WindowsPowerShell\\v1.0\\powershell.exe', text)

    def test_updates_fit_the_windows_path_limit(self):
        # Windows PowerShell stops at 260 characters. Unpacking must add little to the folder's own length.
        self.assertIn("(New-ShortName '.s-')", self.ps)
        self.assertNotRegex(self.ps, r"'\.(staging|replaced|centurion-install)-' \+ \[Guid\]")
        update = self.ps.split('function Invoke-Update', 1)[1]
        self.assertLess(update.index('Assert-PathLength $zipPath $staging'), update.index('ExtractToDirectory'))
        build = (ROOT / '.github' / 'workflows' / 'windows-browser-build.yml').read_text(encoding='utf-8')
        self.assertLess(build.index('driver/package/lib/tools/skills'), build.index('package_integrity create'))
        self.assertIn('$_.Length -gt 105', build)
        # Updaters already installed use a 50-character folder; a default extraction to Downloads must still fit.
        old = len(r'C:\Users\Twentycharacteruser1\Downloads\Centurion-Windows-x64\Centurion') + 50 + len(r'\Centurion\versions\0123456789ab\app') + 1 + 98
        self.assertLessEqual(old, 259)

    def test_daily_jobs_also_run_on_battery(self):
        flags = '-AllowStartIfOnBatteries -DontStopIfGoingOnBatteries'
        self.assertIn(flags, self.ps)
        for script in (ROOT / 'deploy' / 'windows').glob('register-*.ps1'):
            self.assertIn(flags, script.read_text(encoding='utf-8'), script.name)
        repair = self.ps.split('function Repair-JobPower', 1)[1].split('function ', 1)[0]
        self.assertIn("-notmatch '-Action Task -Job '", repair)
        self.assertNotIn('Register-ScheduledTask', repair)

    def test_release_workflow_tests_before_publishing(self):
        wf = (ROOT / '.github' / 'workflows' / 'windows-release.yml').read_text(encoding='utf-8')
        self.assertIn("permissions:\n  contents: read", wf)
        self.assertEqual(len(re.findall(r'contents: write', wf)), 1)
        self.assertIn('needs: package', wf)
        self.assertIn("github.ref == 'refs/heads/main'", wf)
        self.assertIn("workflows: ['Optional Windows browser build']", wf)
        self.assertIn("'PrivacyGuardian-Windows-x64-browser'", wf)
        for needle in ('prepare-owner-system-crt.ps1', 'Tampered payload was accepted', 'Wrong digest was accepted',
                       'Mismatched previous build was accepted', 'persist-credentials: false'):
            self.assertIn(needle, wf)
        for action in re.findall(r'uses: (\S+)', wf):
            self.assertRegex(action, r'@[0-9a-f]{40}$')


if __name__ == '__main__':
    unittest.main()
