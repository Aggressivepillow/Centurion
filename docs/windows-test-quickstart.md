# Privacy Guardian v0.68.0 — owner synthetic test quickstart

Prepared December 15, 2026. This is the selected, already qualified standard portable desktop build, not a final real-data release. Use only a disposable Windows x64 VM or separate test account, with patched Windows, protected local storage and no existing Privacy Guardian vault. No administrator access, paid signing certificate or subscription is needed for portable testing. Do not disable endpoint protection or bypass a security warning. If Windows blocks launch, stop and investigate.

## 1. Obtain the exact files

- [Portable Windows ZIP](https://github.com/Aggressivepillow/privacy-guardian/actions/runs/49658860937/artifacts/16936485784)
- [Optional installation ZIP](https://github.com/Aggressivepillow/privacy-guardian/actions/runs/49658860937/artifacts/16936951750) — not needed for the first session.
- [Reviewed source commit](https://github.com/Aggressivepillow/privacy-guardian/tree/502fa30d8a785d1a171491d020eb5a67bf04a629) — obtain through a separately trusted GitHub checkout. The package_integrity verifier is standard-library-only at this commit; no application dependencies are required for this step. Use a trusted supported Python interpreter (the build uses 3.14.11). Do not trust a verifier supplied only with an unknown executable.

Artifact expiry or any hash mismatch: stop, do not substitute a different ZIP. Use the actual downloaded filename. The standard ZIP contains the older app-local CRT; the owner-local upgraded system-runtime path is optional and separate (windows-runtime-promotion.md), not an automatic modification.

## 2. Verify and extract

In a normal PowerShell window, set the actual ZIP path and run the following. These commands do not launch the app or install anything.

```powershell
$ErrorActionPreference = 'Stop'
$zip = (Resolve-Path -LiteralPath "$HOME\Downloads\PrivacyGuardian-Windows-x64.zip").Path
$commit = '502fa30d8a785d1a171491d020eb5a67bf04a629'
$manifest = 'f825651cf7adefbb18367bfbd330e6480541e4b00d6a1fec5ca3d5ce6b9d3352'
$expected = '5deee34511f8122ecb97ab17d22d38cc1dd52eebbf391b101648b8ed6c137543'
if ((Get-Item -LiteralPath $zip).Length -ne 28636366 -or (Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash.ToLowerInvariant() -cne $expected) { throw 'Archive mismatch; stop' }
$session = Join-Path $HOME ('PG-synthetic-'+[Guid]::NewGuid().ToString('N'))
$dest = Join-Path $session 'app'
$testRoot = Join-Path $session 'fictional-data'
if (Test-Path -LiteralPath $session) { throw 'Choose a fresh directory' }
New-Item -ItemType Directory -Path $session | Out-Null
Expand-Archive -LiteralPath $zip -DestinationPath $dest
if ((Get-FileHash -LiteralPath (Join-Path $dest 'package-manifest.json') -Algorithm SHA256).Hash.ToLowerInvariant() -cne $manifest) { throw 'Manifest mismatch; stop' }
```

In the same window, change directory to the separately trusted source checkout (not the extracted payload). Run:

```powershell
python -m privacy_guardian.package_integrity verify $dest --expected-commit $commit --expected-manifest-sha256 $manifest
if ($LASTEXITCODE -ne 0) { throw 'Package verification failed; stop' }
```

Require integrity_verified true, 120 files and the expected full commit/digest. signature_verified false is expected for this unsigned development package; it is not authenticated by a real publisher key.

## 3. First launch

Disconnect the disposable environment from the network after downloading and verifying the files. Do not enter real details, enable live browser/mail integrations, grant external consent, install a scheduled task or change the optional DPAPI full-key setting in the initial portable session.

```powershell
if (Test-Path -LiteralPath $testRoot) { throw 'Test root already exists; stop' }
Start-Process -FilePath (Join-Path $dest 'PrivacyGuardian.exe') -ArgumentList @('--root',('"' + $testRoot + '"'))
```

Keep the entire extracted app directory; the EXE is not standalone without its accompanying files. Use the same explicit test root to reopen the fictional vault. Keep the app offline throughout this initial test.

## 4. Record first-session results

Use a fictional identity (e.g. Test Example, test@example.invalid), a test-only passphrase, and no real phone, address, credentials, or broker listings. Leave external actions paused.

| Check | Expected result | Result |
|---|---|---|
| Q01 Launch | Window opens, readable dark theme, no errors | Not run |
| Q02 Navigation | All available pages open; no clipped controls | Not run |
| Q03 First-run vault | Fictional profile stored, external actions paused | Not run |
| Q04 Reopen | Wrong test passphrase rejected; correct one unlocks | Not run |
| Q05 Directory | Broker research and manual route information available offline | Not run |
| Q06 Review | Local fictional case/reminder recorded without contacting provider | Not run |
| Q07 Username | Fictional username can be edited and retained | Not run |
| Q08 Backup | Encrypted test backup; recovery inspection only, no overwrite | Not run |
| Q09 Pause | No external handoff or submission while paused | Not run |
| Q10 Exit | App closes cleanly; reopen with same explicit test root | Not run |

Record only ID, pass/fail/blocked, date and nonsensitive symptoms. If reporting a visual problem, use a screenshot of fictional data only. If a check requires a network connection or live provider, mark blocked and stop that check. No automatic third-party removal or real exposure verification is demonstrated by these tests.

## 5. Cleanup and subsequent tests

Close the application. Preserve nonsensitive test results outside the session, then remove only the specific PG-synthetic session directory after confirming the exact path and that it contains only the disposable app and fictional data. Do not delete a default vault or any unrelated folder. Do not reconnect or use the test profile for actual requests.

The installer, actual hourly/logon/reboot scheduled review, owner-local runtime qualification and real private signing key custody are separate later steps. See private-windows-acceptance.md, release-integrity.md and windows-runtime-promotion.md. Exact downloaded synthetic CI acceptance (49667398309), exact runtime qualification (49663496348), and synthetic signing rehearsal (49666568454) all passed. No human local test, actual publisher signature, native advisory closure, distribution rights or real-data approval is implied.
