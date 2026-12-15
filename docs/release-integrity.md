# v0.20 — development build integrity and dependency audit

Every new successful Windows build records its resolved Python build environment in build-dependencies.txt and creates package-manifest.json, containing the application version, full source commit and SHA-256 digests and byte sizes for all package files other than the manifest itself. CI validates the manifest before uploading the complete onedir artifact. Use the official repository's successful run for the intended commit, extract the whole package to a clean directory, and run the trusted verifier from the matching source checkout BEFORE launching the executable:

    python -m privacy_guardian.package_integrity verify PATH_TO_EXTRACTED_PACKAGE --expected-commit FULL_COMMIT_SHA

A missing, modified or extra package file is rejected. The verifier does not follow directory symlinks or Windows reparse points. SHA-256 detects mismatches against a trusted manifest, but the manifest is not signed. An attacker who can replace both the manifest and executable can forge the inventory. Comparing the commit field alone does not authenticate a publisher. Check GitHub's artifact digest through the official workflow as well. Do not use a verifier bundled with an untrusted download as your only trust check. There is no automatic update or signed release channel. Builds remain unsigned development artifacts, not production installers.

The separate Dependency vulnerability audit workflow runs on changes to requirement files or the audit workflow, and can also be manually dispatched, avoiding a new dependency resolution and audit on unrelated pushes. It installs all Python requirement sets in a clean Linux environment, records exact resolved versions, runs pip check and uses PyPA pip-audit in strict mode with JSON findings. Known vulnerabilities or audit failures fail the workflow; reports are retained when produced. No automatic fixes or suppressions. The Linux audit is not an exact audit of the Windows artifact, OS libraries, Chromium, bundled binary dependencies or unknown vulnerabilities. Dependency ranges remain mutable; resolved build inventory is not a hash-pinned lockfile or reproducible build. Additional platform-specific audit, signing and release qualification remain necessary.

References: https://github.com/pypa/pip-audit and https://docs.github.com/en/actions/tutorials/store-and-share-data . No personal data or credentials involved.

## Optional offline Ed25519 release authentication

Historical compatibility run 49451546603 and application tests 49451546488 at 609cd57 passed. The new release_signature module adds detached Ed25519 signing of the exact verified package-manifest.json bytes, with a format-specific domain prefix. It uses the existing cryptography dependency, encrypted PKCS8 private keys, exclusive file creation, explicit signing confirmation, and mandatory independently trusted SHA-256 fingerprint of the raw public key plus expected source commit. The detached signature and keys must be outside the payload. Verify with a separately trusted source checkout, not an executable or script obtained only from the untrusted package.

    python -m privacy_guardian.release_signature generate-key OFFLINE_PRIVATE.pem PUBLIC.key
    python -m privacy_guardian.release_signature sign PAYLOAD FULL_COMMIT OFFLINE_PRIVATE.pem MANIFEST.sig
    python -m privacy_guardian.release_signature verify PAYLOAD FULL_COMMIT PUBLIC.key MANIFEST.sig --expected-fingerprint TRUSTED_PUBLIC_KEY_SHA256

Keep the private key offline, never commit it or upload it to CI, and record its public fingerprint independently of downloads. The sign command checks package integrity but does not itself check release approvals or vulnerability gates. Only sign an explicitly approved release. Verify before using the installer from a separately trusted source; the verifier's manifest_sha256 is the expected digest for the existing installer. The installer script itself is NOT covered by the payload manifest. No automatic signing, no real signing key, no release publishing, no automatic updates, and no trust-store changes. The signed manifest is not Windows Authenticode and does not remove SmartScreen warnings. It does not prevent rollback to a legitimately signed older version unless an independently expected commit is required, or protect a hostile local filesystem after verification. Key rotation/revocation and release approval integration remain open. Tests use temporary synthetic keys; new CI validation pending. Container release blockers remain unchanged.

## Private distribution scope

At 1900c13 application tests (49451974636), Windows desktop (49451974634) and browser (49451974519) passed, including the synthetic signature tests in the application suite. Offline Ed25519 authentication remains available for direct private sharing; commercial Authenticode and a public release channel are deferred. No real publisher key or signed release exists. For owner-only local installation use the independently verified official CI artifact and manifest digest; for direct sharing require independently verified signing fingerprint and signed manifest, plus a trusted installer source or manual extraction. The signature is not an approval or a substitute for native advisory review. See private-use-readiness.md.


## Signed exact desktop and installer archives

