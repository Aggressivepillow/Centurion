param([Parameter(Mandatory=$true)][string]$Executable)
$ErrorActionPreference = 'Stop'
$exe = (Resolve-Path -LiteralPath $Executable).Path
if ((Split-Path -Leaf $exe) -ne 'PrivacyGuardian.exe') { throw 'Select the extracted PrivacyGuardian.exe' }
$action = New-ScheduledTaskAction -Execute $exe -Argument '--review-once' -WorkingDirectory (Split-Path -Parent $exe)
$trigger = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Hours 1)
$user = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 2)
Register-ScheduledTask -TaskName 'PrivacyGuardian-LocalReview' -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Description 'Local privacy request due counts only; no network or submissions'
Write-Host 'Registered hourly local review while signed in. Remove with Unregister-ScheduledTask -TaskName PrivacyGuardian-LocalReview -Confirm:$true'
