<#
Centurion one-folder launcher, updater and rollback (Windows PowerShell 5.1 or later, x64).

Folder layout (created by the release workflow; see docs/one-folder-updates.md):
  Centurion\Start Centurion.cmd, Update Centurion.cmd, Roll back Centurion.cmd
  Centurion\current.txt, previous.txt          12-character build id of the active / prior version
  Centurion\versions\<id>\release.json         build id, full commit, package manifest SHA-256
  Centurion\versions\<id>\app\                 manifest-covered PrivacyGuardian.exe payload
  Centurion\versions\<id>\tools\overwatch.ps1  this script

Every action verifies the active payload against its manifest before use. The app relies on the
Microsoft Visual C++ runtime installed in Windows (serviced by Windows Update), not on bundled copies.
If it is missing or too old, Start offers to download Microsoft's official installer, checks its
Microsoft signature and runs it (one administrator prompt). Update downloads only the latest public
GitHub Release of this repository, checks its size and SHA-256, verifies every file, runs the packaged
self-tests on fictional data and only then switches versions, keeping the previous one for rollback.
Install copies the active build to %LOCALAPPDATA%\Programs\Centurion (this user only, no administrator), adds
shortcuts and an Installed apps entry, and asks the app itself to copy the data folder under Documents. Vault
data lives in a separate data directory and is never read or changed by this script; Uninstall leaves it alone. Releases are not publisher-signed: trust rests on GitHub and HTTPS.
#>
[CmdletBinding()]
param(
    [ValidateSet('Start', 'Update', 'Rollback', 'Check', 'Schedule', 'Unschedule', 'Task', 'Install', 'Uninstall')][string]$Action = 'Start',
    # Scheduled jobs that run the active build unattended (Schedule/Unschedule/Task). Daily and Times are for Schedule only.
    [ValidateSet('AutoSend', 'Inbox', 'Recheck', 'Discovery', 'Backup', 'Forms', 'Daily', 'Times')][string]$Job,
    [ValidatePattern('^([01][0-9]|2[0-3]):[0-5][0-9]$')][string]$At = '10:15',
    [switch]$Yes,
    # Test hooks for CI: update from a local release ZIP with an explicit digest instead of GitHub.
    [string]$LocalZip,
    [ValidatePattern('^[0-9a-f]{64}$')][string]$LocalZipSha256,
    [switch]$Reinstall,
    [switch]$SkipRuntimeInstall,
    # Install without moving the data folder (CI; the app packaged for a pull request may not support it).
    [switch]$KeepData,
    # Set by the in-app button, whose console window would otherwise close before the result can be read.
    [switch]$PauseAtEnd,
    # Set when the person already agreed in the app, so the same question is not typed again here. Unlike -Yes
    # it covers only the first question of Install, Update or Schedule, never a repair or a runtime download.
    [switch]$Confirmed
)
$AtGiven = $PSBoundParameters.ContainsKey('At')
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
Add-Type -AssemblyName System.IO.Compression.FileSystem

$Repo = 'Aggressivepillow/Centurion'
$AssetName = 'Centurion-Windows-x64.zip'
$RuntimeUrl = 'https://aka.ms/vc14/vc_redist.x64.exe'
$MinRuntime = [Version]'14.52.37029.0'
$RootFiles = @('Start Centurion.cmd', 'Update Centurion.cmd', 'Roll back Centurion.cmd', 'current.txt', 'README.txt')
$IdPattern = '^[0-9a-f]{12}$'

