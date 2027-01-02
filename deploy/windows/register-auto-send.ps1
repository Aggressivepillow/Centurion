param([Parameter(Mandatory=$true)][string]$Executable,[ValidatePattern('^\d{2}:\d{2}$')][string]$At='10:15')
$ErrorActionPreference = 'Stop'
$exe = (Resolve-Path -LiteralPath $Executable).Path
if ((Split-Path -Leaf $exe) -ne 'PrivacyGuardian.exe') { throw 'Select the extracted PrivacyGuardian.exe' }
if ((Read-Host 'Requires the optional DPAPI local review key, a saved Gmail mailbox and standing approvals from Removal plan. SENDS REAL EMAILS for pre-approved items without asking again. Type REGISTER to run daily') -ne 'REGISTER') { return }
$action = New-ScheduledTaskAction -Execute $exe -Argument '--auto-send-once' -WorkingDirectory (Split-Path -Parent $exe)
$user = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$daily = New-ScheduledTaskTrigger -Daily -At $At
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 5) -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName 'PrivacyGuardian-AutoSend' -Action $action -Trigger @($daily) -Principal $principal -Settings $settings -Description 'Optional daily send of single-use, owner pre-approved initial removal emails; no follow-ups, forms or retries'
Write-Host 'Remove with Unregister-ScheduledTask -TaskName PrivacyGuardian-AutoSend -Confirm:$true'
