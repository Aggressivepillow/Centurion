# Centurion v0.68.0 — owner synthetic test quickstart

> **Historical record.** The build named here is from December 2026 testing. Use the newest [Release](https://github.com/Aggressivepillow/Centurion/releases/latest) instead, see [one-folder updates](one-folder-updates.md).

Updated December 18, 2026 for source commit dcc236e (remembers the light/dark choice between launches, and adds automated owner checks: the one-command script now also runs Q01–Q10, E01–E11 and L01–L04 inside the app as step S03, on top of research leads, letter law, the full profile editor and owner automation, with scheduled discovery, backups and auto-send all off by default). This is the selected standard portable desktop build for synthetic owner testing, not a final real-data release. It replaces the 26dd0f0, 2ad251e, 33640e5, 016f9a1 and 502fa30 references; do not mix files or digests between the two. Use only a disposable Windows x64 VM or separate test account, with patched Windows, protected local storage and no existing Centurion vault. No administrator access, paid signing certificate or subscription is needed for portable testing. Do not disable endpoint protection or bypass a security warning. If Windows blocks launch, stop and investigate.

## 1. Obtain the exact files

- [Portable Windows ZIP](https://github.com/Aggressivepillow/Centurion/actions/runs/50349399913/artifacts/17249638668)
- [Optional installation ZIP](https://github.com/Aggressivepillow/Centurion/actions/runs/50349399913/artifacts/17250009841) — not needed for the first session.
- [Reviewed source commit](https://github.com/Aggressivepillow/Centurion/tree/dcc236e41b53f4b6bc4df8a1a5ea6e3a6761dc80) — obtain through a separately trusted GitHub checkout. The package_integrity verifier is standard-library-only at this commit; no application dependencies are required for this step. Use a trusted supported Python interpreter (the build uses 3.14.11). Do not trust a verifier supplied only with an unknown executable.

Artifacts expire on 2027-01-01 UTC. Artifact expiry or any hash mismatch: stop, do not substitute a different ZIP. Use the actual downloaded filename. The standard ZIP contains the older app-local CRT; the owner-local upgraded system-runtime path is optional and separate (windows-runtime-promotion.md), not an automatic modification.

## 2. Verify and extract

In a normal PowerShell window, set the actual ZIP path and run the following. These commands do not launch the app or install anything.

```powershell
$ErrorActionPreference = 'Stop'
$zip = (Resolve-Path -LiteralPath "$HOME\Downloads\PrivacyGuardian-Windows-x64.zip").Path
$commit = 'dcc236e41b53f4b6bc4df8a1a5ea6e3a6761dc80'
$manifest = 'a60a5ecc043347bffcabbc598d17edb6a8562e902472053257e7bc10e1135852'
$expected = '94468ce567ac129212d0e212aeed611b9641a52edf92e89affe1be6fab623aaf'
if ((Get-Item -LiteralPath $zip).Length -ne 28749853 -or (Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash.ToLowerInvariant() -cne $expected) { throw 'Archive mismatch; stop' }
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

Require integrity_verified true, 121 files and the expected full commit/digest. signature_verified false is expected for this unsigned development package; it is not authenticated by a real publisher key.

## 3. First launch

Disconnect the disposable environment from the network after downloading and verifying the files. Do not enter real details, enable live browser/mail integrations, grant external consent, install a scheduled task or change the optional DPAPI full-key setting in the initial portable session.

```powershell
if (Test-Path -LiteralPath $testRoot) { throw 'Test root already exists; stop' }
Start-Process -FilePath (Join-Path $dest 'PrivacyGuardian.exe') -ArgumentList @('--root',('"' + $testRoot + '"'))
```

Keep the entire extracted app directory; the EXE is not standalone without its accompanying files. Use the same explicit test root to reopen the fictional vault. Keep the app offline throughout this initial test.

## 3a. Automated first pass (recommended before the manual checks)

From a trusted checkout of this repository (run in the same PowerShell window as the download), one command verifies the ZIP and every file, runs both packaged smoke tests and rehearses the scheduled review task against a brand-new fictional folder, then removes only what it created. It writes `PG-acceptance-results-<time>.json` to your profile folder with check IDs and pass/fail only.

```powershell
./scripts/run-owner-acceptance.ps1 -Zip "$HOME\Downloads\PrivacyGuardian-Windows-x64.zip" `
  -ExpectedZipSha256 '94468ce567ac129212d0e212aeed611b9641a52edf92e89affe1be6fab623aaf' `
  -ExpectedManifestSha256 'a60a5ecc043347bffcabbc598d17edb6a8562e902472053257e7bc10e1135852' `
  -ExpectedCommit 'dcc236e41b53f4b6bc4df8a1a5ea6e3a6761dc80'
```

Add `-SkipScheduler` to skip the task rehearsal, or `-KeepFiles` to keep the extracted folder. Results: A01 (archive/manifest/files), S01 and S02 (packaged smoke tests), A08 (scheduler rehearsal with its own task name `PrivacyGuardian-SyntheticAcceptance`, never your real task), A12 (cleanup). This build (like 33640e5) includes the fixture option the scheduler rehearsal needs, so run it without `-SkipScheduler`.

**S03 automated owner checks (builds after 2ad251e).** On builds that include the `--owner-ui-checks` option, the script also runs S03: the packaged app drives its own real windows against a brand-new temporary fictional vault and records Q01-Q10, E01-E11 and L01-L04 individually in the results file, with every network connection and browser open refused and counted. When S03 passes, the only manual step left in sections 4 to 4b is to look at the app once, because appearance cannot be judged automatically. The dcc236e ZIP above includes this option. Older ZIPs (2ad251e and before) predate it, so the script records S03 as skipped and the manual checks below apply to them. To run the checks on their own: `PrivacyGuardian.exe --owner-ui-checks "$HOME\PG-owner-ui-checks.json"` (exit code 0 means every check passed; a window appears briefly while they run, so leave the mouse and keyboard alone for about a minute).

Scheduled discovery, scheduled backups and auto-send (docs/automation.md, docs/auto-send.md) are off by default. Leave them unenrolled for this first session; if you try them, use only fictional profiles, a disposable mailbox and example.invalid recipients, and never enroll a real API key, mailbox or profile until acceptance passes and you approve real-data use.

Next-day scheduler check for a task you registered yourself (read-only, run it a day later and again after a restart):

```powershell
./scripts/check-scheduled-review.ps1
```

## 4. Record first-session results

If S03 passed, copy its results into the table below and only check the appearance by eye. Otherwise run each check by hand.

Use a fictional identity (e.g. Test Example, test@example.invalid), a test-only passphrase, and no real phone, address, credentials, or broker listings. Leave external actions paused.

| Check | Expected result | Result |
|---|---|---|
| Q01 Launch | Window opens, readable dark theme, no errors | Not run |
| Q02 Navigation | All available pages open; no clipped controls | Not run |
| Q03 First-run vault | Fictional profile stored, external actions paused | Not run |
| Q04 Reopen | Wrong test passphrase rejected; correct one unlocks | Not run |
| Q05 Directory | Broker research and manual route information available offline | Not run |
| Q06 Review | Local fictional case/reminder recorded without contacting provider | Not run |
| Q07 Profile editor | All E-checks in section 4a pass | Not run |
| Q08 Backup | Encrypted test backup; recovery inspection only, no overwrite | Not run |
| Q09 Pause | No external handoff or submission while paused | Not run |
| Q10 Exit | App closes cleanly; reopen with same explicit test root | Not run |

Record only ID, pass/fail/blocked, date and nonsensitive symptoms. If reporting a visual problem, use a screenshot of fictional data only. If a check requires a network connection or live provider, mark blocked and stop that check. No automatic third-party removal or real exposure verification is demonstrated by these tests.

## 4a. Full profile editor checks (added in 016f9a1, still required)

Use two fictional self profiles, for example "Test Example" and "Second Example", each with example.invalid emails and 555-01xx phone numbers. On Home, under More tools > Show my details, choose **Show names**, unlock, select "Test Example", then **View / Edit Profile**.

| Check | Steps | Expected result | Result |
|---|---|---|---|
| E01 Masking | Open the editor | Every row is masked until you select it and choose Show selected; Hide selected or selecting another row remasks | Not run |
| E02 All fields | Add one entry to each of: aliases, emails, phones, addresses, usernames, birth date, employers, education, websites; change legal name | Each value appears as its own row; an empty field still accepts Add entry | Not run |
| E03 Validation | Try a bad email (`bad`), birth date `2000-02-30`, username `bad@name`, a ninth email | Each is refused with a message; nothing else changes | Not run |
| E04 Edit and remove | Edit one email, remove one phone | Only those rows change | Not run |
| E05 Cancel | Make an edit, choose Close / cancel, reopen the editor | Edit discarded; external actions not newly paused by cancel | Not run |
| E06 Declined save | Make an edit, choose Save changes, answer No to the same-person confirmation | Nothing saved | Not run |
| E07 Save | Save changes and confirm same person | Saved; Removal plan shows external actions paused | Not run |
| E08 Reopen | Close the app, reopen with the same explicit test root and test passphrase | Edited values present; wrong passphrase still refused | Not run |
| E09 Isolation | Open "Second Example" in the editor | Its values are unchanged | Not run |
| E10 Keyboard and layout | Tab through the editor and its buttons | Every control reachable by keyboard; no clipped text or buttons; readable contrast | Not run |
| E11 Backup after edit | Maintenance: create an encrypted backup into a new folder outside the test root, then inspect-recover it into another new folder | Backup verifies; recovered copy is inspection only and shows the edited values | Not run |

Leave external actions paused after E07. Do not resume them for this fictional profile.

## 4b. Research leads and letter law checks (new in 2ad251e)

Fictional profiles only. Nothing here sends anything.

- **L01** Brokers page: the line under the list reads "N of M research candidates • No live integrations" with M at least 1,647 (1,002 directory rows plus 645 registry-derived leads).
- **L02** Home > More tools > Show my details: choose **Show profiles** (or **Show names**), select the "Test Example" row in the list, then choose **Letter law**, pick **Texas**. The dialog names the Texas Data Privacy and Security Act, a 45-day reply and the Texas Attorney General complaint page. Save; expect "Saved locally ... Nothing was sent."
- **L03** Reopen **Letter law** for the same profile: Texas is still selected. Switch to **Generic letter** and save.
- **L04** (optional, disposable mailbox and example.invalid only) Preview a request in the approval dialog with Texas selected: it cites section 541.051 and contains only the name and selected email, no phone or address.

## 5. Cleanup and subsequent tests

Close the application. Preserve nonsensitive test results outside the session, then remove only the specific PG-synthetic session directory after confirming the exact path and that it contains only the disposable app and fictional data. Do not delete a default vault or any unrelated folder. Do not reconnect or use the test profile for actual requests.

The installer, actual hourly/logon/reboot scheduled review, owner-local runtime qualification and real private signing key custody are separate later steps. See private-windows-acceptance.md, release-integrity.md and windows-runtime-promotion.md. For 016f9a1, exact downloaded synthetic CI acceptance 49880038107 passed (archive, installer and native inventory identities, GUI and DPAPI smoke including the editor callbacks, scheduled review manual runs and installer rollback). Earlier runtime qualification (49663496348) and signing rehearsal (49666568454) were for 502fa30 and do not transfer to these bytes. No human local test, actual publisher signature, native advisory closure, distribution rights or real-data approval is implied.