The optional release_archives CLI binds both ZIP digests and sizes, their common payload manifest digest, full source commit, version and installer script digest in one Ed25519-authenticated descriptor. It independently inspects both archives without extracting or executing them: exact manifest file set and per-member hashes, bounded total size, Windows-safe names, no duplicate/case-colliding members, links or encrypted ZIP entries. Sign only after independently obtaining the reviewed exact ZIP and manifest digests; sign refuses mismatches. Existing offline key generator is reused. The envelope is a separate file, not an input to the installer. No key creation in CI or repository.

    python -m privacy_guardian.release_archives sign DESKTOP.zip INSTALL.zip FULL_COMMIT OFFLINE_PRIVATE.pem RELEASE.json --desktop-sha256 REVIEWED_DESKTOP_SHA --installer-sha256 REVIEWED_INSTALL_SHA --manifest-sha256 REVIEWED_MANIFEST_SHA
    python -m privacy_guardian.release_archives verify DESKTOP.zip INSTALL.zip FULL_COMMIT PUBLIC.key RELEASE.json --expected-fingerprint TRUSTED_FINGERPRINT

Run from separately trusted reviewed source and dependencies. Both ZIPs are required for verification; authenticate before extraction, then verify the extracted payload with package_integrity and compare the extracted installer script digest to the signed descriptor. Keep all verified files in protected local storage. Explicitly pin the expected commit and convey the public fingerprint through a separate trusted channel. This supplements the older manifest-only signature format. It is not Authenticode, does not establish legal redistribution rights, native advisory clearance or release approval, and does not protect against same-account changes after verification. No real publisher key, signed distribution or public release created. Synthetic tests pending CI.

## Offline signing key lifecycle (owner-controlled)

1. Generate an Ed25519 key using the reviewed release_signature generate-key command on a trusted offline computer. Use a unique strong passphrase and encrypted removable backup; restrict access to the encrypted private PEM. Keep private key, password and backup outside GitHub, CI, chat and the release directory. Record the public fingerprint in a separate trusted channel. Test restoration using only a fictional package.
2. Keep a local release record containing the approved full commit, both archive digests, manifest digest, public fingerprint, signing date, audit evidence and scope. Never sign an artifact merely because CI is green. Archive-signature verification alone does not establish safety, current authorization or legal permission to redistribute.
3. For planned rotation, generate a separate key, distribute its fingerprint through the previously established trusted channel, and explicitly retire the previous fingerprint for future verification. Do not automatically accept an unknown key because a package provides it. Require both independently expected commit and current fingerprint. Preserve old public keys only for clearly marked historical evidence. No implicit trust in signed rollback packages.
4. If compromise is suspected, stop sharing and instruct every recipient to stop trusting the affected fingerprint; record revocation through the independent channel. Generate a new key on a clean system, review package provenance, then sign only a newly approved candidate. A compromised key cannot safely authenticate its own replacement. This offline process has no automatic revocation service, expiry enforcement, or trusted timestamping; users must obtain current trusted fingerprints independently. Keep encrypted key backups offline or destroy retired private copies when retention is no longer required.

No real keys generated, no user secrets requested, no actual distribution approved. Mandatory installer pins complement the signed archive descriptor; they are not a substitute for independently verifying the installer itself. CI pending.

## Prepared offline signing record — 872a083 synthetic candidate

The exact desktop and installer archives have been independently inspected. This is a prepared record, not signing authorization. Do not use an actual publisher key to sign until owner approval and relevant remaining native/redistribution gates are resolved. The following commands are for the owner on a trusted offline computer, with reviewed source and its verified dependencies, using the actual downloaded ZIP filenames and a protected key directory outside the repository and packages. The key does not yet exist. For practice use a separate throwaway key and clearly mark the output synthetic; do not convey that fingerprint as production trust.

