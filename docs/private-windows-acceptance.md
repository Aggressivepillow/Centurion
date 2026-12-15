# Current synthetic acceptance baseline — December 15, 2026 UTC

**Use this reference instead of the older 872a083, 3aa37e2, 51a23cc and 113b465 references.** This is a verified development baseline for a disposable Windows account or VM with fictional data only, not approval to deploy real identity data. The standard build still uses Microsoft CRT 14.51.36247.0. Candidate 14.52.37029.0 passed loaded-module and full synthetic regression qualification at d4b1ba2; promotion and redistribution authorization remain outstanding. Replace this reference explicitly once the selected new Windows package has passed the required gates. No need to install a paid service.

| Item | Reviewed value |
|---|---|
| Source commit | 502fa30d8a785d1a171491d020eb5a67bf04a629 |
| Version | 0.68.0 |
| Desktop run | 49658860937 (success), job 152951671580 |
| ZIP artifact | 16936485784 |
| ZIP size | 28,636,366 bytes |
| ZIP SHA-256 | 5deee34511f8122ecb97ab17d22d38cc1dd52eebbf391b101648b8ed6c137543 |
| Manifest SHA-256 | f825651cf7adefbb18367bfbd330e6480541e4b00d6a1fec5ca3d5ce6b9d3352 |
| Manifest files | 120, all byte lengths and SHA-256 verified independently; no duplicate or extra ZIP filenames |
| Native runtime | SQLite 3.55.0 restricted; cryptography 51.0.1 / OpenSSL 4.1.1; Tk 9.0.5; libffi 3.8.3; Microsoft CRT 14.51.36247.0 |
| Separate installer artifact | 16936951750; independently verified SHA256 d8ccd76a4c329df0251375c60ca5ef910a760a92076eed9c599d33939106bf28 (28,641,353 bytes); all payload files byte-identical to desktop archive |

Artifact: https://github.com/Aggressivepillow/privacy-guardian/actions/runs/49658860937/artifacts/16936485784 . Retention is finite; if missing, do not substitute another archive with these hashes. No Authenticode publisher signature for the app; CI digest verifies identity against independently obtained evidence, not publisher authenticity.

From PowerShell, use the actual downloaded archive path. Stop on any mismatch. Extract only after digest verification and into a fresh directory:

```powershell
$zip = (Resolve-Path -LiteralPath '.\PrivacyGuardian-Windows-x64.zip').Path
$expected = '5deee34511f8122ecb97ab17d22d38cc1dd52eebbf391b101648b8ed6c137543'
if ((Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash.ToLowerInvariant() -cne $expected) { throw 'Archive digest mismatch' }
$dest = Join-Path $HOME ('PG-synthetic-'+[Guid]::NewGuid().ToString('N'))
Expand-Archive -LiteralPath $zip -DestinationPath $dest
if ((Get-FileHash -LiteralPath (Join-Path $dest 'package-manifest.json') -Algorithm SHA256).Hash.ToLowerInvariant() -cne 'f825651cf7adefbb18367bfbd330e6480541e4b00d6a1fec5ca3d5ce6b9d3352') { throw 'Manifest digest mismatch' }
```

From a separately trusted checkout of the reviewed repository with its verified Python environment, run this in the same PowerShell session:

```powershell
python -m privacy_guardian.package_integrity verify $dest --expected-commit 502fa30d8a785d1a171491d020eb5a67bf04a629 --expected-manifest-sha256 f825651cf7adefbb18367bfbd330e6480541e4b00d6a1fec5ca3d5ce6b9d3352
if ($LASTEXITCODE -ne 0) { throw 'Package verification failed' }
```

Do not bypass OS protection or use real identity information. For offline local acceptance, disconnect networking after obtaining and verifying the necessary files. Keep the fixture separate from any existing vault, use an explicit new root, and leave the optional DPAPI full-key credential disabled. After verification, in the disposable account:

```powershell
$testRoot = Join-Path $HOME ('PG-test-data-'+[Guid]::NewGuid().ToString('N'))
Start-Process -FilePath (Join-Path $dest 'PrivacyGuardian.exe') -ArgumentList @('--root',('"' + $testRoot + '"'))
```

## Independent verification and latest audit

