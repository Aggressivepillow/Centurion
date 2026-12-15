# CI-only side-by-side install rehearsal. The older version is a synthetic
# distinct manifest wrapping the same build, NOT a historical runtime.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Bundle,
    [Parameter(Mandatory)][ValidatePattern('^[a-f0-9]{40}$')][string]$SourceCommit
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
if ($env:GITHUB_ACTIONS -ne 'true' -or $env:RUNNER_OS -ne 'Windows') { throw 'Disposable Windows CI only' }
$bundlePath = (Resolve-Path -LiteralPath $Bundle).Path
$root = Join-Path ([Environment]::GetFolderPath('LocalApplicationData')) 'PrivacyGuardian-Programs'
$vault = Join-Path $HOME '.privacy-guardian'
# Run Python modules from the repository, so the source package resolves.
function Read-Fixture([string]$Action) {
    $result = & python -m scripts.install_lifecycle_fixture $Action $vault
    if ($LASTEXITCODE -ne 0) { throw 'Encrypted fixture operation failed' }
    return ($result -join "`n")
}
function Digest([string]$Path) {
    return (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
}
function Verify-Installed([string]$Path,[string]$Commit,[string]$Hash) {
    python -m privacy_guardian.package_integrity verify $Path --expected-commit $Commit --expected-manifest-sha256 $Hash
    if ($LASTEXITCODE -ne 0) { throw 'Installed payload failed verification' }
}
function Run-Smoke([string]$Path) {
    $p = Start-Process -FilePath (Join-Path $Path 'PrivacyGuardian.exe') -ArgumentList '--smoke-test' -Wait -PassThru
    if ($p.ExitCode -ne 0) { throw 'Installed executable smoke failed' }
}
$manifestPath = Join-Path $bundlePath 'payload/package-manifest.json'
$newHash = Digest $manifestPath
$m = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
if ($m.source_commit -cne $SourceCommit) { throw 'Unexpected current build' }
$oldCommit = '0' * 40
if ($SourceCommit -eq $oldCommit) { throw 'Unexpected synthetic commit collision' }
$suffix = if (Test-Path -LiteralPath (Join-Path $bundlePath 'payload/browser-edition.txt')) { '-browser' } else { '' }
$oldPath = Join-Path $root ('v'+$m.version+'-'+$oldCommit.Substring(0,12)+$suffix)
$newPath = Join-Path $root ('v'+$m.version+'-'+$SourceCommit.Substring(0,12)+$suffix)
if ((Test-Path -LiteralPath $oldPath) -or (Test-Path -LiteralPath $newPath)) { throw 'Expected clean install destinations' }
$temp = Join-Path $env:RUNNER_TEMP ('pg-lifecycle-'+[Guid]::NewGuid().ToString('N'))
[void](New-Item -ItemType Directory -Path $temp)
$oldBundle = Join-Path $temp 'old'
$created = $false
try {
    Copy-Item -LiteralPath $bundlePath -Destination $oldBundle -Recurse
    $oldManifest = Join-Path $oldBundle 'payload/package-manifest.json'
    $m.source_commit = $oldCommit
    [IO.File]::WriteAllText($oldManifest,($m | ConvertTo-Json -Depth 10),[Text.UTF8Encoding]::new($false))
    $oldHash = Digest $oldManifest
    $baseline = Read-Fixture 'create'
    $created = $true
    & (Join-Path $oldBundle 'manage-install.ps1') -Action Install -Confirmed -ExpectedCommit $oldCommit -ExpectedManifestSha256 $oldHash
    Verify-Installed $oldPath $oldCommit $oldHash
    Run-Smoke $oldPath
    # Attempt installation with a changed file while retaining the original manifest.
    $target = Join-Path $bundlePath 'payload/PrivacyGuardian.exe'
    $original = [IO.File]::ReadAllBytes($target)
    try {
        $stream = [IO.File]::Open($target,[IO.FileMode]::Append)
        try { $stream.WriteByte(0) } finally { $stream.Dispose() }
        $refused = $false
        try { & (Join-Path $bundlePath 'manage-install.ps1') -Action Install -Confirmed -ExpectedCommit $SourceCommit -ExpectedManifestSha256 $newHash } catch { $refused = $true }
        if (-not $refused -or (Test-Path -LiteralPath $newPath)) { throw 'Tampered upgrade was not refused' }
    } finally { [IO.File]::WriteAllBytes($target,$original) }
    Verify-Installed $oldPath $oldCommit $oldHash
    if ((Read-Fixture 'check') -cne $baseline) { throw 'Vault changed after refused upgrade' }
    & (Join-Path $bundlePath 'manage-install.ps1') -Action Install -Confirmed -ExpectedCommit $SourceCommit -ExpectedManifestSha256 $newHash
    Verify-Installed $oldPath $oldCommit $oldHash
    Verify-Installed $newPath $SourceCommit $newHash
    Run-Smoke $newPath
    if ((Read-Fixture 'check') -cne $baseline) { throw 'Vault changed after side-by-side install' }
    & (Join-Path $bundlePath 'manage-install.ps1') -Action Uninstall -Confirmed -ExpectedCommit $SourceCommit -ExpectedManifestSha256 $newHash
    if (Test-Path -LiteralPath $newPath) { throw 'New installation not removed' }
    Verify-Installed $oldPath $oldCommit $oldHash
    Run-Smoke $oldPath
    if ((Read-Fixture 'check') -cne $baseline) { throw 'Vault changed after rollback' }
    & (Join-Path $oldBundle 'manage-install.ps1') -Action Uninstall -Confirmed -ExpectedCommit $oldCommit -ExpectedManifestSha256 $oldHash
    if ((Test-Path -LiteralPath $oldPath) -or (Read-Fixture 'check') -cne $baseline) { throw 'Final uninstall did not preserve vault' }
    Write-Host 'Synthetic side-by-side install, tamper refusal, rollback, uninstall and encrypted fixture checks passed.'
} finally {
    if ($created) {
        Remove-Item -LiteralPath (Join-Path $vault 'identity.key'),(Join-Path $vault 'identity.vault') -ErrorAction Stop
    }
    Remove-Item -LiteralPath $temp -Recurse -Force
}
