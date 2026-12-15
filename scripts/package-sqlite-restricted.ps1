# CI-only: stage the qualified restricted SQLite build before packaging.
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
if ($env:GITHUB_ACTIONS -ne 'true' -or $env:RUNNER_OS -ne 'Windows') { throw 'Windows CI only' }
$baseline = 'dist/PrivacyGuardian'
if (Test-Path -LiteralPath 'dist/PrivacyGuardian-baseline') { throw 'Unexpected existing baseline' }
python -m privacy_guardian.runtime_evidence write source-runtime-evidence.json
if ($LASTEXITCODE -ne 0) { throw 'Source runtime probe failed' }
$p = Start-Process -FilePath "$baseline/PrivacyGuardian.exe" -ArgumentList '--runtime-evidence','baseline-runtime-evidence.json' -Wait -PassThru
if ($p.ExitCode -ne 0) { throw 'Baseline runtime probe failed' }
python -m privacy_guardian.runtime_evidence compare source-runtime-evidence.json baseline-runtime-evidence.json
if ($LASTEXITCODE -ne 0) { throw 'Baseline source/frozen runtime mismatch' }
Invoke-WebRequest -Uri 'https://www.sqlite.org/2026/sqlite-amalgamation-3550000.zip' -OutFile sqlite-source.zip -MaximumRedirection 0
python -m scripts.sqlite_restricted_source extract sqlite-source.zip sqlite-source
if ($LASTEXITCODE -ne 0) { throw 'Source verification failed' }
$vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio/Installer/vswhere.exe'
$vs = (& $vswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath | Select-Object -First 1)
if (-not $vs) { throw 'MSVC compiler unavailable' }
$env:PG_VCVARS = Join-Path $vs 'VC/Auxiliary/Build/vcvars64.bat'
$build = (Resolve-Path scripts/build-sqlite-restricted.cmd).Path
Push-Location sqlite-source
try {
    & $build
    if ($LASTEXITCODE -ne 0) { throw 'Restricted SQLite compilation failed' }
} finally { Pop-Location }
$digest = (& python -m scripts.sqlite_restricted_source stage sqlite-source/sqlite3.dll $baseline candidate-runtime).Trim()
if ($LASTEXITCODE -ne 0 -or $digest -cnotmatch '^[a-f0-9]{64}$') { throw 'Candidate staging failed' }
$p = Start-Process -FilePath 'candidate-runtime/PrivacyGuardian.exe' -ArgumentList '--runtime-evidence','candidate-runtime/runtime-evidence.json' -Wait -PassThru
if ($p.ExitCode -ne 0) { throw 'Candidate runtime probe failed' }
python -m privacy_guardian.sqlite_candidate compare baseline-runtime-evidence.json candidate-runtime/runtime-evidence.json
if ($LASTEXITCODE -ne 0) { throw 'Unexpected runtime difference' }
python -m scripts.sqlite_restricted_source check candidate-runtime/runtime-evidence.json
if ($LASTEXITCODE -ne 0) { throw 'Restricted feature policy failed' }
$fixture = Join-Path $env:RUNNER_TEMP ('pg-sqlite-fixture-'+[Guid]::NewGuid().ToString('N'))
try {
    foreach ($pair in @(@($baseline,'create'),@('candidate-runtime','upgrade'),@($baseline,'rollback'),@('candidate-runtime','verify'))) {
        $p = Start-Process -FilePath ($pair[0]+'/PrivacyGuardian.exe') -ArgumentList @('--sqlite-candidate-fixture',$pair[1],'--root',('"' + $fixture + '"')) -Wait -PassThru
        if ($p.ExitCode -ne 0) { throw 'Packaged encrypted compatibility failed' }
    }
} finally { if (Test-Path -LiteralPath $fixture) { Remove-Item -LiteralPath $fixture -Recurse -Force } }
$dll = @(Get-ChildItem -LiteralPath candidate-runtime -Recurse -File -Filter sqlite3.dll)
if ($dll.Count -ne 1 -or (Get-FileHash -LiteralPath $dll[0].FullName -Algorithm SHA256).Hash.ToLowerInvariant() -cne $digest) { throw 'Candidate DLL changed' }
$proof = [ordered]@{
    format = 'PG-SQLITE-BUILD-1'
    source_commit = $env:GITHUB_SHA
    source_url = 'https://www.sqlite.org/2026/sqlite-amalgamation-3550000.zip'
    source_archive_sha3_256 = 'd1ae05ff834bde94ce8d795034d3727ea12fae09711b96703539ba580b824214'
    amalgamation_sha3_256 = '0ec0baba5c3f7d2a1b50193495f90d4336bf218d7d10ee29af0c7dedf16d3156'
    build_script_sha256 = (Get-FileHash -LiteralPath scripts/build-sqlite-restricted.cmd -Algorithm SHA256).Hash.ToLowerInvariant()
    dll_sha256 = $digest
    runtime_policy_passed = $true
    synthetic_roundtrip_passed = $true
    advisory_review_complete = $false
}
$proof | ConvertTo-Json | Set-Content -LiteralPath candidate-runtime/sqlite-build-evidence.json -Encoding utf8
Move-Item -LiteralPath $baseline -Destination 'dist/PrivacyGuardian-baseline'
Move-Item -LiteralPath candidate-runtime -Destination $baseline
Get-Content -LiteralPath "$baseline/runtime-evidence.json"
