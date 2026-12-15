# CI-only source regression; no redistributable installation, no real data.
[CmdletBinding()]
param([Parameter(Mandatory)][string]$PackageRoot,[Parameter(Mandatory)][string]$EvidenceRoot)
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
if ($env:GITHUB_ACTIONS -ne 'true' -or $env:RUNNER_OS -ne 'Windows') { throw 'Windows CI only' }
$evidence=(Resolve-Path -LiteralPath $EvidenceRoot).Path
$root=(Resolve-Path -LiteralPath $PackageRoot).Path
$result=Get-Content -LiteralPath (Join-Path $evidence 'result.json') -Raw | ConvertFrom-Json
if ($result.format -cne 'PG-VC-CANDIDATE-1' -or $result.loaded_module_verification_passed -ne $true -or $result.synthetic_roundtrip_passed -ne $true) { throw 'Candidate qualification prerequisite failed' }
$pins=@{
    'vcruntime140.dll'='eb1ee979bf02324712346e5bdbfc59c785388bc50d18cc2688aae4b0734915a0'
    'vcruntime140_1.dll'='a14b4a42a2c6df04d6d53a8340816023d953406f7f3d94996c7cab30c414ff63'
}
$source=(& python -c "import sys; print(sys.base_prefix)").Trim()
if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath (Join-Path $source 'python.exe'))) { throw 'Base interpreter unavailable' }
$isolated=Join-Path $env:RUNNER_TEMP ('pg-crt-python-'+[Guid]::NewGuid().ToString('N'))
$venv=Join-Path $env:RUNNER_TEMP ('pg-crt-venv-'+[Guid]::NewGuid().ToString('N'))
$originals=@()
$replacements=@()
$certificates=@()
foreach ($name in @('vcruntime140.dll','vcruntime140_1.dll','sqlite3.dll')) {
    $old=@(Get-ChildItem -LiteralPath $source -Recurse -File -Filter $name)
    if ($old.Count -ne 1) { throw "Expected unique interpreter DLL: $name" }
    $originals+=[ordered]@{path=$old[0].FullName;sha256=(Get-FileHash -LiteralPath $old[0].FullName -Algorithm SHA256).Hash.ToLowerInvariant()}
    if ($name -eq 'sqlite3.dll') {
        $candidate=Join-Path $root '_internal/sqlite3.dll'
        $probe=Get-Content -LiteralPath (Join-Path $evidence 'candidate-loaded-native.json') -Raw | ConvertFrom-Json
        $matches=@($probe.components | Where-Object { $_.name -ceq $name -and $_.loaded -eq $true -and $_.app_local -eq $true })
        if ($matches.Count -ne 1) { throw 'SQLite loaded evidence missing' }
        $expected=$matches[0].sha256
    } else {
        $candidate=Join-Path $result.source_directory $name
        $expected=$pins[$name]
        $signature=Get-AuthenticodeSignature -LiteralPath $candidate
        if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Thumbprint -cne 'FD696F80D310D74E24DCE1F5120B8C00C67DE42A') { throw 'Candidate signer changed' }
        $chain=[Security.Cryptography.X509Certificates.X509Chain]::new()
        try {
            $chain.ChainPolicy.RevocationMode=[Security.Cryptography.X509Certificates.X509RevocationMode]::Online
            $chain.ChainPolicy.RevocationFlag=[Security.Cryptography.X509Certificates.X509RevocationFlag]::ExcludeRoot
            $chain.ChainPolicy.UrlRetrievalTimeout=[TimeSpan]::FromSeconds(10)
            $ok=$chain.Build($signature.SignerCertificate)
            $flags=@($chain.ChainStatus | ForEach-Object { [string]$_.Status })
            $certificates+=[ordered]@{name=$name;thumbprint=$signature.SignerCertificate.Thumbprint;online_chain_built=$ok;status=$flags}
            # Record unavailable revocation separately; reject any affirmative chain failure.
            $unavailable=[Security.Cryptography.X509Certificates.X509ChainStatusFlags]::RevocationStatusUnknown -bor [Security.Cryptography.X509Certificates.X509ChainStatusFlags]::OfflineRevocation
            foreach ($entry in $chain.ChainStatus) {
                if (($entry.Status -band (-bnot $unavailable)) -ne 0) {
                    $certificates | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (Join-Path $evidence 'online-revocation.json') -Encoding utf8
                    throw "Candidate online chain failure: $($entry.Status)"
                }
            }
        } finally { $chain.Dispose() }
    }
    if ($expected -cnotmatch '^[a-f0-9]{64}$' -or (Get-FileHash -LiteralPath $candidate -Algorithm SHA256).Hash.ToLowerInvariant() -cne $expected) { throw "Candidate DLL identity mismatch: $name" }
    $replacements+=[ordered]@{name=$name;source=$candidate;relative=[IO.Path]::GetRelativePath($source,$old[0].FullName);sha256=$expected}
}
[ordered]@{format='PG-VC-ONLINE-REVOCATION-1';checked_at=[DateTime]::UtcNow.ToString('o');observations=$certificates;online_chain_checks_passed=(@($certificates | Where-Object { -not $_.online_chain_built }).Count -eq 0);production_approved=$false} | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $evidence 'online-revocation.json') -Encoding utf8
Get-Content -LiteralPath (Join-Path $evidence 'online-revocation.json')
try {
    Copy-Item -LiteralPath $source -Destination $isolated -Recurse
    foreach ($row in $replacements) {
        $target=Join-Path $isolated $row.relative
        $old=Join-Path $source $row.relative
        if ((Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash -cne (Get-FileHash -LiteralPath $old -Algorithm SHA256).Hash) { throw 'Copied baseline differs' }
        Copy-Item -LiteralPath $row.source -Destination $target -Force
        if ((Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash.ToLowerInvariant() -cne $row.sha256) { throw 'Replacement mismatch' }
    }
    $basepy=Join-Path $isolated 'python.exe'
    & $basepy -I -m venv $venv
    if ($LASTEXITCODE -ne 0) { throw 'Candidate venv creation failed' }
    $py=Join-Path $venv 'Scripts/python.exe'
    & $py -m pip install --no-index --find-links .verified-wheels --only-binary=:all: --upgrade 'pip==26.3.1'
    if ($LASTEXITCODE -ne 0) { throw 'Candidate pip failed' }
    & $py -m pip install --no-index --find-links .verified-wheels --only-binary=:all: -r requirements-build.txt -r requirements-dev.txt -r requirements-browser.txt -r requirements-postgres.txt
    if ($LASTEXITCODE -ne 0) { throw 'Candidate dependencies failed' }
    & $py -m pip check
    if ($LASTEXITCODE -ne 0) { throw 'Candidate dependencies inconsistent' }
    $expectedRows=@(foreach ($row in $replacements) {
        [pscustomobject]@{name=[string]$row['name'];sha256=[string]$row['sha256']}
    })
    if ($expectedRows.Count -ne 3) { throw 'Incomplete expected native set' }
    foreach ($row in $expectedRows) {
        if ($row.name -cnotin @('vcruntime140.dll','vcruntime140_1.dll','sqlite3.dll') -or $row.sha256 -cnotmatch '^[a-f0-9]{64}$') { throw 'Invalid expected native row' }
    }
    ConvertTo-Json -InputObject $expectedRows -Depth 4 | Set-Content -LiteralPath (Join-Path $evidence 'regression-expected.json') -Encoding utf8
    & $py -m scripts.vc_runtime_regression --base $isolated --venv $venv --evidence $evidence 2>&1 | Tee-Object -FilePath (Join-Path $evidence 'full-regression.txt')
    if ($LASTEXITCODE -ne 0) { throw 'Full candidate regression failed' }
    & $py -m compileall -q privacy_guardian
    if ($LASTEXITCODE -ne 0) { throw 'Candidate compile check failed' }
} finally {
    foreach ($row in $originals) {
        if ((Get-FileHash -LiteralPath $row.path -Algorithm SHA256).Hash.ToLowerInvariant() -cne $row.sha256) { throw 'Original interpreter changed' }
    }
    if (Test-Path -LiteralPath $venv) { Remove-Item -LiteralPath $venv -Recurse -Force }
    if (Test-Path -LiteralPath $isolated) { Remove-Item -LiteralPath $isolated -Recurse -Force }
}
