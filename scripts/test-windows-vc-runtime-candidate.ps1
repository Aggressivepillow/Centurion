# CI-only synthetic qualification; never install a redistributable or publish a candidate executable.
[CmdletBinding()]
param([Parameter(Mandatory)][string]$PackageRoot,[Parameter(Mandatory)][string]$EvidenceRoot,
    [ValidatePattern('^[a-f0-9]{40}$')][string]$ExpectedCommit='d081b1f3153f84caf21cc1686bed5f4b99b36e53',
    [ValidatePattern('^[a-f0-9]{64}$')][string]$ExpectedManifest='17d83be246251d5d4469412e4f89729c72f30c5e714362a11085100389f2f662',
    [switch]$MeasureLoadedModules,[switch]$IntegratedQualification,[switch]$BrowserEdition)
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
if ($env:GITHUB_ACTIONS -ne 'true' -or $env:RUNNER_OS -ne 'Windows') { throw 'Windows CI only' }
$root=(Resolve-Path -LiteralPath $PackageRoot).Path
if ($IntegratedQualification -and -not $MeasureLoadedModules) { throw 'Measured modules required for integration' }
if ($BrowserEdition -and -not $IntegratedQualification) { throw 'Browser integration requires integrated qualification' }
if (Test-Path -LiteralPath $EvidenceRoot) { throw 'Fresh evidence directory required' }
$null=New-Item -ItemType Directory -Path $EvidenceRoot
$evidence=(Resolve-Path -LiteralPath $EvidenceRoot).Path
python -m privacy_guardian.package_integrity verify $root --expected-commit $ExpectedCommit --expected-manifest-sha256 $ExpectedManifest
if ($LASTEXITCODE -ne 0) { throw 'Baseline verification failed' }
$inventory=Get-Content -LiteralPath (Join-Path $root 'native-inventory.json') -Raw | ConvertFrom-Json
$minimum=[version]'14.52.37025.0'
$vswhere=Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio/Installer/vswhere.exe'
$vs=(& $vswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath | Select-Object -First 1)
if (-not $vs) { throw 'Visual Studio toolchain unavailable' }
$redist=Join-Path $vs 'VC/Redist/MSVC'
function Read-Version([string]$p) {
    $v=[Diagnostics.FileVersionInfo]::GetVersionInfo($p)
    return [version]::new($v.FileMajorPart,$v.FileMinorPart,$v.FileBuildPart,$v.FilePrivatePart)
}
function Inspect-Signer([string]$Path,[string]$Role) {
    $sig=Get-AuthenticodeSignature -LiteralPath $Path
    $cert=$sig.SignerCertificate
    $chainRows=@()
    $chainStatus=@()
    $chainBuilt=$false
    $subject=$null
    $issuer=$null
    $simpleName=$null
    $thumbprint=$null
    if ($null -ne $cert) {
        $subject=$cert.Subject
        $issuer=$cert.Issuer
        $simpleName=$cert.GetNameInfo([Security.Cryptography.X509Certificates.X509NameType]::SimpleName,$false)
        $thumbprint=$cert.Thumbprint
        $chain=[Security.Cryptography.X509Certificates.X509Chain]::new()
        try {
            $chain.ChainPolicy.RevocationMode=[Security.Cryptography.X509Certificates.X509RevocationMode]::Offline
            $chain.ChainPolicy.UrlRetrievalTimeout=[TimeSpan]::FromSeconds(5)
            $chainBuilt=$chain.Build($cert)
            $chainStatus=@($chain.ChainStatus | ForEach-Object { [string]$_.Status })
            foreach ($element in $chain.ChainElements) {
                $chainRows += [ordered]@{subject=$element.Certificate.Subject;issuer=$element.Certificate.Issuer;thumbprint=$element.Certificate.Thumbprint}
            }
        } finally { $chain.Dispose() }
    }
    return [ordered]@{
        role=$Role; name=[IO.Path]::GetFileName($Path); file_version=[string](Read-Version $Path)
        sha256=(Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
        authenticode_status=[string]$sig.Status; signature_type=[string]$sig.SignatureType
        simple_name=$simpleName; subject=$subject; issuer=$issuer; thumbprint=$thumbprint
        offline_chain_built=$chainBuilt; offline_chain_status=$chainStatus; chain=$chainRows
    }
}
# Exact observed candidate pair, restricted to this diagnostic. No general publisher expansion.
$pins=@{
    'vcruntime140.dll'='eb1ee979bf02324712346e5bdbfc59c785388bc50d18cc2688aae4b0734915a0'
    'vcruntime140_1.dll'='a14b4a42a2c6df04d6d53a8340816023d953406f7f3d94996c7cab30c414ff63'
}
function Read-Verified([string]$p,[bool]$isCandidate=$false) {
    $s=Get-AuthenticodeSignature -LiteralPath $p
    if ($s.Status -ne 'Valid' -or $null -eq $s.SignerCertificate) { throw "Untrusted runtime: $p" }
    $n=$s.SignerCertificate.GetNameInfo([Security.Cryptography.X509Certificates.X509NameType]::SimpleName,$false)
    if ($isCandidate) {
        $name=[IO.Path]::GetFileName($p).ToLowerInvariant()
        $digest=(Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash.ToLowerInvariant()
        if (-not $pins.ContainsKey($name) -or $digest -cne $pins[$name] -or (Read-Version $p) -ne [version]'14.52.37029.0') { throw 'Unreviewed candidate binary' }
        if ($n -cne 'Microsoft Windows Software Compatibility Publisher' -or $s.SignerCertificate.Thumbprint -cne 'FD696F80D310D74E24DCE1F5120B8C00C67DE42A' -or [string]$s.SignatureType -cne 'Authenticode') { throw 'Unexpected candidate certificate' }
        if ($s.SignerCertificate.Issuer -cne 'CN=Microsoft Windows Third Party Component CA 2013, O=Microsoft Corporation, L=Redmond, S=Washington, C=US') { throw 'Unexpected candidate issuer' }
        $chain=[Security.Cryptography.X509Certificates.X509Chain]::new()
        try {
            $chain.ChainPolicy.RevocationMode=[Security.Cryptography.X509Certificates.X509RevocationMode]::Offline
            $chain.ChainPolicy.UrlRetrievalTimeout=[TimeSpan]::FromSeconds(5)
            $built=$chain.Build($s.SignerCertificate)
            $elements=@($chain.ChainElements | ForEach-Object { $_.Certificate.Thumbprint })
            if ($elements.Count -ne 3 -or $elements[0] -cne 'FD696F80D310D74E24DCE1F5120B8C00C67DE42A' -or $elements[1] -cne '2F5540201B5799E6A3E2131C3D05753D23879FE0' -or $elements[2] -cne '8F43288AD272F3103B6FB1428485EA3014C0BCFE') { throw 'Unexpected candidate certificate chain' }
            # The existing valid Windows Authenticode check is mandatory. Supplementary offline chain
            # retrieval may lack revocation information; reject all other chain errors. No release approval.
            $allowed=[Security.Cryptography.X509Certificates.X509ChainStatusFlags]::RevocationStatusUnknown -bor [Security.Cryptography.X509Certificates.X509ChainStatusFlags]::OfflineRevocation
            foreach ($status in $chain.ChainStatus) {
                if (($status.Status -band (-bnot $allowed)) -ne 0) { throw "Unexpected certificate chain error: $($status.Status)" }
            }
        } finally { $chain.Dispose() }
    } elseif ($n -cnotin @('Microsoft Corporation','Microsoft Windows')) { throw 'Unexpected baseline runtime signer' }
    $stream=[IO.File]::OpenRead($p)
    try {
        $reader=[IO.BinaryReader]::new($stream)
        if ($reader.ReadUInt16() -ne 0x5A4D) { throw 'Invalid MZ' }
        $stream.Position=60
        $off=$reader.ReadUInt32()
        if ($off -lt 64 -or $off -gt ($stream.Length-6)) { throw 'Invalid PE offset' }
        $stream.Position=$off
        if ($reader.ReadUInt32() -ne 0x4550 -or $reader.ReadUInt16() -ne 0x8664) { throw 'Expected x64 PE' }
    } finally { $stream.Dispose() }
    return [ordered]@{version=[string](Read-Version $p);sha256=(Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash.ToLowerInvariant();signer=$n;thumbprint=$s.SignerCertificate.Thumbprint}
}
$dirs=@(Get-ChildItem -LiteralPath $redist -Directory | Where-Object { $_.Name -match '^14\.[0-9]+\.[0-9]+$' } | Sort-Object { [version]$_.Name } -Descending)
$selected=$null
foreach ($dir in $dirs) {
    $arch=Join-Path $dir.FullName 'x64'
    if (-not (Test-Path -LiteralPath $arch)) { continue }
    foreach ($crt in @(Get-ChildItem -LiteralPath $arch -Directory | Where-Object { $_.Name -like 'Microsoft.VC*.CRT' })) {
        $a=Join-Path $crt.FullName 'vcruntime140.dll'
        $b=Join-Path $crt.FullName 'vcruntime140_1.dll'
        if ((Test-Path -LiteralPath $a) -and (Test-Path -LiteralPath $b) -and (Read-Version $a) -ge $minimum -and (Read-Version $a) -eq (Read-Version $b)) {
            $selected=$crt.FullName;break
        }
    }
    if ($selected) { break }
}
if (-not $selected) { throw 'Matching current app-local CRT pair unavailable; do not use System32 or arbitrary downloads' }
# Inspect the complete selected pair and baseline before any candidate copy or execution.
# This is diagnostic evidence, not an expanded trust policy.
$observations=@()
foreach ($name in @('vcruntime140.dll','vcruntime140_1.dll')) {
    $matches=@($inventory.components | Where-Object { [IO.Path]::GetFileName($_.path) -ieq $name })
    if ($matches.Count -ne 1) { throw 'Unexpected baseline runtime set' }
    $observations+=Inspect-Signer (Join-Path $root $matches[0].path) 'baseline'
    $observations+=Inspect-Signer (Join-Path $selected $name) 'candidate'
}
$report=[ordered]@{format='PG-VC-SIGNER-OBSERVATION-1';source_directory=$selected;observations=$observations;candidate_executed=$false;production_approved=$false;scope='Preflight observations only; offline chain status is not a substitute for Authenticode verification.'}
$report | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath (Join-Path $evidence 'signer-observations.json') -Encoding utf8
Get-Content -LiteralPath (Join-Path $evidence 'signer-observations.json')

$candidate=Join-Path $env:RUNNER_TEMP ('pg-vc-candidate-'+[Guid]::NewGuid().ToString('N'))
$fixture=Join-Path $env:RUNNER_TEMP ('pg-sqlite-fixture-'+[Guid]::NewGuid().ToString('N'))
function Run-Checked([string]$exe,[string[]]$arguments) {
    $p=Start-Process -FilePath $exe -ArgumentList $arguments -Wait -PassThru
    if ($p.ExitCode -ne 0) { throw "Synthetic executable check failed: $($p.ExitCode)" }
}
try {
    Copy-Item -LiteralPath $root -Destination $candidate -Recurse
    $rows=@()
    foreach ($name in @('vcruntime140.dll','vcruntime140_1.dll')) {
        $matches=@($inventory.components | Where-Object { [IO.Path]::GetFileName($_.path) -ieq $name })
        if ($matches.Count -ne 1) { throw 'Unexpected baseline runtime set' }
        $row=$matches[0]
        $old=Join-Path $root $row.path
        $new=Join-Path $selected $name
        $target=Join-Path $candidate $row.path
        $before=Read-Verified $old
        $after=Read-Verified $new $true
        if ($before.sha256 -cne $row.sha256 -or [version]$after.version -lt $minimum) { throw 'Runtime identity/version mismatch' }
        Copy-Item -LiteralPath $new -Destination $target -Force
        if ((Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash.ToLowerInvariant() -cne $after.sha256) { throw 'Copy mismatch' }
        $rows+=[ordered]@{path=$row.path;baseline=$before;candidate=$after}
    }
    $baseExe=Join-Path $root 'PrivacyGuardian.exe'
    $candidateExe=Join-Path $candidate 'PrivacyGuardian.exe'
    $baseEvidence=Join-Path $evidence 'baseline-runtime.json'
    $candidateEvidence=Join-Path $evidence 'candidate-runtime.json'
    Run-Checked $baseExe @('--runtime-evidence',('"'+$baseEvidence+'"'))
    Run-Checked $candidateExe @('--runtime-evidence',('"'+$candidateEvidence+'"'))
    python -c "import json,sys; assert json.load(open(sys.argv[1],encoding='utf-8'))==json.load(open(sys.argv[2],encoding='utf-8'))" $baseEvidence $candidateEvidence
    if ($LASTEXITCODE -ne 0) { throw 'Unexpected measured runtime difference' }
    if ($MeasureLoadedModules) {
        foreach ($pair in @(@($baseExe,$root,'baseline'),@($candidateExe,$candidate,'candidate'))) {
            $output=Join-Path $evidence ($pair[2]+'-loaded-native.json')
            Run-Checked $pair[0] @('--loaded-native-evidence',('"'+$output+'"'))
            Get-Content -LiteralPath $output
            python -c "import json,sys,hashlib; from pathlib import Path; from privacy_guardian.loaded_native_evidence import NAMES,verify; root=Path(sys.argv[1])/'_internal'; verify(json.load(open(sys.argv[2],encoding='utf-8')),{name:hashlib.sha256((root/name).read_bytes()).hexdigest() for name in NAMES})" $pair[1] $output
            if ($LASTEXITCODE -ne 0) { throw 'Actual loaded module verification failed' }
        }
    }
    Run-Checked $candidateExe @('--smoke-test')
    Run-Checked $candidateExe @('--dpapi-smoke-test')
    if ($IntegratedQualification) {
        # Validate actual combined runtime in isolated frozen smoke processes.
        $modes=@('--smoke-test','--dpapi-smoke-test')
        if ($BrowserEdition) { $modes+= '--browser-smoke-test' }
        foreach ($mode in $modes) {
            $out=Join-Path $evidence ('combined-libffi-'+$mode.TrimStart('-')+'.json')
            Run-Checked $candidateExe @($mode,'--libffi-evidence',('"'+$out+'"'))
            $m=Get-Content -LiteralPath $out -Raw | ConvertFrom-Json
            if ($m.format -cne 'PG-LIBFFI-PACKAGED-MEASURED-1' -or $m.before.sha256 -cne '8d2eb225d0daf7af3e59cfc53f57c7af0490020daf84d6770f39238ccb4d6297' -or $m.after.sha256 -cne $m.before.sha256 -or -not $m.before.app_local -or -not $m.after.app_local) { throw 'Combined libffi evidence mismatch' }
        }
        # Rebuild manifest and inventories for the actual modified candidate, not the baseline.
        foreach ($metadata in @('package-manifest.json','native-inventory.json','native-imports.json','native-provenance.json')) {
            $path=Join-Path $candidate $metadata
            if (Test-Path -LiteralPath $path) { Remove-Item -LiteralPath $path -Force }
        }
        if ($BrowserEdition) { Set-Content -LiteralPath (Join-Path $candidate 'browser-edition.txt') -Value 'PG-BROWSER-EDITION-1' -Encoding ascii }
        ./scripts/inventory-windows-native.ps1 -PackageRoot $candidate -SourceCommit $ExpectedCommit
        python -m scripts.native_pe_imports $candidate $ExpectedCommit
        if ($LASTEXITCODE -ne 0) { throw 'Candidate import inventory failed' }
        python -m scripts.native_provenance $candidate $ExpectedCommit --require-upgraded-libffi
        if ($LASTEXITCODE -ne 0) { throw 'Candidate provenance failed' }
        python -m privacy_guardian.package_integrity create $candidate $ExpectedCommit
        if ($LASTEXITCODE -ne 0) { throw 'Candidate manifest generation failed' }
        $candidateHash=(Get-FileHash -LiteralPath (Join-Path $candidate 'package-manifest.json') -Algorithm SHA256).Hash.ToLowerInvariant()
        python -m privacy_guardian.package_integrity verify $candidate --expected-commit $ExpectedCommit --expected-manifest-sha256 $candidateHash
        if ($LASTEXITCODE -ne 0) { throw 'Candidate manifest verification failed' }
        $bundle=Join-Path $env:RUNNER_TEMP ('pg-combined-bundle-'+[Guid]::NewGuid().ToString('N'))
        try {
            New-Item -ItemType Directory -Path $bundle | Out-Null
            Copy-Item -LiteralPath deploy/windows/manage-install.ps1 -Destination $bundle
            Copy-Item -LiteralPath $candidate -Destination (Join-Path $bundle 'payload') -Recurse
            # The scheduler fixture requires an absent default data root;
            # the installer lifecycle fixture requires an existing empty root.
            # Run the scheduler first, then create only a directory owned by this test.
            $lifecycleRoot=Join-Path $HOME '.privacy-guardian'
            if (Test-Path -LiteralPath $lifecycleRoot) { throw 'Expected absent disposable runner data root before lifecycle qualification' }
            if (-not $BrowserEdition) { ./scripts/test-windows-scheduled-review.ps1 -Executable $candidateExe }
            if (Test-Path -LiteralPath $lifecycleRoot) { throw 'Scheduler did not leave fresh runner state' }
            $createdLifecycleRoot=$false
            try {
                New-Item -ItemType Directory -Path $lifecycleRoot -ErrorAction Stop | Out-Null
                $createdLifecycleRoot=$true
                ./scripts/test-windows-install-lifecycle.ps1 -Bundle $bundle -SourceCommit $ExpectedCommit
            } finally {
                if ($createdLifecycleRoot) {
                    # Do not recursively remove an unexpected or nonempty data root.
                    $remaining=@(Get-ChildItem -LiteralPath $lifecycleRoot -Force)
                    if ($remaining.Count -ne 0) { throw 'Installer lifecycle left unexpected fixture data' }
                    Remove-Item -LiteralPath $lifecycleRoot -ErrorAction Stop
                }
            }
            $edition=if ($BrowserEdition) { 'browser' } else { 'desktop' }
            ./scripts/benchmark-windows-executable.ps1 -Executable $candidateExe -Edition $edition -SourceCommit $ExpectedCommit -OutputPath (Join-Path $evidence 'combined-performance.json')
            Copy-Item -LiteralPath (Join-Path $candidate 'native-inventory.json') -Destination (Join-Path $evidence 'combined-native-inventory.json')
            Copy-Item -LiteralPath (Join-Path $candidate 'native-imports.json') -Destination (Join-Path $evidence 'combined-native-imports.json')
            Copy-Item -LiteralPath (Join-Path $candidate 'package-manifest.json') -Destination (Join-Path $evidence 'combined-package-manifest.json')
            [ordered]@{format='PG-COMBINED-CRT-QUALIFICATION-1';edition=$edition;source_commit=$ExpectedCommit;manifest_sha256=$candidateHash;installer_lifecycle_passed=$true;scheduled_review_passed=(-not $BrowserEdition);production_approved=$false;redistribution_authorized=$false} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $evidence 'combined-result.json') -Encoding utf8
        } finally { if (Test-Path -LiteralPath $bundle) { Remove-Item -LiteralPath $bundle -Recurse -Force } }
    }
    Run-Checked $baseExe @('--sqlite-candidate-fixture','create','--root',('"'+$fixture+'"'))
    Run-Checked $candidateExe @('--sqlite-candidate-fixture','upgrade','--root',('"'+$fixture+'"'))
    Run-Checked $baseExe @('--sqlite-candidate-fixture','rollback','--root',('"'+$fixture+'"'))
    Run-Checked $candidateExe @('--sqlite-candidate-fixture','verify','--root',('"'+$fixture+'"'))
    python -m privacy_guardian.package_integrity verify $root --expected-commit $ExpectedCommit --expected-manifest-sha256 $ExpectedManifest
    if ($LASTEXITCODE -ne 0) { throw 'Baseline changed' }
    $result=[ordered]@{format='PG-VC-CANDIDATE-1';minimum_version=[string]$minimum;source_directory=$selected;components=$rows;synthetic_roundtrip_passed=$true;installer_executed=[bool]$IntegratedQualification;production_approved=$false;advisory_review_complete=$false;loaded_module_verification_passed=[bool]$MeasureLoadedModules;scope='Signed app-local toolchain DLLs and synthetic smoke; loaded module evidence only when explicitly requested.'}
    $result | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $evidence 'result.json') -Encoding utf8
    Get-Content -LiteralPath (Join-Path $evidence 'result.json')
} finally {
    python -m privacy_guardian.package_integrity verify $root --expected-commit $ExpectedCommit --expected-manifest-sha256 $ExpectedManifest
    if ($LASTEXITCODE -ne 0) { throw 'Baseline changed during qualification' }
    if (Test-Path -LiteralPath $fixture) { Remove-Item -LiteralPath $fixture -Recurse -Force }
    if (Test-Path -LiteralPath $candidate) { Remove-Item -LiteralPath $candidate -Recurse -Force }
}
