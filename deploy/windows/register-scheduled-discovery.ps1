param([Parameter(Mandatory=$true)][string]$Executable,[ValidatePattern('^\d{2}:\d{2}$')][string]$At='10:15')
$ErrorActionPreference = 'Stop'
$exe = (Resolve-Path -LiteralPath $Executable).Path
if ((Split-Path -Leaf $exe) -ne 'PrivacyGuardian.exe') { throw 'Select the extracted PrivacyGuardian.exe' }
if ((Read-Host 'Requires the optional DPAPI local review key and Exposure review > Scheduled discovery. Sends your legal name and broker domains to the search provider unattended. Type REGISTER to run daily') -ne 'REGISTER') { return }
$action = New-ScheduledTaskAction -Execute $exe -Argument '--scheduled-discovery-once' -WorkingDirectory (Split-Path -Parent $exe)
$user = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$daily = New-ScheduledTaskTrigger -Daily -At $At
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 10) -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName 'PrivacyGuardian-ScheduledDiscovery' -Action $action -Trigger @($daily) -Principal $principal -Settings $settings -Description 'Optional daily notify-only self-discovery via the enrolled search API; no recording, broker contact or submissions'
Write-Host 'Remove with Unregister-ScheduledTask -TaskName PrivacyGuardian-ScheduledDiscovery -Confirm:$true'
