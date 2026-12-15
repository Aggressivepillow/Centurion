# Current synthetic acceptance baseline — December 15, 2026 UTC

**Use this reference instead of the older 113b465 artifact below.** This is a verified development baseline for a disposable Windows account or VM with fictional data only, not approval to deploy real identity data. The standard build still uses the older Microsoft CRT; the 14.52.37029.0 candidate passed synthetic compatibility in 7349dd8 but loaded-module qualification at 7063b1f is pending. Replace this reference explicitly once the selected new Windows package has passed the required gates. No need to install a paid service.

| Item | Reviewed value |
|---|---|
| Source commit | d081b1f3153f84caf21cc1686bed5f4b99b36e53 |
| Version | 0.68.0 |
| Desktop run | 49473592617 (success), job 152299684344 |
| ZIP artifact | 16848068039 |
| ZIP size | 28,475,915 bytes |
| ZIP SHA-256 | 352d6094c6f9b4adba2517f0be455b6c2642f2ef1fefe8834aa87f430448cc47 |
| Manifest SHA-256 | 17d83be246251d5d4469412e4f89729c72f30c5e714362a11085100389f2f662 |
| Manifest files | 116, all byte lengths and SHA-256 verified independently; no duplicate or extra ZIP filenames |
| Native runtime | SQLite 3.55.0 restricted; cryptography 51.0.1 / OpenSSL 4.1.1; Tk 9.0.5; Microsoft CRT 14.51.36247.0 |
| Separate installer artifact | 16848162932; GitHub reported archive SHA256 48cfef4874dbe3d7683e760cea17820ae1a3732343e01caf83b8d4a82917a70e; not independently downloaded |

Artifact: https://github.com/Aggressivepillow/privacy-guardian/actions/runs/49473592617/artifacts/16848068039 . Retention is finite; if missing, do not substitute another archive with these hashes. No Authenticode publisher signature for the app; CI digest verifies identity against independently obtained evidence, not publisher authenticity.

From PowerShell, use the actual downloaded archive path. Stop on any mismatch. Extract only after digest verification and into a fresh directory:

```powershell
$zip = (Resolve-Path -LiteralPath '.\PrivacyGuardian-Windows-x64.zip').Path
$expected = '352d6094c6f9b4adba2517f0be455b6c2642f2ef1fefe8834aa87f430448cc47'
if ((Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash.ToLowerInvariant() -cne $expected) { throw 'Archive digest mismatch' }
$dest = Join-Path $HOME ('PG-synthetic-'+[Guid]::NewGuid().ToString('N'))
Expand-Archive -LiteralPath $zip -DestinationPath $dest
if ((Get-FileHash -LiteralPath (Join-Path $dest 'package-manifest.json') -Algorithm SHA256).Hash.ToLowerInvariant() -cne '17d83be246251d5d4469412e4f89729c72f30c5e714362a11085100389f2f662') { throw 'Manifest digest mismatch' }
```

From a separately trusted checkout of the reviewed repository with its verified Python environment, run this in the same PowerShell session:

```powershell
python -m privacy_guardian.package_integrity verify $dest --expected-commit d081b1f3153f84caf21cc1686bed5f4b99b36e53 --expected-manifest-sha256 17d83be246251d5d4469412e4f89729c72f30c5e714362a11085100389f2f662
if ($LASTEXITCODE -ne 0) { throw 'Package verification failed' }
```

Do not bypass OS protection or use real identity information. For offline local acceptance, disconnect networking after obtaining and verifying the necessary files. Keep the fixture separate from any existing vault, use an explicit new root, and leave the optional DPAPI full-key credential disabled. After verification, in the disposable account:

```powershell
$testRoot = Join-Path $HOME ('PG-test-data-'+[Guid]::NewGuid().ToString('N'))
Start-Process -FilePath (Join-Path $dest 'PrivacyGuardian.exe') -ArgumentList @('--root',('"' + $testRoot + '"'))
```

## Owner acceptance record (not yet executed)

Record only pass/fail/blocked, test date, application commit, and nonsensitive observations. No real names, credentials, actual broker search queries or personal screenshots in issue trackers.