Application 49658860779, desktop 49658860937, browser 49658860948, historical Windows vault 49658860824 and synthetic PostgreSQL 49658860835 all passed at 502fa30. Independently downloaded desktop, installer and native inventory archives and verified their exact lengths and SHA256 against GitHub; all 120 manifest files match actual bytes and installer payload byte-for-byte, all 83 native entries match manifest and separate native inventory archive 16936056087 (5,353 bytes, SHA256 42d4140a3702686a0b5d714d5f60c8d84c383ca2c5e388d7d718a2a458d9d187). CRC, Windows path validation, case-folded duplicates, file-as-parent collisions, no links, encryption or reparse entries checked. Installer script SHA256 e8278820147aa2a2a83a5254276a79f3a09702a027f946e284d4d6c81f1b2be8; normalized Git blob 4cc770f190dc54f72242efae58444d6de9fb3b24 matches the previously reviewed unchanged script. EXE 9,264,480 bytes SHA256 bdf40bc92ff6853137e54bad67791ca13ff033c2b3fdbfd20a49df76799eef55. Packaged runtime evidence confirms Expat 2.11.0 and Zstandard 1.6.0; measured libffi 3.8.3 exact hash 8d2eb225d0daf7af3e59cfc53f57c7af0490020daf84d6770f39238ccb4d6297. Standard package still contains baseline Microsoft CRT pair. Latest strict Python dependency audit remains historical 49588908351 at 6fa830e; no dependency pin changes in later functional commits. No independent EXE execution, fresh native certificate review or complete vulnerability clearance in archive inspection. Optional system-runtime derivative is a separate path described in windows-runtime-promotion.md, not the official signed or distributable archive. No real-data approval.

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
| A06b | New private workbenches | Fictional custom URL, account and breach cases; dashboard counts and revocation enforced; no external action | Not run locally |
| A07 | Encrypted backup inspection | Verified backup; restore inspection only, no overwrite | Not run locally |
| A07b | Compare operational backup | Pause required; revoked consent and changed request states flagged; tamper rejected; no merge or activation | Not run locally |
| A08 | Locked scheduled review | Manual trigger succeeds, status reflects local counts | Not run locally |
| A09 | Hourly/logon/reboot task behavior | Observed task result and freshness, task removed after rehearsal | Not run locally |
| A10 | Installer lifecycle | Verify separate installer bundle independently before use; side-by-side, preserve synthetic data | Not run locally |
| A11 | Offline pause and external-action refusal | No submission, credentials, or network access | Not run locally |
| A12 | Cleanup | Unregister test task; remove only explicitly identified test data and package after records are saved | Not run locally |

Use the existing detailed test instructions below where relevant. The installed task's root/executable must match the disposable account's test data; do not target an existing real vault. If a task helper requires the default root, use a separate disposable Windows account with no real Privacy Guardian data rather than silently redirecting a live task.

## Qualification boundary

CI native DLL provenance gates passed at 502fa30. The independently verified archive includes the manifest-covered provenance file. All 83 native inventory records match manifest paths, byte lengths and SHA256. Candidate CRT full regression and point-in-time online chain checks passed separately; this does not clear outstanding native advisories, signed release trust, redistribution authorization, runtime promotion or local deployment testing. Optional server containers remain blocked by vulnerability scan findings. Keep live broker actions and real-data acceptance separate. Do not count this checklist or artifact verification as completed owner testing.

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

## Independent verification record for b704208

Application 49494357022, desktop 49494356982 and optional browser 49494357140 passed. Independently downloaded the exact desktop and installer ZIPs, computed both SHA256 values and matched GitHub metadata. Desktop archive has 117 file entries including the manifest; 116 payload sizes/hashes and exact file set verified, no case-folded duplicate filenames or unsafe path components. All 83 native inventory records match the manifest. Runtime evidence records Python 3.14.11, restricted SQLite 3.55.0, cryptography 51.0.1 / OpenSSL 4.1.1, stdlib OpenSSL 3.5.10, Tk/Tcl 9.0.5. Standard CRT remains 14.51.36247.0. Installer archive has 118 file entries, exact desktop payload byte-for-byte plus manage-install.ps1 (SHA256 cc5aa84c71d9d61a0aa5b6a622f7e78caef11c70301d728e095fb668456ec018; LF-normalized Git blob SHA1 2a8da274baeae4a968331778e24fac92280cbe66 matches reviewed source). No executable or installer launched during independent verification. This supersedes earlier acceptance references only for fictional-data local rehearsal. No publisher signature or real-data approval. Optional server containers remain blocked. Local acceptance must be documented separately.

## Cross-feature synthetic acceptance rehearsal

