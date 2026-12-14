$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
if (-not (Test-Path '.venv\Scripts\python.exe')) {
    py -3 -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Python virtual environment failed' }
}
& .venv\Scripts\python.exe -m pip install --upgrade 'pip>=26.2,<27'
if ($LASTEXITCODE -ne 0) { throw 'pip security update failed' }
& .venv\Scripts\python.exe -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed' }
if (-not $env:PG_DASHBOARD_TOKEN) {
    $bytes = New-Object byte[] 32
    $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
    $env:PG_DASHBOARD_TOKEN = [Convert]::ToBase64String($bytes)
    Write-Host 'Local dashboard username: guardian'
    Write-Host "Temporary session password: $env:PG_DASHBOARD_TOKEN"
}
Write-Host 'Open http://127.0.0.1:8765. Stop with Ctrl+C. Synthetic dashboard only.'
& .venv\Scripts\python.exe -m uvicorn privacy_guardian.web:app --host 127.0.0.1 --port 8765