function Say([string]$m) { Write-Host $m }
function Get-Sha256([string]$Path) { (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant() }
function Test-Reparse($Item) { ($Item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0 }
function Confirm-Step([string]$Question) {
    if ($Yes) { return $true }
    return ((Read-Host "$Question [y/N]") -match '^(y|yes)$')
}

if ($env:OS -ne 'Windows_NT' -or -not [Environment]::Is64BitProcess) { throw 'Centurion needs 64-bit Windows PowerShell.' }
$VersionDir = Split-Path -Parent $PSScriptRoot
$VersionsDir = Split-Path -Parent $VersionDir
$OwRoot = Split-Path -Parent $VersionsDir
if ((Split-Path -Leaf $VersionsDir) -cne 'versions' -or (Split-Path -Leaf $PSScriptRoot) -cne 'tools') { throw 'Unexpected Centurion folder layout.' }
foreach ($p in @($OwRoot, $VersionsDir, $VersionDir)) { if (Test-Reparse (Get-Item -LiteralPath $p)) { throw 'Linked Centurion folder refused.' } }

function Read-Id([string]$Name) {
    $path = Join-Path $OwRoot $Name
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { return $null }
    if (Test-Reparse (Get-Item -LiteralPath $path -Force)) { throw "Linked $Name refused." }
    $value = (Get-Content -LiteralPath $path -Raw).Trim()
    if ($value -notmatch $IdPattern) { throw "$Name is damaged." }
    return $value
}
function Write-Id([string]$Name, [string]$Value) {
    if ($Name -cne 'current.txt' -or $Value -cnotmatch $IdPattern) { throw 'Invalid build pointer.' }
    $active = Join-Path $OwRoot $Name
    $prior = Join-Path $OwRoot 'previous.txt'
    $old = Read-Id $Name
    if ($old -ceq $Value) { return }
    if (Test-Path -LiteralPath $prior) {
        $item = Get-Item -LiteralPath $prior -Force
        if ($item.PSIsContainer -or (Test-Reparse $item)) { throw 'Unsafe previous build pointer.' }
    }
    $tmp = Join-Path $OwRoot ([IO.Path]::GetRandomFileName())
    try {
        [IO.File]::WriteAllText($tmp, $Value + "`r`n", [Text.Encoding]::ASCII)
        if ($old) { [IO.File]::Replace($tmp, $active, $prior) }
        else { [IO.File]::Move($tmp, $active) }
    } finally {
        if ([IO.File]::Exists($tmp)) { [IO.File]::Delete($tmp) }
    }
}

function Install-VerifiedDirectory([string]$Source, [string]$Target) {
    if (-not (Test-Path -LiteralPath $Target)) { [IO.Directory]::Move($Source, $Target); return }
    if (Test-Reparse (Get-Item -LiteralPath $Target -Force)) { throw 'Linked build refused.' }
    $saved = Join-Path $VersionsDir (New-ShortName '.replaced-')
    [IO.Directory]::Move($Target, $saved)
    try { [IO.Directory]::Move($Source, $Target) }
    catch {
        [IO.Directory]::Move($saved, $Target)
        throw
    }
    Say "Previous copy retained for recovery at $saved."
}

function Read-Release([string]$Dir) {
    $r = Get-Content -LiteralPath (Join-Path $Dir 'release.json') -Raw | ConvertFrom-Json
    if ($r.format -cne 'OVERWATCH-RELEASE-1' -or [string]$r.id -notmatch $IdPattern -or [string]$r.source_commit -notmatch '^[0-9a-f]{40}$' -or
        [string]$r.manifest_sha256 -notmatch '^[0-9a-f]{64}$' -or -not ([string]$r.source_commit).StartsWith([string]$r.id) -or (Split-Path -Leaf $Dir) -cne $r.id) {
        throw 'Release record is damaged or does not match its folder.'
    }
    return $r
}

function Assert-Payload([string]$Dir, $Release) {
    foreach ($part in @($Dir, (Join-Path $Dir 'app'), (Join-Path $Dir 'release.json'))) {
        if (Test-Reparse (Get-Item -LiteralPath $part -Force)) { throw 'Linked build component refused.' }
    }
    $app = Join-Path $Dir 'app'
    $manifestPath = Join-Path $app 'package-manifest.json'
    if ((Get-Sha256 $manifestPath) -cne $Release.manifest_sha256) { throw 'Package manifest does not match the release record.' }
    $manifest = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
    if ($manifest.format -cne 'PG-PACKAGE-1' -or $manifest.source_commit -cne $Release.source_commit) { throw 'Manifest format or commit mismatch.' }
    $expected = @{}
    foreach ($p in $manifest.files.PSObject.Properties) { $expected[$p.Name] = $p.Value }
    $rootFull = (Resolve-Path -LiteralPath $app).Path.TrimEnd('\')
    $seen = 0
    foreach ($d in Get-ChildItem -LiteralPath $app -Recurse -Force -Directory) { if (Test-Reparse $d) { throw 'Linked directory in package.' } }
    foreach ($f in Get-ChildItem -LiteralPath $app -Recurse -Force -File) {
        if (Test-Reparse $f) { throw 'Linked file in package.' }
        $rel = $f.FullName.Substring($rootFull.Length + 1).Replace('\', '/')
        if ($rel -ceq 'package-manifest.json') { continue }
        if (-not $expected.ContainsKey($rel)) { throw "Unexpected file in package: $rel" }
        $e = $expected[$rel]
        if ($f.Length -ne $e.bytes -or (Get-Sha256 $f.FullName) -cne $e.sha256) { throw "Modified file in package: $rel" }
        $seen++
    }
    if ($seen -ne $expected.Count) { throw 'Package files are missing.' }
    foreach ($n in @('vcruntime140.dll', 'vcruntime140_1.dll')) {
        if (Test-Path -LiteralPath (Join-Path $app "_internal\$n")) { throw 'This build bundles its own runtime; expected the Windows copy.' }
    }
    return $seen
}

function Get-RuntimeProblem {
    foreach ($n in @('vcruntime140.dll', 'vcruntime140_1.dll')) {
        $p = Join-Path ([Environment]::SystemDirectory) $n
        if (-not (Test-Path -LiteralPath $p -PathType Leaf)) { return "$n is not installed" }
        $v = [Diagnostics.FileVersionInfo]::GetVersionInfo($p)
        $ver = [Version]::new($v.FileMajorPart, $v.FileMinorPart, $v.FileBuildPart, $v.FilePrivatePart)
        if ($ver -lt $MinRuntime) { return "$n is version $ver (need $MinRuntime or newer)" }
        $sig = Get-AuthenticodeSignature -LiteralPath $p
        if ($sig.Status -ne 'Valid' -or $null -eq $sig.SignerCertificate -or $sig.SignerCertificate.Subject -notmatch '(^|, )O=Microsoft Corporation(,|$)') { return "$n is not validly signed by Microsoft" }
    }
    return $null
}

function Install-Runtime {
    if ($SkipRuntimeInstall) { throw 'Microsoft Visual C++ runtime missing and installation was skipped.' }
    Say 'Centurion needs the Microsoft Visual C++ Redistributable (x64), free from Microsoft, no account needed.'
    if (-not (Confirm-Step "Download it from $RuntimeUrl and install it now?")) { throw 'The Microsoft runtime is required. Nothing was changed.' }
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
    $tmp = Join-Path ([IO.Path]::GetTempPath()) ('centurion-vc_redist-' + [Guid]::NewGuid().ToString('N') + '.exe')
    try {
        Invoke-WebRequest -Uri $RuntimeUrl -OutFile $tmp -UseBasicParsing
        $sig = Get-AuthenticodeSignature -LiteralPath $tmp
        if ($sig.Status -ne 'Valid' -or $null -eq $sig.SignerCertificate -or $sig.SignerCertificate.Subject -notmatch '(^|, )O=Microsoft Corporation(,|$)') { throw 'Downloaded installer is not validly signed by Microsoft. It was not run.' }
        Say 'Windows will ask for permission to install the Microsoft runtime.'
        $p = Start-Process -FilePath $tmp -ArgumentList '/install', '/passive', '/norestart' -Verb RunAs -Wait -PassThru
        if ($p.ExitCode -notin @(0, 1638, 3010)) { throw "Microsoft runtime installer failed (exit code $($p.ExitCode))." }
        if ($p.ExitCode -eq 3010) { Say 'Microsoft asks for a restart to finish. Centurion will try to continue now.' }
    } finally { Remove-Item -LiteralPath $tmp -Force -ErrorAction SilentlyContinue }
    $problem = Get-RuntimeProblem
    if ($problem) { throw "Microsoft runtime still not usable: $problem" }
}

function Confirm-Runtime { $problem = Get-RuntimeProblem; if ($problem) { Say "Runtime check: $problem."; Install-Runtime } }

function Invoke-Exe([string]$Exe, [string[]]$Arguments, [int]$TimeoutSeconds) {
    $p = Start-Process -FilePath $Exe -ArgumentList $Arguments -PassThru
    if (-not $p.WaitForExit($TimeoutSeconds * 1000)) { Stop-Process -Id $p.Id -Force; throw "$($Arguments[0]) timed out" }
    if ($p.ExitCode -ne 0) { throw "$($Arguments[0]) failed (exit code $($p.ExitCode))" }
}

function Test-Build([string]$Dir) {
    $exe = Join-Path $Dir 'app\PrivacyGuardian.exe'
    $modes = @('--smoke-test', '--dpapi-smoke-test')
    if (Test-Path -LiteralPath (Join-Path $Dir 'app\browser-edition.txt')) { $modes += '--browser-smoke-test' }
    foreach ($mode in $modes) { Say "  self-test $mode ..."; Invoke-Exe $exe @($mode) 900 }
    $json = Join-Path ([IO.Path]::GetTempPath()) ('centurion-ui-checks-' + [Guid]::NewGuid().ToString('N') + '.json')
    try {
        Say '  automated owner checks ...'
        Invoke-Exe $exe @('--owner-ui-checks', ('"' + $json + '"')) 900
        $ui = Get-Content -LiteralPath $json -Raw | ConvertFrom-Json
        if ($ui.format -cne 'PG-OWNER-UI-CHECKS-1' -or $ui.failed -ne 0 -or $ui.blocked -ne 0 -or $ui.network_attempts -ne 0 -or $ui.browser_opens -ne 0) { throw 'Automated owner checks did not all pass.' }
        Say "  owner checks: $($ui.passed) passed"
    } finally { Remove-Item -LiteralPath $json -Force -ErrorAction SilentlyContinue }
}

# Windows PowerShell stops at 260 characters a file (248 a folder), and the package holds long names. Folders made
# while unpacking therefore have short names, and a place that is still too deep is refused before anything changes.
function New-ShortName([string]$Prefix) { $Prefix + [Guid]::NewGuid().ToString('N').Substring(0, 8) }
function Assert-PathLength([string]$ZipPath, [string]$Folder) {
    $archive = [IO.Compression.ZipFile]::OpenRead($ZipPath)
    try { $names = @($archive.Entries | ForEach-Object { $_.FullName }) } finally { $archive.Dispose() }
    foreach ($n in $names) {
        if (($Folder.Length + 1 + $n.Length) -gt 259 -or ($Folder.Length + 1 + $n.LastIndexOf('/')) -gt 247) {
            throw "This folder is too deep for Windows: $OwRoot. Close Centurion, move the whole Centurion folder somewhere shorter, such as directly into Documents, and update from there."
        }
    }
}

function Assert-ZipEntries([string]$ZipPath, [string]$Id) {
    $archive = [IO.Compression.ZipFile]::OpenRead($ZipPath)
    try {
        $names = @{}
        $prefix = "Centurion/versions/$Id/"
        foreach ($e in $archive.Entries) {
            $n = $e.FullName
            if ($n -match '(^|/)\.\.(/|$)' -or $n.StartsWith('/') -or $n.Contains('\') -or $n.Contains(':')) { throw 'Unsafe name in release archive.' }
            if ($names.ContainsKey($n.ToLowerInvariant())) { throw 'Duplicate name in release archive.' }
            $names[$n.ToLowerInvariant()] = $true
            if ($n -ceq 'Centurion/' -or $n -ceq 'Centurion/versions/' -or $n.StartsWith($prefix)) { continue }
            if ($n.StartsWith('Centurion/') -and $RootFiles -ccontains $n.Substring('Centurion/'.Length)) { continue }
            throw "Unexpected entry in release archive: $n"
        }
    } finally { $archive.Dispose() }
}

function Get-LatestRelease {
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
    $headers = @{ 'Accept' = 'application/vnd.github+json'; 'User-Agent' = 'Centurion-updater' }
    $r = Invoke-RestMethod -Uri "https://api.github.com/repos/$Repo/releases/latest" -Headers $headers -UseBasicParsing
    if ($r.draft -or $r.prerelease -or [string]$r.tag_name -notmatch '^build-([0-9a-f]{12})$') { throw 'Latest release is not a Centurion build.' }
    $id = $Matches[1]
    $assets = @($r.assets | Where-Object { $_.name -ceq $AssetName })
    if ($assets.Count -ne 1) { throw 'Release is missing its Centurion ZIP.' }
    $a = $assets[0]
    if ([string]$a.digest -notmatch '^sha256:([0-9a-f]{64})$') { throw 'Release ZIP has no SHA-256 digest.' }
    $sha = $Matches[1]
    if ([string]$a.browser_download_url -cne "https://github.com/$Repo/releases/download/build-$id/$AssetName") { throw 'Unexpected release download address.' }
    return [pscustomobject]@{ Id = $id; Url = $a.browser_download_url; Size = [long]$a.size; Sha256 = $sha; Headers = $headers }
}

function Assert-RegularTree([string]$Directory) {
    if (Test-Reparse (Get-Item -LiteralPath $Directory -Force)) { throw 'Linked folder.' }
    foreach ($entry in Get-ChildItem -LiteralPath $Directory -Force) {
        if (Test-Reparse $entry) { throw 'Linked item.' }
        if ($entry.PSIsContainer) { Assert-RegularTree $entry.FullName }
    }
}

function Remove-RetiredVersion([string]$Id) {
    if ($Id -cnotmatch $IdPattern) { return }
    try {
        $active = Read-Id 'current.txt'
        $prior = Read-Id 'previous.txt'
        if (-not $active -or -not $prior -or $Id -in @($active, $prior)) { return }
        $dir = Join-Path $VersionsDir $Id
        if (-not (Test-Path -LiteralPath $dir -PathType Container)) { return }
        if ((Resolve-Path -LiteralPath $dir).Path -cne $dir) { throw 'Unexpected location.' }
        Assert-RegularTree $dir
        $entries = @(Get-ChildItem -LiteralPath $dir -Force)
        $tools = @(Get-ChildItem -LiteralPath (Join-Path $dir 'tools') -Force)
        if ($entries.Count -ne 3 -or $tools.Count -ne 1 -or $tools[0].PSIsContainer -or
            $tools[0].Name -cne 'overwatch.ps1') { throw 'Extra files.' }
        [void](Assert-Payload $dir (Read-Release $dir))
        if ((Read-Id 'current.txt') -cne $active -or (Read-Id 'previous.txt') -cne $prior) { return }
        Remove-Item -LiteralPath $dir -Recurse -Force
    } catch { Say "Automatic cleanup skipped or incomplete for $Id. Review the folder manually." }
}

function Show-RollbackStatus {
    try {
        $prev = Read-Id 'previous.txt'
        if (-not $prev) { Say 'Rollback unavailable. No previous build recorded.'; return }
        if ($prev -ceq (Read-Id 'current.txt')) { throw 'Duplicate pointer.' }
        $dir = Join-Path $VersionsDir $prev
        Assert-RegularTree $dir
        if (-not (Test-Path -LiteralPath (Join-Path $dir 'tools\overwatch.ps1') -PathType Leaf)) { throw 'Missing launcher.' }
        [void](Assert-Payload $dir (Read-Release $dir))
        Say "Rollback available. Build $prev passed payload verification."
    } catch { Say 'Rollback unavailable. The previous build could not be verified.' }
}

function Invoke-Update {
    try { $retired = Read-Id 'previous.txt' } catch { $retired = $null }
    $current = Read-Id 'current.txt'
    if ($LocalZip) {
        if (-not $LocalZipSha256) { throw 'LocalZipSha256 is required with LocalZip.' }
        $zipPath = (Resolve-Path -LiteralPath $LocalZip).Path
        $probe = [IO.Compression.ZipFile]::OpenRead($zipPath)
        try { $ids = @($probe.Entries | ForEach-Object { if ($_.FullName -match '^Centurion/versions/([0-9a-f]{12})/release\.json$') { $Matches[1] } }) } finally { $probe.Dispose() }
        if ($ids.Count -ne 1) { throw 'Local ZIP does not hold exactly one build.' }
        $id = $ids[0]; $download = $null
        if ((Get-Sha256 $zipPath) -cne $LocalZipSha256) { throw 'Local ZIP digest mismatch.' }
    } else {
        Say 'Checking GitHub for the latest Centurion release (no vault data is sent) ...'
        $latest = Get-LatestRelease
        $id = $latest.Id
    }
    if ($id -ceq $current -and -not $Reinstall) {
        $installed = Join-Path $VersionsDir $id
        try {
            [void](Assert-Payload $installed (Read-Release $installed))
            Say "Centurion is up to date (build $id)."
            Show-RollbackStatus
            return
        } catch {
            if (-not (Confirm-Step "Installed files failed verification. Repair build $id from the release?")) { throw 'Repair declined.' }
        }
    }
    if (-not $LocalZip) {
        if (-not $Confirmed -and -not (Confirm-Step "Download and install Centurion build $id (currently $current)?")) { Say 'No changes made.'; return }
        $download = Join-Path $VersionsDir ('.download-' + [Guid]::NewGuid().ToString('N') + '.zip')
    }
    $staging = Join-Path $VersionsDir (New-ShortName '.s-')
    try {
        if ($download) {
            Say "Downloading $AssetName ..."
            Invoke-WebRequest -Uri $latest.Url -OutFile $download -Headers $latest.Headers -UseBasicParsing
            if ((Get-Item -LiteralPath $download).Length -ne $latest.Size -or (Get-Sha256 $download) -cne $latest.Sha256) { throw 'Downloaded ZIP does not match the release digest.' }
            $zipPath = $download
        }
        Assert-ZipEntries $zipPath $id
        Assert-PathLength $zipPath $staging
        [IO.Compression.ZipFile]::ExtractToDirectory($zipPath, $staging)
        $newDir = Join-Path $staging "Centurion\versions\$id"
        $release = Read-Release $newDir
        $count = Assert-Payload $newDir $release
        Say "Verified build $id ($count files, commit $($release.source_commit))."
        Confirm-Runtime
        Say 'Running self-tests on fictional data before switching ...'
        Test-Build $newDir
        $target = Join-Path $VersionsDir $id
        Install-VerifiedDirectory $newDir $target
        foreach ($f in @('Start Centurion.cmd', 'Update Centurion.cmd', 'Roll back Centurion.cmd', 'README.txt')) {
            $src = Join-Path $staging "Centurion\$f"
            if (Test-Path -LiteralPath $src -PathType Leaf) { Copy-Item -LiteralPath $src -Destination (Join-Path $OwRoot $f) -Force }
        }
        Write-Id 'current.txt' $id
        Remove-RetiredVersion $retired
        Show-RollbackStatus
        Say "Updated to build $id. Close Centurion if it is open and start it again."
    } finally {
        if ($download) { Remove-Item -LiteralPath $download -Force -ErrorAction SilentlyContinue }
        if (Test-Path -LiteralPath $staging) { Remove-Item -LiteralPath $staging -Recurse -Force -ErrorAction SilentlyContinue }
    }
}

function Invoke-Rollback {
    $current = Read-Id 'current.txt'; $prev = Read-Id 'previous.txt'
    if (-not $prev -or -not (Test-Path -LiteralPath (Join-Path $VersionsDir $prev))) { throw 'There is no previous version to roll back to.' }
    $dir = Join-Path $VersionsDir $prev
    if ($prev -ceq $current) { throw 'Rollback points to the active build.' }
    Assert-RegularTree $dir
    if (-not (Test-Path -LiteralPath (Join-Path $dir 'tools\overwatch.ps1') -PathType Leaf)) { throw 'Missing previous launcher.' }
    [void](Assert-Payload $dir (Read-Release $dir))
    if (-not (Confirm-Step "Switch back from build $current to build ${prev}?")) { Say 'No changes made.'; return }
    Write-Id 'current.txt' $prev
    Say "Rolled back to build $prev. Start Centurion again."
}

# Gives the launch button the Centurion icon: a .cmd file cannot carry one, so shortcuts to Start Centurion.cmd
# do. The icon is read from the active app, so every Start refreshes it. Only Centurion's own shortcuts change,
# and the Desktop one is created once, so deleting it sticks.
function Update-Shortcuts([string]$Launcher, [string]$Icon, [string]$Folder, [string]$Desktop, [string]$Startup) {
    $shell = New-Object -ComObject WScript.Shell
    $inFolder = Join-Path $Folder 'Centurion.lnk'
    $first = -not (Test-Path -LiteralPath $inFolder)
    foreach ($place in @($Folder, $Desktop, $Startup)) {
        if (-not $place) { continue }
        $path = Join-Path $place 'Centurion.lnk'
        $exists = Test-Path -LiteralPath $path
        if ($exists -and (Test-Reparse (Get-Item -LiteralPath $path -Force))) { continue }
        if (-not $exists -and ($place -eq $Startup -or ($place -eq $Desktop -and -not $first))) { continue }
        $link = $shell.CreateShortcut($path)
        if ($exists -and $link.TargetPath -ine $Launcher) {
            # A shortcut left behind by a moved folder is repaired; anything else is someone's own.
            if ((Split-Path -Leaf $link.TargetPath) -ine 'Start Centurion.cmd' -or ($place -ne $Folder -and (Test-Path -LiteralPath $link.TargetPath))) { continue }
        }
        if ($place -ne $Startup) {
            $link.TargetPath = $Launcher
            $link.WorkingDirectory = Split-Path -Parent $Launcher
            $link.Description = 'Centurion'
        }
        $link.IconLocation = "$Icon,0"
        $link.Save()
    }
}

# Scheduled jobs. The task runs whichever build current.txt names, so updates need no re-registration.
$Jobs = @{
    'Backup' = @{ Task = 'PrivacyGuardian-ScheduledBackup'; Flags = @('--scheduled-backup-once'); Confirm = 'REGISTER'; DefaultAt = '14:15'
                  Warning = 'This writes an encrypted backup to the folder you chose in Maintenance > Scheduled backups, once a day. It needs the local review key. No network and no external actions.'
                  Description = 'Centurion: daily encrypted backup to the configured folder; no network, no external actions' }
    'Discovery' = @{ Task = 'PrivacyGuardian-ScheduledDiscovery'; Flags = @('--scheduled-discovery-once'); Confirm = 'REGISTER'; DefaultAt = '13:15'
                     Warning = 'Sends your enrolled name and broker domains to Brave Search (up to five due watches). Requires separate local review enrollment. Check your provider spending limit.'
                     Description = 'Centurion daily discovery for enrolled watches, notification only' }
    'AutoSend' = @{ Task = 'PrivacyGuardian-AutoSend'; Flags = @('--auto-send-once'); Confirm = 'REGISTER'
                    Warning = 'This SENDS REAL EMAILS from your saved Gmail: the removal requests you approved in Centurion, one by one or with Automate everything, up to the daily number you chose in the app (3 unless you changed it), each once. Pause external actions in the app to stop it at any time.'
                    Description = 'Centurion: daily send of owner-approved, single-use removal emails (Phase 1); pause external actions to stop' }
    'Inbox'    = @{ Task = 'PrivacyGuardian-InboxAuto'; Flags = @('--inbox-auto-once'); Confirm = 'REGISTER'; DefaultAt = '11:15'
                    Warning = 'This READS broker replies in your saved Gmail (read-only), records clear ones in the tracker and opens only reviewed confirmation links. Everything else is left for you. Pause external actions in the app to stop it at any time.'
                    Description = 'Centurion: daily read-only handling of broker replies (Phase 2); pause external actions to stop' }
    'Forms'    = @{ Task = 'PrivacyGuardian-AutoForms'; Flags = @('--auto-forms-once'); Confirm = 'REGISTER'; DefaultAt = '15:15'
                    Warning = 'This SENDS OPT-OUT FORMS with your details, up to the daily number you chose in the app (5 unless you changed it), only to sites where you saved a page as yours. A browser window opens while it works. It does nothing until you allow it in Automate everything. Pause external actions in the app to stop it at any time.'
                    Description = 'Centurion: daily sending of checked opt-out forms the owner allowed; never answers human checks; pause external actions to stop' }
    'Recheck'  = @{ Task = 'PrivacyGuardian-Recheck'; Flags = @('--recheck-once'); Confirm = 'REGISTER'; DefaultAt = '12:15'
                    Warning = 'This checks, once a month per listing unless you chose another pace in the app, whether broker pages you were removed from answer again (one status request each, at most 10 per day). It only notifies you. Pause external actions in the app to stop it at any time.'
                    Description = 'Centurion: monthly per-listing re-check after removal requests (Phase 4); notifies only; pause external actions to stop' }
}

# The jobs the app's Automate everything button turns on together.
$DailyJobs = @('AutoSend', 'Inbox', 'Recheck', 'Forms')

function Get-JobTime([string]$Name) {
    # Keep a time the owner chose earlier.
    $task = Get-ScheduledTask -TaskName $Jobs[$Name].Task -TaskPath '\' -ErrorAction SilentlyContinue
    if ($task) {
        try { return ([datetime](@($task.Triggers)[0].StartBoundary)).ToString('HH:mm') } catch { Say "Using the default time for $Name." }
    }
    if ($Jobs[$Name].ContainsKey('DefaultAt')) { return $Jobs[$Name]['DefaultAt'] }
    return '10:15'
}

function Get-SpacedTime([string]$Name) {
    # A chosen start time is for the first daily job. The others follow 30 minutes apart.
    return ([datetime]::ParseExact($At, 'HH:mm', [Globalization.CultureInfo]::InvariantCulture)).AddMinutes(30 * [array]::IndexOf($DailyJobs, $Name)).ToString('HH:mm', [Globalization.CultureInfo]::InvariantCulture)
}

function Set-JobTimes {
    # Changes only the time of jobs that are already registered, and keeps a disabled one disabled.
    foreach ($name in $DailyJobs) {
        $task = Get-ScheduledTask -TaskName $Jobs[$name].Task -TaskPath '\' -ErrorAction SilentlyContinue
        if (-not $task) { continue }
        $time = if ($script:AtGiven) { Get-SpacedTime $name } elseif ($Jobs[$name].ContainsKey('DefaultAt')) { $Jobs[$name]['DefaultAt'] } else { '10:15' }
        Set-ScheduledTask -TaskName $Jobs[$name].Task -TaskPath '\' -Trigger (New-ScheduledTaskTrigger -Daily -At $time) | Out-Null
        Say "$($Jobs[$name].Task) now runs daily at $time."
    }
}

function Invoke-Schedule {
    if (-not $Job) { throw 'Choose a job.' }
    if ($Job -eq 'Times') { Set-JobTimes; return }
    if ($Job -eq 'Daily') {
        foreach ($name in $DailyJobs) { Say $Jobs[$name].Warning }
        if (-not $Yes -and -not $Confirmed -and (Read-Host 'Type REGISTER to turn on these daily runs') -cne 'REGISTER') { Say 'Not registered.'; return }
        foreach ($name in $DailyJobs) { Register-DailyJob $name $(if ($script:AtGiven) { Get-SpacedTime $name } else { Get-JobTime $name }) }
        return
    }
    $j = $Jobs[$Job]
    if (-not $script:AtGiven -and $j.ContainsKey('DefaultAt')) { $At = $j['DefaultAt'] }
    Say $j.Warning
    if (-not $Yes -and -not $Confirmed -and (Read-Host "Type $($j.Confirm) to turn on the daily run at $At") -cne $j.Confirm) { Say 'Not registered.'; return }
    Register-DailyJob $Job $At
}

function Register-DailyJob([string]$Name, [string]$Time) {
    $j = $Jobs[$Name]
    $root = $OwRoot.Replace("'", "''")
    $command = "`$c=(Get-Content -LiteralPath '$root\current.txt' -Raw).Trim(); if (`$c -notmatch '^[0-9a-f]{12}$') { exit 1 }; & ('$root\versions\'+`$c+'\tools\overwatch.ps1') -Action Task -Job $Name; exit `$LASTEXITCODE"
    $shell = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
    $action = New-ScheduledTaskAction -Execute $shell -Argument ('-NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -Command "' + $command + '"') -WorkingDirectory $OwRoot
    $user = [Security.Principal.WindowsIdentity]::GetCurrent().Name
    $trigger = New-ScheduledTaskTrigger -Daily -At $Time
    $principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
    $settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 15) -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
    Register-ScheduledTask -TaskName $j.Task -Action $action -Trigger @($trigger) -Principal $principal -Settings $settings -Description $j.Description -Force | Out-Null
    Say "Turned on: $($j.Task) runs daily at $Time while you are signed in. Turn it off with the same window's Unschedule action or Task Scheduler."
}

# Jobs registered before January 2, 2027 kept the Windows default, which skips them while a laptop is on battery.
# Every Start corrects this folder's own jobs and leaves their time, account and everything else as they are.
function Repair-JobPower {
    $mine = $OwRoot.Replace("'", "''") + '\'
    foreach ($task in @(Get-ScheduledTask -TaskPath '\' -ErrorAction SilentlyContinue | Where-Object { $_.TaskName -like 'PrivacyGuardian-*' })) {
        $arguments = [string]$task.Actions[0].Arguments
        if ($arguments -notmatch '-Action Task -Job ' -or $arguments.IndexOf($mine, [StringComparison]::OrdinalIgnoreCase) -lt 0) { continue }
        if (-not $task.Settings.DisallowStartIfOnBatteries -and -not $task.Settings.StopIfGoingOnBatteries) { continue }
        $task.Settings.DisallowStartIfOnBatteries = $false
        $task.Settings.StopIfGoingOnBatteries = $false
        Set-ScheduledTask -TaskName $task.TaskName -TaskPath '\' -Settings $task.Settings | Out-Null
    }
}

function Invoke-Unschedule {
    if (-not $Job -or $Job -in 'Daily', 'Times') { throw 'Choose one job.' }
    $name = $Jobs[$Job].Task
    if (Get-ScheduledTask -TaskName $name -TaskPath '\' -ErrorAction SilentlyContinue) { Unregister-ScheduledTask -TaskName $name -TaskPath '\' -Confirm:$false; Say "Turned off $name." }
    else { Say "$name was not registered." }
}

function Invoke-Task {
    if (-not $Job -or $Job -in 'Daily', 'Times') { throw 'Choose one job.' }
    if ((Read-Id 'current.txt') -cne (Split-Path -Leaf $VersionDir)) { throw 'Scheduled run is not using the active build.' }
    $r = Read-Release $VersionDir
    [void](Assert-Payload $VersionDir $r)
    $problem = Get-RuntimeProblem
    if ($problem) { throw "Runtime check: $problem" }
    $exe = Join-Path $VersionDir 'app\PrivacyGuardian.exe'
    $p = Start-Process -FilePath $exe -ArgumentList $Jobs[$Job].Flags -WorkingDirectory (Join-Path $VersionDir 'app') -PassThru
    if (-not $p.WaitForExit(14 * 60 * 1000)) { Stop-Process -Id $p.Id -Force; throw 'Scheduled run timed out.' }
    if ($p.ExitCode -ne 0) { throw "Scheduled run failed (exit code $($p.ExitCode))." }
}

$InstallDir = Join-Path $env:LOCALAPPDATA 'Programs\Centurion'
$UninstallKey = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\Centurion'

function Get-CenturionTasks { @(Get-ScheduledTask -TaskPath '\' -ErrorAction SilentlyContinue | Where-Object { $_.TaskName -like 'PrivacyGuardian-*' }) }

function Wait-AppClosed {
    for ($i = 0; $i -lt 60; $i++) {
        if (-not (Get-Process -Name 'PrivacyGuardian' -ErrorAction SilentlyContinue)) { return }
        if ($i -eq 2) { Say 'Waiting for Centurion to close (it may be in the tray) ...' }
        Start-Sleep -Seconds 2
    }
    throw 'Centurion is still running. Close it, then run this again.'
}

function Copy-Build([string]$Id) {
    if (Test-Path -LiteralPath $InstallDir) { throw "$InstallDir already exists but is not a working installation. Rename it and try again." }
    $parent = Split-Path -Parent $InstallDir
    [void][IO.Directory]::CreateDirectory($parent)
    $staging = Join-Path $parent (New-ShortName '.centurion-')
    try {
        [void][IO.Directory]::CreateDirectory((Join-Path $staging 'versions'))
        Copy-Item -LiteralPath $VersionDir -Destination (Join-Path $staging "versions\$Id") -Recurse
        foreach ($f in $RootFiles) {
            $src = Join-Path $OwRoot $f
            if (Test-Path -LiteralPath $src -PathType Leaf) { Copy-Item -LiteralPath $src -Destination (Join-Path $staging $f) }
        }
        $copy = Join-Path $staging "versions\$Id"
        [void](Assert-Payload $copy (Read-Release $copy))
        [IO.Directory]::Move($staging, $InstallDir)
    } finally {
        if (Test-Path -LiteralPath $staging) { Remove-Item -LiteralPath $staging -Recurse -Force -ErrorAction SilentlyContinue }
    }
}

# Scheduled jobs from any other Centurion folder now name the installed one, so none is left running a build that
# looks at the old data folder. Times are unchanged. One job that cannot be changed does not stop the install.
function Move-Tasks([bool]$DataMoved) {
    $new = $InstallDir.Replace("'", "''") + '\'
    foreach ($task in Get-CenturionTasks) {
        try {
            $a = $task.Actions[0]
            $arguments = [string]$a.Arguments
            if ($arguments -match "-LiteralPath '((?:[^']|'')+\\)current\.txt'" -and $arguments -match '-Action Task -Job ') {
                $old = [regex]::Match($arguments, "-LiteralPath '((?:[^']|'')+\\)current\.txt'").Groups[1].Value
                if ($old -ieq $new) { continue }
                $arguments = $arguments -ireplace [regex]::Escape($old), $new.Replace('$', '$$')
                $action = New-ScheduledTaskAction -Execute $a.Execute -Argument $arguments -WorkingDirectory $InstallDir
                Set-ScheduledTask -TaskName $task.TaskName -TaskPath '\' -Action $action | Out-Null
                Say "Updated the scheduled job $($task.TaskName)."
            } elseif ($DataMoved -and (Split-Path -Leaf $a.Execute) -ieq 'PrivacyGuardian.exe') {
                # An older app started directly by a job does not know about a moved data folder. Say so; change nothing.
                Say "The scheduled job $($task.TaskName) starts an older copy of the app and still looks at the old data folder. Delete it in Task Scheduler."
            }
        } catch {
            Say "Could not update the scheduled job $($task.TaskName): $($_.Exception.Message)"
            Say 'Turn it off and on again in Centurion, under Emails or setup, so it runs the installed copy.'
        }
    }
}

function Register-Installed {
    $launcher = Join-Path $InstallDir 'Start Centurion.cmd'
    $id = (Get-Content -LiteralPath (Join-Path $InstallDir 'current.txt') -Raw).Trim()
    $icon = Join-Path $InstallDir "versions\$id\app\PrivacyGuardian.exe"
    $shell = New-Object -ComObject WScript.Shell
    foreach ($place in @([Environment]::GetFolderPath('Programs'), [Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('Startup'))) {
        if (-not $place) { continue }
        $path = Join-Path $place 'Centurion.lnk'
        $exists = Test-Path -LiteralPath $path
        # Sign-in start stays as the user chose it; only an existing Centurion one is pointed at the new place.
        if (-not $exists -and $place -eq [Environment]::GetFolderPath('Startup')) { continue }
        $link = $shell.CreateShortcut($path)
        if ($exists -and (Split-Path -Leaf $link.TargetPath) -ine 'Start Centurion.cmd') { continue }
        $link.TargetPath = $launcher
        $link.WorkingDirectory = $InstallDir
        if (-not $exists) { $link.Description = 'Centurion' }
        $link.IconLocation = "$icon,0"
        $link.Save()
    }
    $root = $InstallDir.Replace("'", "''")
    $command = "`$c=(Get-Content -LiteralPath '$root\current.txt' -Raw).Trim(); if (`$c -notmatch '^[0-9a-f]{12}$') { exit 1 }; & ('$root\versions\'+`$c+'\tools\overwatch.ps1') -Action Uninstall -PauseAtEnd"
    $uninstall = '"' + (Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe') + '" -NoProfile -ExecutionPolicy Bypass -Command "' + $command + '"'
    [void](New-Item -Path $UninstallKey -Force)
    foreach ($pair in @{ DisplayName = 'Centurion'; DisplayIcon = $icon; InstallLocation = $InstallDir; UninstallString = $uninstall; Publisher = 'Aggressivepillow' }.GetEnumerator()) {
        New-ItemProperty -Path $UninstallKey -Name $pair.Key -Value $pair.Value -PropertyType String -Force | Out-Null
    }
    foreach ($name in @('NoModify', 'NoRepair')) { New-ItemProperty -Path $UninstallKey -Name $name -Value 1 -PropertyType DWord -Force | Out-Null }
}

# The Start menu shortcut and Installed apps entry take their icon from a version folder, which a later update
# removes. Every Start of the installed copy points them at the active build.
function Update-InstalledIcon([string]$Icon, [string]$Programs, [string]$Key) {
    $path = Join-Path $Programs 'Centurion.lnk'
    if ((Test-Path -LiteralPath $path) -and -not (Test-Reparse (Get-Item -LiteralPath $path -Force))) {
        $link = (New-Object -ComObject WScript.Shell).CreateShortcut($path)
        if ((Split-Path -Leaf $link.TargetPath) -ieq 'Start Centurion.cmd') { $link.IconLocation = "$Icon,0"; $link.Save() }
    }
    if (Test-Path -LiteralPath $Key) { Set-ItemProperty -Path $Key -Name DisplayIcon -Value $Icon }
}

function Invoke-Install {
    $id = Read-Id 'current.txt'
    if ($id -cne (Split-Path -Leaf $VersionDir)) { throw 'Install from the active build.' }
    [void](Assert-Payload $VersionDir (Read-Release $VersionDir))
    if (-not $Confirmed -and -not (Confirm-Step "Install Centurion for your Windows account in ${InstallDir}?")) { Say 'No changes made.'; return }
    Confirm-Runtime
    Wait-AppClosed
    $installed = Join-Path $InstallDir 'current.txt'
    if (-not (Test-Path -LiteralPath $installed -PathType Leaf)) { Copy-Build $id; Say "Installed build $id." }
    elseif ($OwRoot -ine $InstallDir) { Say 'Centurion is already installed, and its build is kept. Refreshing its shortcuts and jobs; use Check for updates there for a newer build.' }
    Register-Installed
    $moved = $false
    if (-not $KeepData) {
        $active = (Get-Content -LiteralPath $installed -Raw).Trim()
        if ($active -cnotmatch $IdPattern) { throw 'current.txt is damaged.' }
        $exe = Join-Path $InstallDir "versions\$active\app\PrivacyGuardian.exe"
        $out = Join-Path ([IO.Path]::GetTempPath()) ('centurion-move-' + [Guid]::NewGuid().ToString('N') + '.json')
        try {
            Say 'Copying your data to Documents and checking the copy ...'
            $p = Start-Process -FilePath $exe -ArgumentList '--move-data', ('"' + $out + '"') -PassThru -Wait
            if (-not (Test-Path -LiteralPath $out)) { throw "The data move did not report a result (exit code $($p.ExitCode)). Your data was not moved." }
            $r = Get-Content -LiteralPath $out -Raw -Encoding UTF8 | ConvertFrom-Json
        } finally { Remove-Item -LiteralPath $out -Force -ErrorAction SilentlyContinue }
        switch ($r.status) {
            'moved' {
                $moved = $true
                Say "Your data is now in $($r.data)."
                Say "The old folder is kept, unused, at $($r.old). Delete it once you have checked that everything is there."
                if (@($r.dropped).Count) { Say "Turn these on again in Centurion (they could not be carried over): $(@($r.dropped) -join ', ')." }
            }
            'already' { Say "Your data is in $($r.data)." }
            'synced' { Say "Your Documents folder is synced by OneDrive, so your data stays in $($r.data) and is not uploaded." }
            default { Say "Your data was not moved and is where it was: $($r.error)" }
        }
    }
    Move-Tasks $moved
    Say ''
    Say 'Centurion is installed. Open it from the Start menu or the Desktop shortcut.'
    # Started from the app, which closed itself to be installed: open the installed copy again.
    if ($Confirmed -and $PauseAtEnd) { $script:OpenAfter = Join-Path $InstallDir 'Start Centurion.cmd' }
    if ($OwRoot -ine $InstallDir) { Say "You can delete the folder you ran it from: $OwRoot" }
}

function Invoke-Uninstall {
    if ($OwRoot -ine $InstallDir) { throw 'This copy is not the installed one.' }
    if (-not (Confirm-Step 'Uninstall Centurion? Your data folder is kept.')) { Say 'No changes made.'; return }
    Wait-AppClosed
    Set-Location -LiteralPath $env:SystemRoot
    $mine = $InstallDir.Replace("'", "''") + '\'
    foreach ($task in Get-CenturionTasks) {
        if (([string]$task.Actions[0].Arguments).IndexOf($mine, [StringComparison]::OrdinalIgnoreCase) -ge 0) {
            Unregister-ScheduledTask -TaskName $task.TaskName -TaskPath '\' -Confirm:$false
            Say "Turned off $($task.TaskName)."
        }
    }
    $shell = New-Object -ComObject WScript.Shell
    foreach ($place in @([Environment]::GetFolderPath('Programs'), [Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('Startup'))) {
        if (-not $place) { continue }
        $path = Join-Path $place 'Centurion.lnk'
        if ((Test-Path -LiteralPath $path) -and $shell.CreateShortcut($path).TargetPath.StartsWith($InstallDir + '\', [StringComparison]::OrdinalIgnoreCase)) { Remove-Item -LiteralPath $path }
    }
    Assert-RegularTree $InstallDir
    Remove-Item -LiteralPath $InstallDir -Recurse -Force
    if (Test-Path -LiteralPath $UninstallKey) { Remove-Item -LiteralPath $UninstallKey -Force }
    Say 'Centurion is uninstalled. Your data folder was not touched.'
}

$script:UpdateLock = $null
$script:OpenAfter = $null
function Exit-Centurion([int]$Code) {
    if ($script:UpdateLock) { $script:UpdateLock.Dispose() }
    if ($PauseAtEnd -and $Confirmed -and $Code -eq 0 -and $Action -eq 'Schedule') { Start-Sleep -Seconds 8 }
    elseif ($PauseAtEnd) { [void](Read-Host 'Press Enter to close this window') }
    if ($script:OpenAfter -and $Code -eq 0) { Start-Process -FilePath $script:OpenAfter }
    exit $Code
}

try {
    if ($Action -in @('Update','Rollback')) {
        $lockPath = Join-Path $OwRoot '.centurion-update.lock'
        if ((Test-Path -LiteralPath $lockPath) -and (Test-Reparse (Get-Item -LiteralPath $lockPath -Force))) { throw 'Linked update lock refused.' }
        $script:UpdateLock = [IO.File]::Open($lockPath, 'OpenOrCreate', 'ReadWrite', 'None')
    }
    switch ($Action) {
        'Check' {
            $r = Read-Release $VersionDir
            $n = Assert-Payload $VersionDir $r
            $problem = Get-RuntimeProblem
            Say "Build $($r.id): $n files verified. Runtime: $(if ($problem) { $problem } else { 'Microsoft runtime OK' })."
            Show-RollbackStatus
            if ($problem) { Exit-Centurion 1 }
        }
        'Start' {
            $r = Read-Release $VersionDir
            [void](Assert-Payload $VersionDir $r)
            Confirm-Runtime
            $exe = Join-Path $VersionDir 'app\PrivacyGuardian.exe'
            Start-Process -FilePath $exe -WorkingDirectory (Join-Path $VersionDir 'app')
            try { Update-Shortcuts (Join-Path $OwRoot 'Start Centurion.cmd') $exe $OwRoot ([Environment]::GetFolderPath('Desktop')) ([Environment]::GetFolderPath('Startup')) }
            catch { Say "Shortcut icon not updated: $($_.Exception.Message)" }
            try { Repair-JobPower } catch { Say "Daily jobs not checked: $($_.Exception.Message)" }
            if ($OwRoot -ieq $InstallDir) {
                try { Update-InstalledIcon $exe ([Environment]::GetFolderPath('Programs')) $UninstallKey }
                catch { Say "Start menu icon not updated: $($_.Exception.Message)" }
            }
        }
        'Update' { Invoke-Update }
        'Rollback' { Invoke-Rollback }
        'Schedule' { Invoke-Schedule }
        'Unschedule' { Invoke-Unschedule }
        'Task' { Invoke-Task }
        'Install' { Invoke-Install }
        'Uninstall' { Invoke-Uninstall }
    }
    Exit-Centurion 0
} catch {
    Write-Host ''
    Write-Host "Centurion stopped: $($_.Exception.Message)" -ForegroundColor Red
    Write-Host 'Nothing in your vault was changed.'
    Exit-Centurion 1
}
