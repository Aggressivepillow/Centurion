param([Parameter(Mandatory=$true)][string]$Executable)
$ErrorActionPreference = 'Stop'
$exe = (Resolve-Path -LiteralPath $Executable).Path
if ((Split-Path -Leaf $exe) -ne 'PrivacyGuardian.exe') { throw 'Select the extracted PrivacyGuardian.exe' }
$action = New-ScheduledTaskAction -Execute $exe -Argument '--review-once' -WorkingDirectory (Split-Path -Parent $exe)
$hourly = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Hours 1)
$user = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$logon = New-ScheduledTaskTrigger -AtLogOn -User $user
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 2) -StartWhenAvailable
Register-ScheduledTask -TaskName 'PrivacyGuardian-LocalReview' -Action $action -Trigger @($hourly,$logon) -Principal $principal -Settings $settings -Description 'Locked local request due-count snapshot; no vault unlock, network or submissions'
Write-Host 'Registered hourly and logon checks while signed in. Inspect Maintenance / Scheduled monitor status.'
Write-Host 'Remove with Unregister-ScheduledTask -TaskName PrivacyGuardian-LocalReview -Confirm:$true'
