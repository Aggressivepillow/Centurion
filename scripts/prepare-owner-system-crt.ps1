# Owner-only or disposable CI synthetic qualification of centrally serviced CRT.
# No download, install, system-file modification, or runtime redistribution.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$PackageRoot,
    [Parameter(Mandatory)][string]$Destination,
    [Parameter(Mandatory)][ValidatePattern('^[a-f0-9]{40}$')][string]$ExpectedCommit,
    [Parameter(Mandatory)][ValidatePattern('^[a-f0-9]{64}$')][string]$ExpectedManifest,
    [Parameter(Mandatory)][switch]$Confirmed
)
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
if (-not $Confirmed -or -not [Environment]::Is64BitOperatingSystem -or -not [Environment]::Is64BitProcess -or $env:OS -ne 'Windows_NT') { throw 'Explicit approval and x64 Windows PowerShell required' }
$root=(Resolve-Path -LiteralPath $PackageRoot).Path
$dest=[IO.Path]::GetFullPath($Destination)
$parent=Split-Path -Parent $dest
if ((Test-Path -LiteralPath $dest) -or -not (Test-Path -LiteralPath $parent -PathType Container) -or $dest.StartsWith($root.TrimEnd('\')+'\',[StringComparison]::OrdinalIgnoreCase)) { throw 'Choose a fresh destination outside the original package' }
if ((Get-Item -LiteralPath $parent).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Linked destination parent' }
function Digest([string]$p) { (Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash.ToLowerInvariant() }
function Checked([string]$exe,[string[]]$argsList) {
    $process=Start-Process -FilePath $exe -ArgumentList $argsList -PassThru -Wait
    if ($process.ExitCode -ne 0) { throw "Synthetic runtime check failed: $($process.ExitCode)" }
}
python -m privacy_guardian.package_integrity verify $root --expected-commit $ExpectedCommit --expected-manifest-sha256 $ExpectedManifest
if ($LASTEXITCODE -ne 0) { throw 'Original package verification failed' }
$pins=@{
    'vcruntime140.dll'='eb1ee979bf02324712346e5bdbfc59c785388bc50d18cc2688aae4b0734915a0'
    'vcruntime140_1.dll'='a14b4a42a2c6df04d6d53a8340816023d953406f7f3d94996c7cab30c414ff63'
}
$system=[Environment]::SystemDirectory
foreach ($name in $pins.Keys) {
    $file=Join-Path $system $name
    if (-not (Test-Path -LiteralPath $file -PathType Leaf) -or (Digest $file) -cne $pins[$name]) { throw 'Exact qualified system CRT unavailable. Obtain runtime from Microsoft; do not substitute another DLL.' }
    $sig=Get-AuthenticodeSignature -LiteralPath $file
    if ($sig.Status -ne 'Valid' -or $null -eq $sig.SignerCertificate -or $sig.SignerCertificate.Thumbprint -cne 'FD696F80D310D74E24DCE1F5120B8C00C67DE42A') { throw 'System runtime signer mismatch' }
    $chain=[Security.Cryptography.X509Certificates.X509Chain]::new()
    try {
        $chain.ChainPolicy.RevocationMode=[Security.Cryptography.X509Certificates.X509RevocationMode]::Online
        $chain.ChainPolicy.RevocationFlag=[Security.Cryptography.X509Certificates.X509RevocationFlag]::ExcludeRoot
        $chain.ChainPolicy.UrlRetrievalTimeout=[TimeSpan]::FromSeconds(10)
        if (-not $chain.Build($sig.SignerCertificate) -or $chain.ChainStatus.Count -ne 0) { throw 'System runtime online certificate check unavailable or failed' }
    } finally { $chain.Dispose() }
    $matches=@(Get-ChildItem -LiteralPath $root -Recurse -File -Filter $name)
    if ($matches.Count -ne 1 -or $matches[0].FullName -ine (Join-Path $root ('_internal/'+$name))) { throw 'Unexpected original CRT location' }
}
$created=$false
$completed=$false
try {
    New-Item -ItemType Directory -Path $dest -ErrorAction Stop | Out-Null
    $created=$true
    Get-ChildItem -LiteralPath $root -Force | ForEach-Object { Copy-Item -LiteralPath $_.FullName -Destination $dest -Recurse }
    python -m privacy_guardian.package_integrity verify $dest --expected-commit $ExpectedCommit --expected-manifest-sha256 $ExpectedManifest
    if ($LASTEXITCODE -ne 0) { throw 'Copied baseline verification failed' }
    foreach ($name in $pins.Keys) { Remove-Item -LiteralPath (Join-Path $dest ('_internal/'+$name)) -ErrorAction Stop }
    foreach ($name in @('package-manifest.json','native-inventory.json','native-imports.json','native-provenance.json','loaded-native-evidence.json')) {
        $path=Join-Path $dest $name
        if (Test-Path -LiteralPath $path) { Remove-Item -LiteralPath $path }
    }
    $exe=Join-Path $dest 'PrivacyGuardian.exe'
    $probe=Join-Path $dest 'owner-system-native.json'
    Checked $exe @('--loaded-native-evidence',('"'+$probe+'"'))
    $sqlite=(Digest (Join-Path $dest '_internal/sqlite3.dll'))
    python -c "import json,sys;from privacy_guardian.loaded_native_evidence import verify;verify(json.load(open(sys.argv[1],encoding='utf-8')),{'vcruntime140.dll':'eb1ee979bf02324712346e5bdbfc59c785388bc50d18cc2688aae4b0734915a0','vcruntime140_1.dll':'a14b4a42a2c6df04d6d53a8340816023d953406f7f3d94996c7cab30c414ff63','sqlite3.dll':sys.argv[2]},system_crt=True)" $probe $sqlite
    if ($LASTEXITCODE -ne 0) { throw 'System-loaded runtime verification failed' }
    foreach ($mode in @('--smoke-test','--dpapi-smoke-test')) {
        Checked $exe @($mode,'--libffi-evidence',('"'+(Join-Path $dest ('owner-libffi-'+$mode.TrimStart('-')+'.json'))+'"'))
    }
    if (Test-Path -LiteralPath (Join-Path $dest 'browser-edition.txt')) { Checked $exe @('--browser-smoke-test') }
    foreach ($name in $pins.Keys) {
        if ((Digest (Join-Path $system $name)) -cne $pins[$name]) { throw 'System runtime changed during test' }
    }
    [ordered]@{format='PG-OWNER-SYSTEM-CRT-1';source_commit=$ExpectedCommit;original_manifest_sha256=$ExpectedManifest;runtime='14.52.37029.0';system_crt=$pins;synthetic_only=$true;redistribution_authorized=$false;production_approved=$false} | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $dest 'owner-system-crt.json') -Encoding utf8
    ./scripts/inventory-windows-native.ps1 -PackageRoot $dest -SourceCommit $ExpectedCommit
    python -m scripts.native_pe_imports $dest $ExpectedCommit
    if ($LASTEXITCODE -ne 0) { throw 'Native import inventory failed' }
    python -m scripts.native_provenance $dest $ExpectedCommit --require-upgraded-libffi
    if ($LASTEXITCODE -ne 0) { throw 'Native provenance verification failed' }
    python -m privacy_guardian.package_integrity create $dest $ExpectedCommit
    if ($LASTEXITCODE -ne 0) { throw 'Local manifest creation failed' }
    $digest=Digest (Join-Path $dest 'package-manifest.json')
    python -m privacy_guardian.package_integrity verify $dest --expected-commit $ExpectedCommit --expected-manifest-sha256 $digest
    if ($LASTEXITCODE -ne 0) { throw 'Local derivative verification failed' }
    python -m privacy_guardian.package_integrity verify $root --expected-commit $ExpectedCommit --expected-manifest-sha256 $ExpectedManifest
    if ($LASTEXITCODE -ne 0) { throw 'Original package changed' }
    $completed=$true
    Write-Host "Owner-local synthetic candidate verified; manifest SHA256: $digest. Do not share or use real data."
} finally {
    if ($created -and -not $completed) {
        Write-Warning "Incomplete synthetic derivative at $dest. Do not run it; original package was not modified."
    }
}
