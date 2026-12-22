<#
Owner-run synthetic acceptance for a Centurion portable Windows build.

Verifies the downloaded ZIP and every extracted file against pinned digests, runs the
packaged synthetic smoke tests and the automated owner checks (Q01-Q10, E01-E11, L01-L04,
on builds that include them), and rehearses the locked-review scheduled task against a
brand-new fictional root. Writes a results file containing only check IDs, pass/fail/skip
and non-sensitive notes. It never reads or writes the default vault, never uses real
data, makes no network request and removes only the directory and task it created.
Run from a trusted checkout of the reviewed source so the scripts themselves are trusted.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Zip,
    [Parameter(Mandatory)][ValidatePattern('^[0-9a-f]{64}$')][string]$ExpectedZipSha256,
    [Parameter(Mandatory)][ValidatePattern('^[0-9a-f]{64}$')][string]$ExpectedManifestSha256,
    [Parameter(Mandatory)][ValidatePattern('^[0-9a-f]{40}$')][string]$ExpectedCommit,
    [switch]$SkipScheduler,
    [switch]$KeepFiles
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
Add-Type -AssemblyName System.IO.Compression.FileSystem

$results = New-Object System.Collections.Generic.List[object]
function Add-Result([string]$Id, [string]$Status, [string]$Note) {
    $results.Add([ordered]@{ id = $Id; status = $Status; note = $Note })
    Write-Host ('{0,-6} {1,-8} {2}' -f $Id, $Status.ToUpper(), $Note)
}
function Get-Sha256([string]$Path) { (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant() }
function Test-Reparse([System.IO.FileSystemInfo]$Item) { ($Item.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0 }

function Assert-Payload([string]$Dest) {
    $manifestPath = Join-Path $Dest 'package-manifest.json'
    if ((Get-Sha256 $manifestPath) -cne $ExpectedManifestSha256) { throw 'Manifest digest mismatch' }
    $manifest = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
    if ($manifest.format -cne 'PG-PACKAGE-1' -or $manifest.source_commit -cne $ExpectedCommit) { throw 'Manifest format or commit mismatch' }
    $expected = @{}
    foreach ($p in $manifest.files.PSObject.Properties) { $expected[$p.Name] = $p.Value }
    $rootFull = (Resolve-Path -LiteralPath $Dest).Path.TrimEnd('\')
    $seen = @{}
    foreach ($dir in Get-ChildItem -LiteralPath $Dest -Recurse -Force -Directory) { if (Test-Reparse $dir) { throw 'Linked directory in package' } }
    foreach ($file in Get-ChildItem -LiteralPath $Dest -Recurse -Force -File) {
        if (Test-Reparse $file) { throw 'Linked file in package' }
        $rel = $file.FullName.Substring($rootFull.Length + 1).Replace('\', '/')
        if ($rel -ceq 'package-manifest.json') { continue }
        if (-not $expected.ContainsKey($rel)) { throw "Unexpected file: $rel" }
        $entry = $expected[$rel]
        if ($file.Length -ne $entry.bytes -or (Get-Sha256 $file.FullName) -cne $entry.sha256) { throw "Modified file: $rel" }
        $seen[$rel] = $true
    }
    if ($seen.Count -ne $expected.Count) { throw 'Missing package files' }
    return $seen.Count
}

function Invoke-Smoke([string]$Exe, [string]$Mode, [int]$TimeoutSeconds) {
    $p = Start-Process -FilePath $Exe -ArgumentList $Mode -PassThru
    if (-not $p.WaitForExit($TimeoutSeconds * 1000)) {
        Stop-Process -Id $p.Id -Force
        throw "$Mode timed out"
    }
    if ($p.ExitCode -ne 0) { throw "$Mode exit code $($p.ExitCode)" }
}

$session = Join-Path $HOME ('PG-acceptance-' + [Guid]::NewGuid().ToString('N'))
$dest = Join-Path $session 'app'
$fixtureRoot = Join-Path $session 'PG-test-review'
$taskName = 'PrivacyGuardian-SyntheticAcceptance'
$registered = $false
$failed = $false
$uiPassed = $false
try {
    if (Test-Path -LiteralPath $session) { throw 'Session directory already exists' }
    [void](New-Item -ItemType Directory -Path $session)

    # A01: archive identity, safe entry names, exact manifest, every file hash.
    try {
        $zipPath = (Resolve-Path -LiteralPath $Zip).Path
        if ((Get-Sha256 $zipPath) -cne $ExpectedZipSha256) { throw 'Archive digest mismatch' }
        $archive = [System.IO.Compression.ZipFile]::OpenRead($zipPath)
        try {
            $names = @{}
            foreach ($e in $archive.Entries) {
                $n = $e.FullName
                if ($n -match '(^|/)\.\.(/|$)' -or $n.StartsWith('/') -or $n.Contains('\') -or $n.Contains(':')) { throw 'Unsafe archive entry name' }
                if ($names.ContainsKey($n.ToLowerInvariant())) { throw 'Duplicate archive entry name' }
                $names[$n.ToLowerInvariant()] = $true
            }
        } finally { $archive.Dispose() }
        [System.IO.Compression.ZipFile]::ExtractToDirectory($zipPath, $dest)
        $count = Assert-Payload $dest
        Add-Result 'A01' 'pass' "ZIP, manifest, commit and $count payload files verified"
    } catch { Add-Result 'A01' 'fail' $_.Exception.Message; $failed = $true; throw }

    $exe = Join-Path $dest 'PrivacyGuardian.exe'

    # Packaged synthetic smoke tests use their own temporary fictional vaults and real Tk callbacks.
    foreach ($smoke in @(@('S01', '--smoke-test'), @('S02', '--dpapi-smoke-test'))) {
        try { Invoke-Smoke $exe $smoke[1] 900; Add-Result $smoke[0] 'pass' "$($smoke[1]) exited 0" }
        catch { Add-Result $smoke[0] 'fail' $_.Exception.Message; $failed = $true }
    }

    # S03: automated owner checks Q01-Q10, E01-E11 and L01-L04 inside the packaged app, on its own
    # temporary fictional vault with network and browser use refused. Builds older than this
    # option reject the argument (exit code 2) and are recorded as skipped, not failed.
    $uiResults = Join-Path $session 'owner-ui-checks.json'
    try {
        $p = Start-Process -FilePath $exe -ArgumentList @('--owner-ui-checks', ('"' + $uiResults + '"')) -PassThru
        if (-not $p.WaitForExit(900 * 1000)) { Stop-Process -Id $p.Id -Force; throw '--owner-ui-checks timed out' }
        if ($p.ExitCode -eq 2 -and -not (Test-Path -LiteralPath $uiResults)) {
            Add-Result 'S03' 'skipped' 'This build predates automated owner checks; do Q01-Q10, E01-E11 and L01-L04 by hand'
        } else {
            if (-not (Test-Path -LiteralPath $uiResults)) { throw "No results written (exit code $($p.ExitCode))" }
            $ui = Get-Content -LiteralPath $uiResults -Raw | ConvertFrom-Json
            if ($ui.format -cne 'PG-OWNER-UI-CHECKS-1') { throw 'Unexpected owner check results format' }
            foreach ($c in $ui.checks) {
                if ($c.id -notmatch '^[QEL]\d{2}$' -or $c.status -notin @('pass', 'fail', 'blocked')) { throw 'Malformed owner check result' }
                Add-Result $c.id $c.status ([string]$c.note)
            }
            $uiPassed = ($p.ExitCode -eq 0 -and $ui.failed -eq 0 -and $ui.blocked -eq 0 -and $ui.network_attempts -eq 0 -and $ui.browser_opens -eq 0)
            Add-Result 'S03' $(if ($uiPassed) { 'pass' } else { 'fail' }) ("$($ui.passed) passed, $($ui.failed) failed, $($ui.blocked) blocked; network attempts $($ui.network_attempts), browser opens $($ui.browser_opens)")
            if (-not $uiPassed) { $failed = $true }
        }
    } catch { Add-Result 'S03' 'fail' $_.Exception.Message; $failed = $true }

    if ($SkipScheduler) {
        Add-Result 'A08' 'skipped' 'Scheduler rehearsal skipped by request'
    } else {
        try {
            if (Get-ScheduledTask -TaskName $taskName -TaskPath '\' -ErrorAction SilentlyContinue) { throw 'Rehearsal task already exists; remove it manually first' }
            $create = Start-Process -FilePath $exe -ArgumentList @('--create-synthetic-review-fixture', '--root', ('"' + $fixtureRoot + '"')) -PassThru -Wait
            if ($create.ExitCode -ne 0) { throw 'Synthetic fixture creation failed' }
            $ledgers = @((Join-Path $fixtureRoot 'operations.db'), (Join-Path $fixtureRoot 'delivery.db'))
            $before = @(Get-FileHash -LiteralPath $ledgers -Algorithm SHA256 | ForEach-Object Hash)
            $registered = $true
            & (Join-Path $PSScriptRoot '..\deploy\windows\register-review.ps1') -Executable $exe -TaskName $taskName -Root $fixtureRoot | Out-Null
            $task = Get-ScheduledTask -TaskName $taskName -TaskPath '\'
            $wantArgs = '--review-once --root "' + $fixtureRoot + '"'
            if (@($task.Actions).Count -ne 1 -or $task.Actions[0].Execute -ine $exe -or $task.Actions[0].Arguments -cne $wantArgs -or $task.Principal.LogonType.ToString() -ne 'Interactive' -or $task.Principal.RunLevel.ToString() -ne 'Limited' -or @($task.Triggers).Count -ne 2) { throw 'Unexpected task configuration' }
            $statusPath = Join-Path $fixtureRoot 'review-status.json'
            $previous = [DateTimeOffset]::MinValue
            foreach ($run in 1..2) {
                Start-ScheduledTask -TaskName $taskName -TaskPath '\'
                $deadline = (Get-Date).AddSeconds(60)
                $fresh = $null
                do {
                    Start-Sleep -Milliseconds 700
                    if ((Get-ScheduledTask -TaskName $taskName -TaskPath '\').State -ne 'Running' -and (Test-Path -LiteralPath $statusPath)) {
                        $data = Get-Content -LiteralPath $statusPath -Raw | ConvertFrom-Json
                        $when = [DateTimeOffset]$data.checked_at
                        if ($when -gt $previous) {
                            # Read the exit code only after the task has stopped. Read earlier, it can still say "running".
                            $info = Get-ScheduledTaskInfo -TaskName $taskName -TaskPath '\'
                            $fresh = $data; $previous = $when; break
                        }
                    }
                } while ((Get-Date) -lt $deadline)
                if ($null -eq $fresh) { throw "Run $run produced no fresh snapshot" }
                if ($info.LastTaskResult -ne 0 -or $fresh.format -cne 'PG-LOCKED-MONITOR-1' -or $fresh.status -cne 'ok' -or $fresh.total -ne 2 -or $fresh.external_actions_paused -ne $true -or $fresh.authorization_checked -ne $false) { throw "Run $run returned an unexpected result (exit $($info.LastTaskResult), status $($fresh.status), total $($fresh.total))" }
            }
            $after = @(Get-FileHash -LiteralPath $ledgers -Algorithm SHA256 | ForEach-Object Hash)
            if (($before -join ',') -cne ($after -join ',') -or (Test-Path -LiteralPath (Join-Path $fixtureRoot 'identity.vault'))) { throw 'Review changed ledgers or created identity storage' }
            $global:LASTEXITCODE = 0
            $observations = Join-Path $session 'observations.jsonl'
            & (Join-Path $PSScriptRoot 'check-scheduled-review.ps1') -TaskName $taskName -Root $fixtureRoot -ObservationLog $observations | Out-Null
            if ($LASTEXITCODE -ne 0) { throw 'Scheduled review check reported failures' }
            Add-Result 'A08' 'pass' 'Task registered with expected principal/args; two manual runs gave fresh local-only snapshots; ledgers unchanged; read-only scheduler check passed'
        } catch { Add-Result 'A08' 'fail' $_.Exception.Message; $failed = $true }
    }

    try { [void](Assert-Payload $dest); Add-Result 'A01b' 'pass' 'Payload unchanged after smoke and scheduler runs' }
    catch { Add-Result 'A01b' 'fail' $_.Exception.Message; $failed = $true }
} catch {
    if (-not $failed) { Add-Result 'ERR' 'fail' $_.Exception.Message }
    $failed = $true
} finally {
    # Remove only the task and directory created by this run.
    if ($registered -and (Get-ScheduledTask -TaskName $taskName -TaskPath '\' -ErrorAction SilentlyContinue)) {
        Stop-ScheduledTask -TaskName $taskName -TaskPath '\' -ErrorAction SilentlyContinue
        Unregister-ScheduledTask -TaskName $taskName -TaskPath '\' -Confirm:$false
    }
    $taskGone = -not (Get-ScheduledTask -TaskName $taskName -TaskPath '\' -ErrorAction SilentlyContinue)
    Add-Result 'A12' $(if ($taskGone) { 'pass' } else { 'fail' }) $(if ($taskGone) { 'Rehearsal task not present' } else { 'Rehearsal task still present; remove it manually' })
    if (-not $taskGone) { $failed = $true }
    $resultsPath = Join-Path $HOME ('PG-acceptance-results-' + (Get-Date -Format 'yyyyMMddTHHmmss') + '.json')
    [ordered]@{
        format = 'PG-OWNER-ACCEPTANCE-1'
        source_commit = $ExpectedCommit
        synthetic_only = $true
        checks = $results
        manual_remaining = $(if ($uiPassed) { @('Look at the app once (appearance cannot be automated)', 'A09 hourly/logon/reboot task timing', 'A10 installer lifecycle') } else { @('Q01-Q10 visual and interactive checks', 'E01-E11 profile editor checks', 'L01-L04 research leads and letter law checks', 'A09 hourly/logon/reboot task timing', 'A10 installer lifecycle') })
    } | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $resultsPath -Encoding UTF8
    Write-Host "Results written to $resultsPath"
    if (-not $KeepFiles -and (Test-Path -LiteralPath $session)) { Remove-Item -LiteralPath $session -Recurse -Force }
    elseif (Test-Path -LiteralPath $session) { Write-Host "Kept $session" }
}
if ($failed) { exit 1 }
exit 0
