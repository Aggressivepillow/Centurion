# Diagnostic only. No installation or execution of downloaded or packaged binaries.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$PackageRoot,
    [Parameter(Mandatory)][string]$OutputPath
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
if ($env:GITHUB_ACTIONS -ne 'true' -or $env:RUNNER_OS -ne 'Windows') { throw 'Windows CI only' }
if (Test-Path -LiteralPath $OutputPath) { throw 'Output already exists' }
$root = (Resolve-Path -LiteralPath $PackageRoot).Path
$inventory = Get-Content -LiteralPath (Join-Path $root 'native-inventory.json') -Raw | ConvertFrom-Json
if ($inventory.format -cne 'PG-NATIVE-INVENTORY-1' -or $inventory.source_commit -cne 'd081b1f3153f84caf21cc1686bed5f4b99b36e53') { throw 'Unexpected native inventory' }
$runtime = Get-Content -LiteralPath (Join-Path $root 'runtime-evidence.json') -Raw | ConvertFrom-Json
function Read-Version([string]$Path) {
    $v = [Diagnostics.FileVersionInfo]::GetVersionInfo($Path)
    return [version]::new($v.FileMajorPart,$v.FileMinorPart,$v.FileBuildPart,$v.FilePrivatePart)
}
function Read-Signature([string]$Path) {
    $sig = Get-AuthenticodeSignature -LiteralPath $Path
    $name = $null
    $thumb = $null
    if ($null -ne $sig.SignerCertificate) {
        $name = $sig.SignerCertificate.GetNameInfo([Security.Cryptography.X509Certificates.X509NameType]::SimpleName,$false)
        $thumb = $sig.SignerCertificate.Thumbprint
    }
    return [ordered]@{ status = [string]$sig.Status; signer = $name; thumbprint = $thumb }
}
$download = Join-Path $env:RUNNER_TEMP ('pg-vcredist-'+[Guid]::NewGuid().ToString('N')+'.exe')
$url = 'https://aka.ms/vc14/vc_redist.x64.exe'
try {
    Invoke-WebRequest -Uri $url -OutFile $download -MaximumRedirection 5 -TimeoutSec 120
    $file = Get-Item -LiteralPath $download
    if ($file.Length -lt 1000000 -or $file.Length -gt 100MB) { throw 'Unexpected installer size' }
    $hash = (Get-FileHash -LiteralPath $download -Algorithm SHA256).Hash.ToLowerInvariant()
    $sig = Read-Signature $download
    if ($sig.status -cne 'Valid' -or $sig.signer -cne 'Microsoft Corporation') { throw 'Microsoft installer signature verification failed' }
    $latest = Read-Version $download
    if ($latest.Major -ne 14 -or $latest.Minor -lt 0) { throw 'Unexpected redistributable version' }
    $rows = @()
    foreach ($name in @('vcruntime140.dll','vcruntime140_1.dll')) {
        $matches = @($inventory.components | Where-Object { [IO.Path]::GetFileName($_.path) -ieq $name })
        if ($matches.Count -ne 1 -or $matches[0].pe_machine -cne '8664') { throw "Expected one x64 component: $name" }
        $row = $matches[0]
        $p = Join-Path $root $row.path
        $actual = (Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash.ToLowerInvariant()
        if ($actual -cne $row.sha256) { throw 'Native file identity mismatch' }
        $version = Read-Version $p
        $comparison = if ($version -lt $latest) { 'older_than_installer' } elseif ($version -gt $latest) { 'newer_than_installer' } else { 'same_version_number' }
        $rows += [ordered]@{ path=$row.path; sha256=$actual; file_version=[string]$version; signature=(Read-Signature $p); comparison=$comparison }
    }
    if ((Get-FileHash -LiteralPath $download -Algorithm SHA256).Hash.ToLowerInvariant() -cne $hash) { throw 'Installer changed during inspection' }
    $result = [ordered]@{
        format = 'PG-VC-RUNTIME-REVIEW-1'
        checked_at = [DateTime]::UtcNow.ToString('o')
        package_commit = $inventory.source_commit
        source_url = $url
        redistributable = [ordered]@{file_version=[string]$latest;sha256=$hash;bytes=$file.Length;signature=$sig}
        bundled = $rows
        sqlite_compile_options = @($runtime.sqlite.compile_options | Where-Object { $_ -like 'COMPILER=*' })
        installer_executed = $false
        advisory_review_complete = $false
        production_approved = $false
        scope = 'Installer file-version comparison only; not extracted DLL comparison, compiler compatibility proof or advisory clearance.'
    }
    $result | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $OutputPath -Encoding utf8
} finally {
    if (Test-Path -LiteralPath $download) { Remove-Item -LiteralPath $download -Force }
}