At 8e55316 application 49500713841, desktop 49500713928 and optional browser 49500713822 passed, correcting the account hostname defect. At 934b924 application 49500901594, desktop 49500901662 and optional browser 49500901803 passed the consolidated dashboard changes. These are CI results, not independent package verification for the newer build. The new frozen smoke combines fictional custom URL, account and breach cases, attested remediation, exact duplicate reuse, dashboard scope/unknown-coverage checks, due queue integration, encrypted payload checks, authenticated operational backup and inspection recovery, restoration of remediation status, external-action barrier, current consent withdrawal, and read-only backup comparison. A deterministic fictional date keeps procedure expiry tests repeatable; it is not a claim of current broker permission. Source regression calls the same smoke. No outbound actions or real personal data; no local human acceptance or publisher signature. CI pending. Earlier independently verified baseline remains historical; obtain and independently verify the exact final candidate before local acceptance.

## Expanded packaged cross-feature qualification — December 15

Prevention b818320 application 49564230425, desktop 49564230421 and browser 49564230405 passed. Family consent d0c7f69 application 49564656663, desktop 49564656734 and browser 49564656590 passed. Expanded existing packaged private feature smoke combines bulk account intake (duplicates and stale/profile mismatch), checklist enrollment and attested review, California DROP explicit eligibility/consequence gate and 45-day reminder, username-only synthetic browser handoff, chronological exposure timeline, same-day consent generation replacement, backup inspection and withdrawal/revocation comparison. It uses a temporary synthetic vault, intercepted opener only (no external request), exact existing service outcomes and read-only recovery comparison. The existing frozen --smoke-test invokes this function in both Windows editions, as does the application regression suite. CI pending. This adds cross-feature backend acceptance, not manual Tk interaction for the new workbenches, actual broker outcomes, owner testing, native advisory clearance or signed release qualification. The historical exact 51a23cc reference was retained at the time; superseded by 3aa37e2 in the current baseline above.

## Packaged private-workbench interface rehearsal

At 78ce0f9, expanded source cross-feature acceptance 49566276957, Windows desktop 49566276823 and optional browser 49566276744 passed. Add real Tk widget/callback exercise to the frozen --smoke-test: open actual Account cleanup, Prevention checklist, Exposure timeline and Consent overview buttons; invoke their nested controls; assert cancel/no mutation, bulk duplicate handling, observed/needs-review status updates, pause refusal, chronological/redacted table content, stale consent rejection and refreshed withdrawal. Temporary fictional vault only; intercept dialog inputs and browser opener, do not replace workbench callbacks. Expected errors are counted; unexpected Tk callback exceptions fail the smoke; modal test callbacks close their windows. CI pending. This is automated widget acceptance, not a manual visual layout/usability review, real broker validation, actual user desktop or final signed artifact approval. Native qualification and distribution rights still outstanding. Owner acceptance remains unexecuted.

## Superseded 51a23cc acceptance evidence

## Independent verification and latest audit

Downloaded both exact ZIP artifacts into the review runtime and independently measured their lengths and SHA-256. Both match GitHub-reported digests. Manifest SHA-256 matches CI logs; full source commit matches. All 116 desktop payload hashes and lengths verified, all 83 selected native component records match the payload manifest and exact native extension set. Both archives passed CRC checks, duplicate/case-fold collision, path traversal and symlink checks; installer contains only the identical payload and manage-install.ps1. Installer script SHA-256 cc5aa84c71d9d61a0aa5b6a622f7e78caef11c70301d728e095fb668456ec018; normalized LF Git blob SHA-1 2a8da274baeae4a968331778e24fac92280cbe66 matches source tree deploy/windows/manage-install.ps1 at 51a23cc. Restricted SQLite DLL SHA-256 22b421230425f2b9f86ac7450c79c728bb77a5f83a4e2af228b4fb784222c421. Runtime evidence confirms CPython 3.14.11, stdlib OpenSSL 3.5.10, cryptography 51.0.1 / embedded OpenSSL 4.1.1, SQLite 3.55.0, Tcl/Tk 9.0.5. No binaries executed during independent archive review; native inventory is not independent certificate validation. Application run 49502260308 passed 599 tests; optional browser 49502260313 and synthetic PostgreSQL 49502260396 passed. At comment/documentation-only 111195b, fresh dependency audit 49547190553 passed both Windows and Linux, strict hash and coverage gates and no known vulnerabilities reported in logs; application run 49547190568 passed. This does not supersede the binary source commit or clear native findings.



## Superseded 3aa37e2 verification record

## Independent verification and latest audit

