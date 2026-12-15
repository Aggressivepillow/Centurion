# Build-time inventory of native PE components, not a signature or CVE assessment.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$PackageRoot,
    [Parameter(Mandatory)][ValidatePattern('^[a-f0-9]{40}$')][string]$SourceCommit
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$root = (Resolve-Path -LiteralPath $PackageRoot).Path
$dest = Join-Path $root 'native-inventory.json'
if (Test-Path -LiteralPath $dest) { throw 'Native inventory already exists' }
$rootInfo = Get-Item -LiteralPath $root
if ($rootInfo.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Linked package root' }
$rows = @()
foreach ($file in (Get-ChildItem -LiteralPath $root -File -Recurse -Force | Sort-Object FullName)) {
    if ($file.Extension.ToLowerInvariant() -notin @('.exe','.dll','.pyd','.node','.ocx','.sys')) { continue }
    if ($file.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Linked native component' }
    $relative = [IO.Path]::GetRelativePath($root,$file.FullName).Replace('\','/')
    $before = $file.Length
    $hash = (Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
    $stream = [IO.File]::Open($file.FullName,[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::Read)
    try {
        $reader = [IO.BinaryReader]::new($stream)
        if ($stream.Length -lt 64 -or $reader.ReadUInt16() -ne 0x5A4D) { throw "Invalid MZ header: $relative" }
        $stream.Position = 60
        $offset = $reader.ReadUInt32()
        if ($offset -lt 64 -or $offset -gt ($stream.Length - 6)) { throw "Invalid PE offset: $relative" }
        $stream.Position = $offset
        if ($reader.ReadUInt32() -ne 0x00004550) { throw "Invalid PE signature: $relative" }
        $machine = '{0:x4}' -f $reader.ReadUInt16()
    } finally {
        $stream.Dispose()
    }
    $version = [Diagnostics.FileVersionInfo]::GetVersionInfo($file.FullName)
    $signature = Get-AuthenticodeSignature -LiteralPath $file.FullName
    $signer = $null
    if ($null -ne $signature.SignerCertificate) { $signer = $signature.SignerCertificate.Thumbprint }
    $after = Get-Item -LiteralPath $file.FullName
    if ($after.Length -ne $before -or (Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash.ToLowerInvariant() -ne $hash) {
        throw "Native component changed during inspection: $relative"
    }
    $rows += [ordered]@{
        path = $relative
        bytes = $before
        sha256 = $hash
        pe_machine = $machine
        file_version = $version.FileVersion
        product_version = $version.ProductVersion
        product_name = $version.ProductName
        authenticode_status = [string]$signature.Status
        signer_thumbprint = $signer
    }
    if ($rows.Count -gt 20000) { throw 'Too many native components' }
}
$main = @($rows | Where-Object { $_.path -ceq 'PrivacyGuardian.exe' })
if ($main.Count -ne 1 -or $main[0].pe_machine -ne '8664') { throw 'Expected x64 PrivacyGuardian.exe' }
$result = [ordered]@{
    format = 'PG-NATIVE-INVENTORY-1'
    source_commit = $SourceCommit
    scope = 'selected native PE extensions; version resources and Authenticode status are observations only'
    components = @($rows)
}
$json = $result | ConvertTo-Json -Depth 6
[IO.File]::WriteAllText($dest,$json+[Environment]::NewLine,[Text.UTF8Encoding]::new($false))
Write-Host "Inventoried $($rows.Count) native PE components."
