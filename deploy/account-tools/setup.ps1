# Creates or refreshes the separate Centurion-Tools Linux environment (WSL 2) used by Account cleanup / Find my accounts.
# Free. Needs WSL and about 3 GB of disk. No profile data is read or sent. Safe to run again to refresh the tools.
$ErrorActionPreference = 'Stop'
$distro = 'Centurion-Tools'
$env:WSL_UTF8 = '1'
$names = @(wsl.exe --list --quiet | ForEach-Object { $_.Trim() })
if ($names -notcontains $distro) {
    Write-Host 'Downloading a separate Ubuntu 24.04 environment'
    wsl.exe --install Ubuntu-24.04 --name $distro --location (Join-Path $env:USERPROFILE 'CenturionTools') --no-launch
    if ($LASTEXITCODE -ne 0) { throw 'WSL could not create the environment. Run "wsl --install" once as administrator, restart, then try again.' }
}
wsl.exe -d $distro -u root --exec mkdir -p /opt/centurion/src
foreach ($file in 'setup.sh', 'prepare.py', 'scan.py', 'run.sh', 'requirements.txt', 'requirements-spiderfoot.txt') {
    # base64 keeps the bytes exact through the pipe; Windows drives are not visible inside the environment.
    $text = [IO.File]::ReadAllText((Join-Path $PSScriptRoot $file)).Replace("`r`n", "`n")
    [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($text)) | wsl.exe -d $distro -u root --exec sh -c "base64 -di > /opt/centurion/src/$file"
    if ($LASTEXITCODE -ne 0) { throw "Could not copy $file" }
}
wsl.exe -d $distro -u root --exec sh /opt/centurion/src/setup.sh
if ($LASTEXITCODE -ne 0) { throw 'Setup did not finish. Check the internet connection and run this again.' }
wsl.exe --terminate $distro | Out-Null
Write-Host 'Done. In Centurion, open Privacy services, Account cleanup, Find my accounts.'
