param([Parameter(Mandatory=$true)][string]$Executable)
$ErrorActionPreference = 'Stop'
$exe = (Resolve-Path -LiteralPath $Executable).Path
if ((Split-Path -Leaf $exe) -ne 'PrivacyGuardian.exe') { throw 'Select the extracted PrivacyGuardian.exe' }
if ((Read-Host 'Enroll the optional DPAPI credential in Maintenance first. Type REGISTER to enable hourly local review while signed in') -ne 'REGISTER') { return }
$action = New-ScheduledTaskAction -Execute $exe -Argument '--service-review-once' -WorkingDirectory (Split-Path -Parent $exe)
$user = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$hourly = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Hours 1)
$logon = New-ScheduledTaskTrigger -AtLogOn -User $user
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 2) -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName 'PrivacyGuardian-AuthorizedLocalReview' -Action $action -Trigger @($hourly,$logon) -Principal $principal -Settings $settings -Description 'Optional DPAPI-authorized local due counts and verification checkpoint health only; no mailbox, broker contact or submissions'
Write-Host 'Remove with Unregister-ScheduledTask -TaskName PrivacyGuardian-AuthorizedLocalReview -Confirm:$true'
