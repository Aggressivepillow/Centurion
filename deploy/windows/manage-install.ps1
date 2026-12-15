# Per-user, versioned installation of the verified development package.
# Run from the extracted bundle, with the payload directory beside this script.
[CmdletBinding()]
param(
    [ValidateSet('Install','Uninstall')][string]$Action = 'Install',
    [switch]$Confirmed,
    [string]$ExpectedCommit,
    [string]$ExpectedManifestSha256
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
if (-not $Confirmed) { throw 'Review the unsigned package and use -Confirmed to proceed.' }
if ($ExpectedCommit -cnotmatch '^[a-f0-9]{40}$') { throw 'Use the full source commit SHA.' }
if ($ExpectedManifestSha256 -cnotmatch '^[a-f0-9]{64}$') { throw 'Use the full lowercase manifest SHA-256 from the trusted workflow summary.' }

function Assert-RegularTree([string]$Path) {
    $item = Get-Item -LiteralPath $Path -Force
    if (-not $item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw 'Invalid directory or reparse point.'
    }
    # Traverse each directory only after checking its attributes.
    $pending = [Collections.Generic.Stack[string]]::new()
    $pending.Push($item.FullName)
    while ($pending.Count -gt 0) {
        foreach ($child in Get-ChildItem -LiteralPath ($pending.Pop()) -Force) {
            if ($child.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Linked package entry rejected.' }
            if ($child.PSIsContainer) { $pending.Push($child.FullName) }
            else { $child }
        }
    }
}
function Verify-Payload([string]$Path) {
    $root = (Get-Item -LiteralPath $Path -Force).FullName.TrimEnd('\')
    $entries = @(Assert-RegularTree $root)
    $manifestPath = Join-Path $root 'package-manifest.json'
    $manifestItem = Get-Item -LiteralPath $manifestPath -Force
    if ($manifestItem.PSIsContainer -or ($manifestItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -or $manifestItem.Length -gt 8MB) {
        throw 'Invalid package manifest.'
    }
    $initialHash = (Get-FileHash -LiteralPath $manifestPath -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($initialHash -cne $ExpectedManifestSha256) { throw 'Unexpected package manifest digest.' }
    $manifest = Get-Content -LiteralPath $manifestPath -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($manifest.format -cne 'PG-PACKAGE-1' -or $manifest.version -cnotmatch '^[0-9]{1,6}\.[0-9]{1,6}\.[0-9]{1,6}$' -or $manifest.source_commit -cnotmatch '^[a-f0-9]{40}$') { throw 'Unsupported manifest.' }
    if ($manifest.source_commit -cne $ExpectedCommit) { throw 'Unexpected source commit.' }
    $known = [Collections.Generic.Dictionary[string,object]]::new([StringComparer]::OrdinalIgnoreCase)
    foreach ($property in $manifest.files.PSObject.Properties) {
        $name = $property.Name
        if ($name -match '[\\:*?"<>|\x00-\x1f]' -or $name -match '(^|/)\.{1,2}(/|$)' -or $name.StartsWith('/') -or $name.EndsWith('/') -or $name.Contains('//') -or $name -match '(^|/)[^/]*[. ](/|$)' -or $name -ieq 'package-manifest.json') { throw 'Unsafe package path.' }
        if ($property.Value.sha256 -cnotmatch '^[a-f0-9]{64}$' -or $property.Value.bytes -lt 0) { throw 'Invalid file inventory.' }
        foreach ($part in $name.Split('/')) {
            if ($part -match '^(CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³])(\.|$)') { throw 'Reserved Windows package name.' }
        }
        $known.Add($name,$property.Value)
    }
    if ($known.Count -gt 20000 -or -not $known.ContainsKey('PrivacyGuardian.exe')) { throw 'Invalid package inventory.' }
    foreach ($entry in $entries) {
        $rel = $entry.FullName.Substring($root.Length+1).Replace('\','/')
        if ($rel -ceq 'package-manifest.json') { continue }
        if (-not $known.ContainsKey($rel)) { throw 'Unexpected package file.' }
        $expected = $known[$rel]
        if ($entry.Length -ne $expected.bytes -or (Get-FileHash -LiteralPath $entry.FullName -Algorithm SHA256).Hash.ToLowerInvariant() -cne $expected.sha256) { throw 'Package integrity mismatch.' }
        [void]$known.Remove($rel)
    }
    if ($known.Count -ne 0) { throw 'Package files missing.' }
    if ((Get-FileHash -LiteralPath $manifestPath -Algorithm SHA256).Hash.ToLowerInvariant() -cne $initialHash) { throw 'Manifest changed during verification.' }
    return $manifest
}
$payload = Join-Path $PSScriptRoot 'payload'
$manifest = Verify-Payload $payload
$version = 'v'+$manifest.version+'-'+$manifest.source_commit.Substring(0,12)
$editionFile = Join-Path $payload 'browser-edition.txt'
if (Test-Path -LiteralPath $editionFile) {
    if ((Get-Content -LiteralPath $editionFile -Raw).Trim() -cne 'PG-BROWSER-EDITION-1') { throw 'Invalid browser edition marker.' }
    $version += '-browser'
}
$manifestHash = (Get-FileHash -LiteralPath (Join-Path $payload 'package-manifest.json') -Algorithm SHA256).Hash
$local = [Environment]::GetFolderPath('LocalApplicationData')
if (-not $local) { throw 'Local application directory unavailable.' }
$base = Join-Path $local 'PrivacyGuardian-Programs'
if (-not (Test-Path -LiteralPath $base)) { [void](New-Item -ItemType Directory -Path $base) }
$baseItem = Get-Item -LiteralPath $base -Force
if (-not $baseItem.PSIsContainer -or ($baseItem.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw 'Invalid install directory.' }
$dest = Join-Path $base $version
$programs = [Environment]::GetFolderPath('Programs')
if (-not $programs) { throw 'Start menu directory unavailable.' }
$shortcut = Join-Path $programs ('Privacy Guardian '+$version+'.lnk')
if ($Action -eq 'Install') {
    if (Test-Path -LiteralPath $dest) { throw 'This version is already installed. No overwrite performed.' }
    if (Test-Path -LiteralPath $shortcut) { throw 'Shortcut already exists. No overwrite performed.' }
    $stage = Join-Path $base ('.stage-'+[Guid]::NewGuid().ToString('N'))
    [void](New-Item -ItemType Directory -Path $stage)
    try {
        foreach ($entry in Get-ChildItem -LiteralPath $payload -Force) {
            Copy-Item -LiteralPath $entry.FullName -Destination $stage -Recurse -Force
        }
        $copied = Verify-Payload $stage
        if ($copied.source_commit -cne $manifest.source_commit -or $copied.version -cne $manifest.version -or (Get-FileHash -LiteralPath (Join-Path $stage 'package-manifest.json') -Algorithm SHA256).Hash -cne $manifestHash) { throw 'Staged package changed.' }
        # Same-parent move; no merge into an existing version.
        [IO.Directory]::Move($stage,$dest)
    } finally {
        if (Test-Path -LiteralPath $stage) { Remove-Item -LiteralPath $stage -Recurse -Force }
    }
    $shell = $null
    $link = $null
    try {
        $shell = New-Object -ComObject WScript.Shell
        $link = $shell.CreateShortcut($shortcut)
        $link.TargetPath = Join-Path $dest 'PrivacyGuardian.exe'
        $link.WorkingDirectory = $dest
        $link.Description = 'Privacy Guardian unsigned development build '+$version
        $link.Save()
    } finally {
        if ($null -ne $link) { [void][Runtime.InteropServices.Marshal]::FinalReleaseComObject($link) }
        if ($null -ne $shell) { [void][Runtime.InteropServices.Marshal]::FinalReleaseComObject($shell) }
    }
    Write-Output "Installed $version. Existing vaults and older versions unchanged."
} else {
    # Require the original matching package and intact installed payload.
    $installed = Verify-Payload $dest
    if ($installed.source_commit -cne $manifest.source_commit -or $installed.version -cne $manifest.version -or (Get-FileHash -LiteralPath (Join-Path $dest 'package-manifest.json') -Algorithm SHA256).Hash -cne $manifestHash) { throw 'Installed package does not match this bundle.' }
    # Remove the verified shortcut first. If it remains locked, preserve the
    # installed payload so the user can retry without reconstructing it.
    for ($attempt = 0; $attempt -lt 8; $attempt++) {
        if (-not (Test-Path -LiteralPath $shortcut)) { break }
        $shortcutItem = Get-Item -LiteralPath $shortcut -Force
        if ($shortcutItem.PSIsContainer -or ($shortcutItem.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw 'Invalid shortcut.' }
        $shell = $null
        $link = $null
        try {
            $shell = New-Object -ComObject WScript.Shell
            $link = $shell.CreateShortcut($shortcut)
            if ($link.TargetPath -ine (Join-Path $dest 'PrivacyGuardian.exe')) { throw 'Unexpected shortcut target.' }
        } finally {
            if ($null -ne $link) { [void][Runtime.InteropServices.Marshal]::FinalReleaseComObject($link) }
            if ($null -ne $shell) { [void][Runtime.InteropServices.Marshal]::FinalReleaseComObject($shell) }
        }
        try {
            Remove-Item -LiteralPath $shortcut -Force -ErrorAction Stop
            break
        } catch [System.IO.IOException] {
            if ($attempt -eq 7) { throw }
            Start-Sleep -Milliseconds 250
        }
    }
    if (Test-Path -LiteralPath $shortcut) { throw 'Shortcut remains; installed payload preserved. Retry after closing Explorer or the application.' }
    Remove-Item -LiteralPath $dest -Recurse -Force
    Write-Output "Removed program version $version only. Vault, preferences, and scheduled tasks retained."
}