```powershell
$commit = '872a0839745ab978faa98670eb63e357936c49ad'
$desktop = 'PrivacyGuardian-Windows-x64.zip'
$installer = 'PrivacyGuardian-Windows-x64-install-bundle.zip'
$desktopSha = '4e8b1fc93157fa9e3e11f1d4347b4953ba6c14fbfc1fb3840a7cdbf192721a28'
$installerSha = '3b53e336b906414de44cfe812e5049b6ec6bc70fa7fd87925ba069d725cf38a6'
$manifestSha = 'e1b8d5bf8cc88a3b88140feb568d603b1405d63a51626586d7f3b36f8dcee852'
# Choose an existing protected offline directory. Never use the repository or cloud sync folder.
$keydir = Read-Host 'Protected offline key directory'
$private = Join-Path $keydir 'pg-private.pem'
$public = Join-Path $keydir 'pg-public.key'
python -m privacy_guardian.release_signature generate-key $private $public
if ($LASTEXITCODE -ne 0) { throw 'Key generation failed; do not continue' }
# Retain fingerprint independently. Never transmit private PEM or password.
$fingerprint = Read-Host 'Independently recorded public fingerprint'
python -m privacy_guardian.release_archives sign $desktop $installer $commit $private 'PG-872a083-release.json' --desktop-sha256 $desktopSha --installer-sha256 $installerSha --manifest-sha256 $manifestSha
if ($LASTEXITCODE -ne 0) { throw 'Signing failed' }
python -m privacy_guardian.release_archives verify $desktop $installer $commit $public 'PG-872a083-release.json' --expected-fingerprint $fingerprint
if ($LASTEXITCODE -ne 0) { throw 'Verification failed; do not extract' }
```

Generate only once for a chosen publisher identity; on subsequent approved releases reuse the securely retained key, never overwrite it. The trusted installer script digest for this specific candidate is e8278820147aa2a2a83a5254276a79f3a09702a027f946e284d4d6c81f1b2be8. Verify extracted payload and installer separately against signed identities before execution. The release envelope covers both exact ZIPs, so both must be present during verification. No actual key created, no signature issued, no Authenticode, no change to local device and no production release. Owner-operated signing and synthetic acceptance remain manual gates; no paid certificate required for this detached private authentication mechanism.

## Current prepared signing reference — 502fa30 synthetic baseline

This supersedes the 872a083 archive reference above for future owner-only preparation. The exact independently inspected desktop and installer archives are documented in private-windows-acceptance.md. Actual publisher signing remains unapproved and unperformed. Native advisory and redistribution review remain open; do not sign a production release merely because synthetic qualification passes.

Use these exact values in the previously documented offline procedure, and stop on any mismatch or expired artifact:

| Item | Expected value |
|---|---|
| Full source commit | 502fa30d8a785d1a171491d020eb5a67bf04a629 |
| Desktop artifact | 16936485784 |
| Desktop SHA256 | 5deee34511f8122ecb97ab17d22d38cc1dd52eebbf391b101648b8ed6c137543 |
| Installer artifact | 16936951750 |
| Installer SHA256 | d8ccd76a4c329df0251375c60ca5ef910a760a92076eed9c599d33939106bf28 |
| Common manifest SHA256 | f825651cf7adefbb18367bfbd330e6480541e4b00d6a1fec5ca3d5ce6b9d3352 |
| Installer script SHA256 | e8278820147aa2a2a83a5254276a79f3a09702a027f946e284d4d6c81f1b2be8 |

A new separate CI workflow at 9dc32663d1e16fa20a38910a4e1268389b37e1b3 downloads the two exact pinned archives, checks their lengths, file inventory, hashes, shared manifest and installer script, rehearses signing and verification with a disposable encrypted random-passphrase key, requires rejection of unconfirmed signing, wrong fingerprint/commit, altered desktop and installer copies and altered descriptor, cleans up the temporary key material, revalidates original archives and uploads only nonsensitive JSON test evidence. It does not upload a public/private key, signature, envelope or executable; no genuine publisher identity or production signing approval is created. CI result pending. The owner-local system-CRT derivative is not covered by signatures for the original archives. A separately authenticated derivative would require distinct evidence and approval; do not reuse these archive pins.

## Exact archive synthetic signing rehearsal passed

At 9dc32663d1e16fa20a38910a4e1268389b37e1b3, exact signing run 49666568454 (job 152979106200) and application run 49666568413 passed. Subsequent documentation commit 55b7075 application run 49666616812 passed. The rehearsal authenticated both exact original archives with a disposable key, required the documented negative checks and cleaned up temporary signing material. GitHub reports evidence artifact 16938124724 (762 bytes), SHA256 bf77cfe018096e375eee8417dd3a0412092459f1897d1d27549ea0b0b59b5a48; archive not independently downloaded in this review. No real signing key, production signature or actual publisher approval. New exact downloaded Windows acceptance workflow at 0230bf544eef5b0c02083a2f14fde9ef50cfaef4 repeats synthetic smoke, DPAPI, locked scheduler and installer side-by-side/rollback gates with exact archive and manifest pins. It is pending CI and does not test the owner's machine or actual hourly/logon/reboot firing. Native security findings remain open. No real data or distribution approved.
