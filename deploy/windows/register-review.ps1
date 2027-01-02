param(
    [Parameter(Mandatory=$true)][string]$Executable,
    # Defaults preserve the production task. A different name and an explicit existing
    # root are only for disposable rehearsals (see scripts/run-owner-acceptance.ps1).
    [ValidatePattern('^PrivacyGuardian-[A-Za-z0-9]{1,48}$')][string]$TaskName = 'PrivacyGuardian-LocalReview',
    [string]$Root,
    # Opt-in: show a count-only local reminder when items are due (at most daily unless the count rises).
    [switch]$Notify
)
$ErrorActionPreference = 'Stop'
$exe = (Resolve-Path -LiteralPath $Executable).Path
if ((Split-Path -Leaf $exe) -ne 'PrivacyGuardian.exe') { throw 'Select the extracted PrivacyGuardian.exe' }
$argument = '--review-once'
if ($PSBoundParameters.ContainsKey('Root')) {
    $rootPath = [System.IO.Path]::GetFullPath($Root)
    if ($rootPath -match '["\r\n]' -or -not (Test-Path -LiteralPath $rootPath -PathType Container)) { throw 'Root must be an existing directory without quotes or line breaks' }
    $argument = '--review-once --root "' + $rootPath + '"'
}
if ($Notify) { $argument += ' --notify' }
$action = New-ScheduledTaskAction -Execute $exe -Argument $argument -WorkingDirectory (Split-Path -Parent $exe)
$hourly = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Hours 1)
$user = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$logon = New-ScheduledTaskTrigger -AtLogOn -User $user
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 2) -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger @($hourly,$logon) -Principal $principal -Settings $settings -Description 'Locked local request due-count snapshot; no vault unlock, network or submissions'
Write-Host 'Registered hourly and logon checks while signed in. Inspect Maintenance / Scheduled monitor status.'
Write-Host "Remove with Unregister-ScheduledTask -TaskName $TaskName -Confirm:`$true"