| ID | Exercise | Expected result | Status |
|---|---|---|---|
| A01 | Archive and manifest verification | Exact hashes and file set | Not run locally |
| A02 | Launch and navigate | Dark mode, all pages reachable, no crashes | Not run locally |
| A03 | First run with fictional self profile | Encrypted vault, external activity paused | Not run locally |
| A04 | Close, reopen, wrong passphrase | No unintended disclosure; correct passphrase unlocks | Not run locally |
| A05 | Local discovery enrollment and fictional outcome | Correct scoped reminder/history, no web action | Not run locally |
| A06 | Fictional adult consent and withdrawal | Scoped local permission only, withdrawal honored | Not run locally |
| A07 | Encrypted backup inspection | Verified backup; restore inspection only, no overwrite | Not run locally |
| A08 | Locked scheduled review | Manual trigger succeeds, status reflects local counts | Not run locally |
| A09 | Hourly/logon/reboot task behavior | Observed task result and freshness, task removed after rehearsal | Not run locally |
| A10 | Installer lifecycle | Verify separate installer bundle independently before use; side-by-side, preserve synthetic data | Not run locally |
| A11 | Offline pause and external-action refusal | No submission, credentials, or network access | Not run locally |
| A12 | Cleanup | Unregister test task; remove only explicitly identified test data and package after records are saved | Not run locally |

Use the existing detailed test instructions below where relevant. The installed task's root/executable must match the disposable account's test data; do not target an existing real vault. If a task helper requires the default root, use a separate disposable Windows account with no real Privacy Guardian data rather than silently redirecting a live task.

## Qualification boundary

CI native DLL provenance gates passed at d081b1f. The independently verified archive includes the manifest-covered provenance file. This does not clear outstanding native advisories, signed release trust, online revocation evidence, full Microsoft CRT candidate regression, or local deployment testing. Optional server containers remain blocked by vulnerability scan findings. Keep live broker actions and real-data acceptance separate. Do not count this checklist or artifact verification as completed owner testing.

---

## Historical acceptance baseline (superseded artifact reference)

### Private Windows synthetic acceptance — build 113b465

CI evidence: application 49462230617, Windows desktop 49462230747, optional browser 49462230618 all successful. Desktop job 152261865741 explicitly passed actual Task Scheduler exercise, package integrity, per-user install and side-by-side rollback. Two manually triggered scheduled executions succeeded, not proof of actual hourly/logon/reboot firing.

## Exact desktop artifact examined

Source commit 113b4652fac9be441fe3faf01f6d61d6683ce49e, version 0.68.0. Downloaded official artifact 16844241183 (28,229,275 bytes). Archive SHA-256 computed independently: 19ae3c38e8f077313847dd754cd9f4b1ff47a67d0633b1b120b98b99593df886, matches GitHub artifact metadata. Manifest SHA-256: 797860ff3547131a8b3876a4869cfb20c755c899a484c49e77bfe67545d49df1. All 112 listed payload files match lengths and hashes; no extra file entries other than the manifest. Native inventory lists 83 components. The distinct installation bundle artifact 16843436603 has GitHub-reported digest 76c0bcaac9918530123c1593fbac38990494230c061524555221918ad8022f85; its ZIP bytes were not independently checked in this review. Neither package is publisher signed.

## Native dependency triage (2026-12-14)

Observed file version fields from the downloaded desktop native inventory, not inferred from installed Python package names:

| Component | Observed version | Disposition |
|---|---|---|
| CPython | 3.14.11 | Python.org reports release December 8; current maintenance baseline in reviewed branch. |
| OpenSSL DLLs | 3.5.10 | Official December 1 security patch release; embedded cryptography backend may differ and remains to be measured. |
| SQLite DLL | 3.50.4.0 | Open: upstream identifies fixes in 3.53.2 and 3.54.0 affecting particular SQL, extension and crafted database paths. |
| Tcl/Tk | 9.0.5 | Advisory review pending. |
| zlib | 1.4 | Advisory review pending. |
| MSVC | 14.51.36247.0 | Advisory review pending. |
| Windows API-set and UCRT files | 10.0.26100.1742 | Advisory and redistribution review pending. |
| libffi, libtommath, native Python extensions | Some lack version metadata | Determine actual provenance/build versions; do not assume safe. |

Official sources: https://www.python.org/downloads/release/python-31411/ ; https://www.python.org/doc/versions/ ; https://www.openssl-library.org/news/openssl-3.5-notes/index.html ; https://www.sqlite.org/cves.html (accessed 2026-12-14).

SQLite: upstream lists CVE-2026-119371 through CVE-2026-119379 and CVE-2026-119591 as fixed in 3.54.0, and CVE-2026-11822/11824 in 3.53.2. These are version-level investigation candidates, not established exploitability findings for this app. Some depend on optional features or attacker-controlled SQL or database files. The upstream table distinguishes rejected/unreproducible CVE claims and CLI-only issues; do not count those as confirmed core library defects. The bundled runtime's feature flags and patch provenance have not been established. Next: capture runtime source ID, compile options and cryptography backend version from the frozen executable; evaluate a trusted newer runtime or verified SQLite rebuild in a separate candidate; preserve baseline until compatibility checks pass. Do not import untrusted databases, WAL files or backup sets. Local encryption does not protect the SQLite parser. This is not a vulnerability waiver or blanket approval.

