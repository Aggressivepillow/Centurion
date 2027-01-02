param([Parameter(Mandatory=$true)][string]$Executable,[ValidatePattern('^\d{2}:\d{2}$')][string]$At='12:30')
$ErrorActionPreference = 'Stop'
$exe = (Resolve-Path -LiteralPath $Executable).Path
if ((Split-Path -Leaf $exe) -ne 'PrivacyGuardian.exe') { throw 'Select the extracted PrivacyGuardian.exe' }
if ((Read-Host 'Requires the optional DPAPI local review key and Maintenance > Scheduled backups. Type REGISTER to run a daily encrypted backup while signed in') -ne 'REGISTER') { return }
$action = New-ScheduledTaskAction -Execute $exe -Argument '--scheduled-backup-once' -WorkingDirectory (Split-Path -Parent $exe)
$user = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$daily = New-ScheduledTaskTrigger -Daily -At $At
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 15) -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName 'PrivacyGuardian-ScheduledBackup' -Action $action -Trigger @($daily) -Principal $principal -Settings $settings -Description 'Optional daily authenticated encrypted backup to the configured folder; no network, no external actions'
Write-Host 'Remove with Unregister-ScheduledTask -TaskName PrivacyGuardian-ScheduledBackup -Confirm:$true'
