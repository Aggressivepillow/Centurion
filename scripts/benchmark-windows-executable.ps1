# Offline packaged executable benchmark. Disposable synthetic directory only.
[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$Executable,
    [Parameter(Mandatory=$true)][ValidateSet('desktop','browser')][string]$Edition,
    [Parameter(Mandatory=$true)][ValidatePattern('^[a-f0-9]{40}$')][string]$SourceCommit,
    [Parameter(Mandatory=$true)][string]$OutputPath
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
if ($env:OS -ne 'Windows_NT') { throw 'Windows required.' }
$exe = (Resolve-Path -LiteralPath $Executable).Path
if ((Split-Path -Leaf $exe) -cne 'PrivacyGuardian.exe') { throw 'Select packaged PrivacyGuardian.exe.' }
if (Test-Path -LiteralPath $OutputPath) { throw 'Output already exists.' }

function Measure-Run([string]$ArgumentLine) {
    $watch = [Diagnostics.Stopwatch]::StartNew()
    $p = Start-Process -FilePath $exe -ArgumentList $ArgumentLine -PassThru -WorkingDirectory (Split-Path -Parent $exe)
    $sampledPeak = [long]0
    $sampledCpu = [double]0
    $samples = 0
    try {
        while (-not $p.HasExited) {
            if ($watch.Elapsed.TotalSeconds -gt 90) {
                $p.Kill()
                $p.WaitForExit()
                throw 'Executable benchmark timed out.'
            }
            try {
                $p.Refresh()
                if (-not $p.HasExited) {
                    $working = $p.WorkingSet64
                    $cpu = $p.TotalProcessorTime.TotalSeconds
                    $sampledPeak = [Math]::Max($sampledPeak, $working)
                    $sampledCpu = [Math]::Max($sampledCpu, $cpu)
                    $samples++
                }
            } catch [System.InvalidOperationException] {
                if (-not $p.HasExited) { throw }
            }
            Start-Sleep -Milliseconds 20
        }
        $p.WaitForExit()
        $watch.Stop()
        if ($p.ExitCode -ne 0) { throw "Executable benchmark exit code: $($p.ExitCode)" }
        return [ordered]@{
            wall_seconds = [Math]::Round($watch.Elapsed.TotalSeconds, 6)
            sampled_peak_working_set_bytes = $(if ($samples -gt 0) { $sampledPeak } else { $null })
            sampled_cpu_seconds = $(if ($samples -gt 0) { [Math]::Round($sampledCpu, 6) } else { $null })
            process_samples = $samples
        }
    } finally {
        if (-not $p.HasExited) { $p.Kill(); $p.WaitForExit() }
        $p.Dispose()
    }
}
function Summarize([object[]]$Samples) {
    $times = @($Samples | ForEach-Object { $_.wall_seconds } | Sort-Object)
    $memory = @($Samples | Where-Object { $_.process_samples -gt 0 } | ForEach-Object { $_.sampled_peak_working_set_bytes })
    return [ordered]@{
        samples = $Samples
        median_wall_seconds = $times[1]
        max_sampled_working_set_bytes = $(if ($memory.Count -gt 0) { ($memory | Measure-Object -Maximum).Maximum } else { $null })
    }
}
$root = Join-Path ([IO.Path]::GetTempPath()) ('pg-exe-benchmark-'+[Guid]::NewGuid().ToString('N'))
[void](New-Item -ItemType Directory -Path $root)
try {
    # Initialize only disposable operational databases, no identity vault or credentials.
    python -c "import sys; from privacy_guardian.desktop_core import DesktopCore; DesktopCore(sys.argv[1])" $root
    if ($LASTEXITCODE -ne 0) { throw 'Synthetic initialization failed.' }
    $measurements = [ordered]@{}
    $measurements.gui_smoke = Summarize @(1..3 | ForEach-Object { Measure-Run '--smoke-test' })
    $measurements.locked_review = Summarize @(1..3 | ForEach-Object { Measure-Run ('--review-once --root "'+$root+'"') })
    $snapshot = Get-Content -LiteralPath (Join-Path $root 'review-status.json') -Raw | ConvertFrom-Json
    if ($snapshot.status -cne 'ok' -or $snapshot.total -ne 0 -or $snapshot.authorization_checked -ne $false) { throw 'Unexpected locked-review result.' }
    if ((Test-Path -LiteralPath (Join-Path $root 'identity.vault')) -or (Test-Path -LiteralPath (Join-Path $root 'oauth.vault'))) { throw 'Unexpected private store creation.' }
    $measurements.dpapi_smoke = Summarize @(1..3 | ForEach-Object { Measure-Run '--dpapi-smoke-test' })
    if ($Edition -eq 'browser') {
        $measurements.browser_smoke = Summarize @(1..3 | ForEach-Object { Measure-Run '--browser-smoke-test' })
    }
    $result = [ordered]@{
        format = 'PG-EXECUTABLE-PERFORMANCE-1'
        source_commit = $SourceCommit
        edition = $Edition
        operating_system = 'Windows'
        mode = 'synthetic_only'
        external_actions = 0
        measurements = $measurements
        locked_review_verified = $true
    }
    $json = $result | ConvertTo-Json -Depth 8
    # Exclusive creation prevents replacing an existing report.
    $stream = [IO.File]::Open($ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputPath),[IO.FileMode]::CreateNew)
    try {
        $bytes = [Text.UTF8Encoding]::new($false).GetBytes($json+[Environment]::NewLine)
        $stream.Write($bytes,0,$bytes.Length)
    } finally { $stream.Dispose() }
    Write-Output $json
    if ($env:GITHUB_STEP_SUMMARY) {
        "## Packaged executable performance ($Edition)" | Add-Content -LiteralPath $env:GITHUB_STEP_SUMMARY
        "| Operation | Median wall seconds | Max sampled working set bytes |" | Add-Content -LiteralPath $env:GITHUB_STEP_SUMMARY
        "|---|---:|---:|" | Add-Content -LiteralPath $env:GITHUB_STEP_SUMMARY
        foreach ($key in $measurements.Keys) {
            $m = $measurements[$key]
            "| $key | $($m.median_wall_seconds) | $($m.max_sampled_working_set_bytes) |" | Add-Content -LiteralPath $env:GITHUB_STEP_SUMMARY
        }
    }
} finally {
    Remove-Item -LiteralPath $root -Recurse -Force
}