## Owner-operated synthetic acceptance

Use a disposable Windows VM/account, patched OS, restricted file permissions and fictional data only. No real identity, credentials or external action while native review is open. Obtain the exact artifact from the official successful workflow, check digest before extraction and verify the manifest with a trusted checkout. Extract all files; don't launch an isolated EXE. Use the standard desktop edition; optional browser and server tracks deferred. No paid software required.

- [ ] Verify archive SHA-256 and full payload manifest against independently recorded values.
- [ ] Launch from clean extracted directory and confirm dark mode and every navigation page.
- [ ] Use First-run setup to create encrypted vault and fictional self profile; confirm paused external actions.
- [ ] Enroll a few curated discovery reminders, record fictional local outcomes; check history and dashboard counts.
- [ ] Review consent overview using fictional adult records only, separately grant/withdraw local history and case permission; verify external actions remain blocked.
- [ ] Create encrypted backup and inspect recovery in a new directory. Never overwrite live vault. Backup coverage is limited.
- [ ] Register locked-review task from reviewed source against exact selected executable, manually invoke, confirm current timestamp and local aggregate counts.
- [ ] Sign out/in and restart disposable VM/account, confirm task execution and status freshness; unregister after test.
- [ ] Close application, verify selected installation/rollback and data preservation using the trusted installer bundle if needed.
- [ ] Record pass/fail and date without actual names, screenshots of private data, secrets or real listings.

Example ZIP verification (PowerShell):
    Get-FileHash -Algorithm SHA256 -LiteralPath .\PrivacyGuardian-Windows-x64.zip
Compare the full hash above. From separately trusted reviewed source with appropriate verified dependencies:
    python -m privacy_guardian.package_integrity verify PATH_TO_EXTRACTED_PAYLOAD --expected-commit 113b4652fac9be441fe3faf01f6d61d6683ce49e --expected-manifest-sha256 797860ff3547131a8b3876a4869cfb20c755c899a484c49e77bfe67545d49df1

CI is not local acceptance. Real-data pilot remains blocked pending native advisory qualification, actual local rehearsal, and individual official procedure validation. No production release or live broker action authorized.

## New recovery qualification coverage

The most recent passing desktop source at this review is 8f4262ab520426af3a952cf422193b695d202365, run 49490522963 job 152355812072. GitHub reports desktop archive 16856156452 SHA256 592970cb20e4d517563cdb028cc240a8f10bf7e7f14a1fe3b8615a32b8250ec2 (28,498,402 bytes); successful CI logs record manifest SHA256 d3f75fdf69cf8778bc3edcbb07f5ff13895645386b50765f2ae164e4fdcef8ac. These are reported values, not independently downloaded or verified; do not silently substitute them for the independently inspected historical baseline above. The standard runtime promotion and publisher trust gates remain open.

The packaged executable's existing synthetic smoke now additionally creates an independent temporary vault with fictional owner/adult profiles, local-only consent and reserved request; creates and verifies PG-BACKUP-3; withdraws case consent, revokes the owner, updates the simulated delivery; compares aggregate consent/request changes and checks both source and backup file digests; restores inspection-only, verifies external action refusal, and tests tamper rejection. No selected user root, external contact, real data or credential access. Runs in both standard and browser executable smoke invocations. New CI pending. It exercises packaged backend operations, not real user clicking, actual third-party delivery, or local Windows acceptance.

## Packaged interface recovery acceptance

At 3d23bfd the application (49493282979), Windows desktop (49493282896) and optional browser (49493282953) passed the expanded packaged recovery rehearsal. Desktop job 152364928603 records 116 manifest files, version 0.68.0, manifest SHA256 f0d9f5240369080be944382c17b85a8d982b509bd9fc897fd8f9bde2425685f6. GitHub reports desktop ZIP artifact 16855743730, 28,501,416 bytes, SHA256 7d877fdfe110cc5536e2943570b8b6c732bfbcd5e8f783ee7cb5b68ecc8b7d79. These are CI-reported values, not independent archive verification. Do not replace the previously independently verified acceptance reference yet.

The next packaged smoke additionally opens actual Tk widgets and invokes the Maintenance Compare operational backup button against a new synthetic local fixture. Only modal dialog responses are simulated. It checks refusal before pause, cancellation before file selection, successful consent reconciliation display without names, IDs or passphrases, tamper rejection and continued pause. The temporary fixture is unrelated to existing user data. This is automated widget/callback integration, not human interaction or a local acceptance run. No external activity, production clearance or redistribution approval. CI pending.