Application run 49567973629 job 152625344823 ran 620 tests, OK. Desktop 49567973757 and optional browser 49567973882 passed, including actual Tk workbench callbacks and expanded packaged acceptance. Independently downloaded desktop, installer and native inventory archives; all exact sizes and SHA256 match GitHub metadata. 116 payload files match manifest and installer byte-for-byte, 83 selected native entries match manifest and separate native inventory (artifact 16893991326, 5,369 bytes, SHA256 0bc90d925c03cd037feb16994878c4181d86b4aac2b50e9b876441e06c07f24f). ZIP CRC, distinct case-folded filenames, no traversal/absolute/backslash paths, symlinks, encrypted entries or reparse markers checked. Installer script SHA256 e8278820147aa2a2a83a5254276a79f3a09702a027f946e284d4d6c81f1b2be8; normalized Git blob 4cc770f190dc54f72242efae58444d6de9fb3b24 matches exact source tree. EXE SHA256 a8671bb27f9a39dfae436123c596b29a68271f90c718c5e447b0c8c2e69b45fa (9,258,170 bytes); restricted SQLite SHA256 23a428a9073d3eb43d203a38e5107baa8ff9315ac40bd31a67202c7e60f07a3a. Exact CPython-tagged libffi, libtommath and zlib1 native provenance entries match both SHA256 and Git blob hashes. No executable run in independent archive review. No independent online Authenticode chain verification or comprehensive vulnerability clearance. Prior dependency audit evidence below remains historical.


## Superseded 872a083 verification record

## Independent verification and latest audit

Application 49586374254 passed 622 tests, desktop 49586374343 and browser 49586374257 passed. Independently downloaded all three desktop evidence archives and compared their full SHA256 and byte lengths against GitHub metadata. All 120 manifest files verified, installer payload byte-identical, all 83 native inventory entries match the manifest and separate native inventory archive 16902752645 (5,351 bytes, SHA256 f86c98dfb3da16816976eb64fc0258dce0f1010e115853a0404829f84617d9ab). ZIP CRC, casefold filename uniqueness, file-as-parent collisions, unsafe Windows paths, symlinks, encrypted entries and reparse markers checked. Installer script SHA256 e8278820147aa2a2a83a5254276a79f3a09702a027f946e284d4d6c81f1b2be8, normalized Git blob 4cc770f190dc54f72242efae58444d6de9fb3b24 matches selected source tree. EXE SHA256 cdacff8a39eb1fdcf540cef8b0c23c7e405d3d3558ebaacc1825544b9b1987ea (9,262,062 bytes). Libffi 3.8.3 DLL SHA256 8d2eb225d0daf7af3e59cfc53f57c7af0490020daf84d6770f39238ccb4d6297 (144,384 bytes); manifest-covered license and provenance evidence present, both GUI and DPAPI before/after loaded DLL records report same expected hash. Separate audit run 49588908351 at 6fa830e, Linux job 152700467339 and Windows job 152700468087 passed with no known vulnerabilities reported, strict coverage/hash gates passed. No executable run independently, no new online native signature/advisory clearance. This is a synthetic owner-only candidate, not real-data approval.

## Exact downloadable baseline: automated acceptance complete

At 0230bf544eef5b0c02083a2f14fde9ef50cfaef4, exact downloaded acceptance run 49667398309 (job 152982042932) passed all steps against desktop artifact 16936485784 and installer artifact 16936951750 from 502fa30. Verified exact archive identities and inventory before extraction, repeated desktop GUI and DPAPI smoke, registered and manually invoked locked review twice, exercised installer tamper refusal, side-by-side installation, rollback and uninstall with encrypted fixture preservation, and reverified original archives and extracted payloads. GitHub reports evidence artifact 16940700834, 923 bytes, SHA256 5b14698b073842ffaf92898699293d6cd1e70360a5f11162c9bc1ae994ab7b3c; evidence ZIP not independently downloaded in this review. Actual owner machine, hourly/logon/reboot timing, visual usability and live data have not been tested.

Related exact baseline qualifications: owner-local system CRT run 49663496348 and synthetic archive signing run 49666568454 both passed. No real publisher key generated. Archive verifier now rejects implicit file-parent and directory case collisions (e71cb47); standard desktop 49667530618, browser 49667530581 and application 49667530644 passed. New targeted regression tests at 887d8bd passed application run 49667560078. The newer desktop artifact 16940041440 and installer artifact 16938013951 are not selected as owner acceptance references because they have not undergone the same exact-artifact review. Continue to use 502fa30 and its recorded digests for synthetic-only acceptance, with separately trusted current verifier code. The newer commits improve offline archive verification and tests, not the selected downloadable artifact. Do not silently substitute new archives or sign them as if they were the earlier bytes.

Decision: stop duplicating equivalent synthetic gates solely to keep CI running. The remaining distinct gates are residual native advisory and licensing review, owner-controlled local acceptance and key custody, and separately authorized first real-data manual route. Preserve the previously reviewed baseline for the disposable-account rehearsal; if expired, qualify a replacement explicitly. No actual installation on the owner's machine, real-data approval or distribution authorization.
