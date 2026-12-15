# Private Windows synthetic acceptance — build 113b465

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
