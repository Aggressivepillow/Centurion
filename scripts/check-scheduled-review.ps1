<#
Read-only check of the registered locked-review scheduled task and its status snapshot.

Run it the day after registering the task (and after a sign-out or reboot) to confirm the
hourly, logon and restart runs actually fired. It changes nothing except appending a
timestamp-and-flags line to an observation log in your profile folder. It never reads the
vault, unlocks anything or contacts a network. Output contains no profile data.
#>
[CmdletBinding()]
param(
    [ValidatePattern('^PrivacyGuardian-[A-Za-z0-9]{1,48}$')][string]$TaskName = 'PrivacyGuardian-LocalReview',
    [string]$Root = (Join-Path $HOME '.privacy-guardian'),
    [int]$FreshMinutes = 90,
    [string]$ObservationLog = (Join-Path $HOME 'PG-scheduler-observations.jsonl')
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$checks = New-Object System.Collections.Generic.List[object]
function Add-Check([string]$Name, [bool]$Ok, [string]$Detail) {
    $checks.Add([ordered]@{ check = $Name; ok = $Ok; detail = $Detail })
    Write-Host ('{0,-4} {1,-22} {2}' -f $(if ($Ok) { 'PASS' } else { 'FAIL' }), $Name, $Detail)
}

$now = [DateTimeOffset]::UtcNow
$task = Get-ScheduledTask -TaskName $TaskName -TaskPath '\' -ErrorAction SilentlyContinue
Add-Check 'task_registered' ($null -ne $task) $(if ($task) { "State $($task.State)" } else { 'Task not found' })
$checkedAt = $null
if ($task) {
    $action = @($task.Actions)[0]
    $exeOk = (Split-Path -Leaf $action.Execute) -ceq 'PrivacyGuardian.exe' -and (Test-Path -LiteralPath $action.Execute -PathType Leaf)
    Add-Check 'executable_present' $exeOk $action.Execute
    Add-Check 'arguments' ($action.Arguments -clike '--review-once*') $action.Arguments
    Add-Check 'principal' ($task.Principal.LogonType.ToString() -eq 'Interactive' -and $task.Principal.RunLevel.ToString() -eq 'Limited') "$($task.Principal.LogonType)/$($task.Principal.RunLevel)"
    $kinds = @($task.Triggers | ForEach-Object { $_.CimClass.CimClassName }) 
    Add-Check 'triggers' ($kinds.Count -eq 2 -and ($kinds -contains 'MSFT_TaskLogonTrigger') -and ($kinds -contains 'MSFT_TaskTimeTrigger')) ($kinds -join ',')
    Add-Check 'enabled' ($task.Settings.Enabled -eq $true) "Enabled=$($task.Settings.Enabled)"
    $info = Get-ScheduledTaskInfo -TaskName $TaskName -TaskPath '\'
    Add-Check 'last_result' ($info.LastTaskResult -eq 0) "LastTaskResult=$($info.LastTaskResult) LastRun=$($info.LastRunTime.ToUniversalTime().ToString('o'))"
    Add-Check 'next_run_scheduled' ($info.NextRunTime -gt [DateTime]::MinValue) "NextRun=$($info.NextRunTime.ToUniversalTime().ToString('o'))"
}
$statusPath = Join-Path $Root 'review-status.json'
if (Test-Path -LiteralPath $statusPath -PathType Leaf) {
    $data = Get-Content -LiteralPath $statusPath -Raw | ConvertFrom-Json
    $checkedAt = [DateTimeOffset]$data.checked_at
    $age = [int]($now - $checkedAt).TotalMinutes
    Add-Check 'status_format' ($data.format -ceq 'PG-LOCKED-MONITOR-1' -and $data.mode -ceq 'local_review_only') "$($data.format) status=$($data.status)"
    Add-Check 'status_fresh' ($age -ge -2 -and $age -le $FreshMinutes) "Snapshot is $age minutes old (limit $FreshMinutes)"
    Add-Check 'locked_boundaries' ($data.authorization_checked -eq $false -and $data.encrypted_reviews -ceq 'locked_not_checked') 'authorization_checked=false, encrypted reviews locked'
    Add-Check 'external_paused' ($data.external_actions_paused -eq $true) "external_actions_paused=$($data.external_actions_paused)"
} else {
    Add-Check 'status_present' $false 'review-status.json not found for the selected root'
}
$boot = (Get-CimInstance -ClassName Win32_OperatingSystem).LastBootUpTime
$bootOffset = [DateTimeOffset]$boot
Add-Check 'ran_since_last_boot' ($null -ne $checkedAt -and $checkedAt -gt $bootOffset) "Last boot $($bootOffset.ToUniversalTime().ToString('o'))"

# Append only timestamps and flags; compare distinct snapshots across observations.
$entry = [ordered]@{ observed_at = $now.ToString('o'); snapshot_checked_at = $(if ($checkedAt) { $checkedAt.ToString('o') } else { $null }); all_passed = -not ($checks | Where-Object { -not $_.ok }); last_boot = $bootOffset.ToUniversalTime().ToString('o') }
Add-Content -LiteralPath $ObservationLog -Value ($entry | ConvertTo-Json -Compress) -Encoding UTF8
$seen = @(Get-Content -LiteralPath $ObservationLog | Where-Object { $_ } | ForEach-Object { $_ | ConvertFrom-Json } | Where-Object { $_.snapshot_checked_at } | ForEach-Object { [DateTimeOffset]$_.snapshot_checked_at } | Sort-Object -Unique)
$boots = @(Get-Content -LiteralPath $ObservationLog | Where-Object { $_ } | ForEach-Object { ($_ | ConvertFrom-Json).last_boot } | Sort-Object -Unique)
Write-Host ("Observation log: {0} distinct snapshots seen, {1} distinct boot(s) observed. Run again after the next hour, after a sign-out/sign-in and after a restart." -f $seen.Count, $boots.Count)
if ($seen.Count -ge 2) {
    $gaps = for ($i = 1; $i -lt $seen.Count; $i++) { [int]($seen[$i] - $seen[$i - 1]).TotalMinutes }
    Write-Host ("Smallest gap between distinct snapshots: {0} min; largest: {1} min (gaps while the PC was off or asleep are expected)." -f ($gaps | Measure-Object -Minimum).Minimum, ($gaps | Measure-Object -Maximum).Maximum)
}
$failed = @($checks | Where-Object { -not $_.ok })
if ($failed.Count -gt 0) { Write-Host "$($failed.Count) check(s) failed."; exit 1 }
Write-Host 'All scheduled review checks passed for this observation.'
exit 0
