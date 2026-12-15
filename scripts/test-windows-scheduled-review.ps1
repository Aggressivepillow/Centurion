# CI-only integration test of the production locked-review task registration.
[CmdletBinding()]
param([Parameter(Mandatory)][string]$Executable)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
if ($env:GITHUB_ACTIONS -ne 'true' -or $env:RUNNER_OS -ne 'Windows') { throw 'Disposable Windows CI only' }
$exe = (Resolve-Path -LiteralPath $Executable).Path
$root = Join-Path $HOME '.privacy-guardian'
$name = 'PrivacyGuardian-LocalReview'
if ((Test-Path -LiteralPath $root) -or (Get-ScheduledTask -TaskName $name -TaskPath '\' -ErrorAction SilentlyContinue)) { throw 'Expected fresh disposable runner state' }
$created = $false
$registrationAttempted = $false
# PowerShell may deserialize an ISO timestamp into DateTime rather than a string.
# Compare the UTC instants, not string representations (which can lose precision).
function Get-ReviewTimestamp([object]$Value) {
    if ($Value -is [DateTime] -or $Value -is [DateTimeOffset]) {
        return [DateTimeOffset]$Value
    }
    if ($Value -isnot [string]) { throw 'Invalid snapshot timestamp type' }
    return [DateTimeOffset]::Parse($Value, [Globalization.CultureInfo]::InvariantCulture)
}
function Wait-Review([long]$PreviousTicks) {
    $deadline = (Get-Date).AddSeconds(45)
    do {
        Start-Sleep -Milliseconds 500
        $task = Get-ScheduledTask -TaskName $name -TaskPath '\'
        $run = Get-ScheduledTaskInfo -TaskName $name -TaskPath '\'
        $path = Join-Path $root 'review-status.json'
        if ($task.State -ne 'Running' -and (Test-Path -LiteralPath $path)) {
            $data = Get-Content -LiteralPath $path -Raw | ConvertFrom-Json
            if ((Get-ReviewTimestamp $data.checked_at).UtcTicks -gt $PreviousTicks) {
                if ($run.LastTaskResult -ne 0 -or $data.format -cne 'PG-LOCKED-MONITOR-1' -or $data.status -cne 'ok' -or $data.manual_due -ne 1 -or $data.delivery_review -ne 1 -or $data.total -ne 2 -or $data.external_actions_paused -ne $true -or $data.authorization_checked -ne $false -or $data.encrypted_reviews -cne 'locked_not_checked') { throw 'Unexpected task exit or snapshot' }
                return $data
            }
        }
    } while ((Get-Date) -lt $deadline)
    throw 'Scheduled task did not produce a fresh completed snapshot; inspect interactive runner session and task status.'
}
try {
    [void](New-Item -ItemType Directory -Path $root)
    $created = $true
    python -m scripts.scheduled_review_fixture $root
    if ($LASTEXITCODE -ne 0) { throw 'Synthetic fixture failed' }
    $ledgers = @((Join-Path $root 'operations.db'),(Join-Path $root 'delivery.db'))
    $before = @(Get-FileHash -LiteralPath $ledgers -Algorithm SHA256 | ForEach-Object Hash)
    $registrationAttempted = $true
    & ./deploy/windows/register-review.ps1 -Executable $exe
    $task = Get-ScheduledTask -TaskName $name -TaskPath '\'
    if (@($task.Actions).Count -ne 1 -or $task.Actions[0].Execute -ine $exe -or $task.Actions[0].Arguments -cne '--review-once' -or $task.Principal.LogonType.ToString() -ne 'Interactive' -or $task.Principal.RunLevel.ToString() -ne 'Limited' -or @($task.Triggers).Count -ne 2 -or $task.Settings.MultipleInstances.ToString() -ne 'IgnoreNew') { throw 'Unexpected task configuration' }
    Start-ScheduledTask -TaskName $name -TaskPath '\'
    $first = Wait-Review 0
    $firstTicks = (Get-ReviewTimestamp $first.checked_at).UtcTicks
    Start-ScheduledTask -TaskName $name -TaskPath '\'
    $second = Wait-Review $firstTicks
    if ((Get-ReviewTimestamp $second.checked_at).UtcTicks -le $firstTicks) { throw 'Snapshot timestamp did not advance' }
    $after = @(Get-FileHash -LiteralPath $ledgers -Algorithm SHA256 | ForEach-Object Hash)
    if (($before -join ',') -cne ($after -join ',') -or (Test-Path -LiteralPath (Join-Path $root 'identity.key')) -or (Test-Path -LiteralPath (Join-Path $root 'identity.vault'))) { throw 'Locked review modified ledgers or created identity storage' }
    Write-Host 'Actual Task Scheduler registration and two independent synthetic locked review invocations passed.'
} finally {
    if ($registrationAttempted -and (Get-ScheduledTask -TaskName $name -TaskPath '\' -ErrorAction SilentlyContinue)) {
        Stop-ScheduledTask -TaskName $name -TaskPath '\' -ErrorAction SilentlyContinue
        Unregister-ScheduledTask -TaskName $name -TaskPath '\' -Confirm:$false
    }
    if ($created) { Remove-Item -LiteralPath $root -Recurse -Force }
}
if (Get-ScheduledTask -TaskName $name -TaskPath '\' -ErrorAction SilentlyContinue) { throw 'Task cleanup failed' }
