# Security assessment phase 7 — internal release acceptance

## Internal findings ledger

| Reference | Remediation | Evidence / residual condition |
|---|---|---|
| PG-SEC-001/002 | Observation parent binding and literal approvals | CI at c862b9385d9d97eb9890b45d8bd4811f9b4ce888 green; legacy evidence is not bound; same-user tampering and rollback remain. |
| PG-SEC-003 | Local paths and SQLite hardening | CI at 84842fc032366545a9d63449a1733505069b4af3 green; Windows ACLs, ancestor paths and filesystem races remain. |
| PG-SEC-004/005 | Outbound revalidation and literal consent | CI at a27f2c5ceadb84dfea0cd3eeef93ea2cc7c8ab42 green; network transmission is not atomic with consent, full mailbox scopes remain. |
| PG-SEC-006/007 | Form destination validation and selected evidence consent | Corrective CI at ec2305fb42c8dffcea3ca432c39a23a7f0c14101 green; provider JavaScript and real form compatibility remain unverified. |
| Supply chain | Action SHA pins, SBOM, shared version constraints | Six workflows green at f5d7a0e0d986596c196593041f7663879d97339e; hash locks, native dependency coverage, image digests and publisher signatures remain open. |
| Backup and recovery | Authenticated manifest, consistency checks, inspection marker first | Four workflows green at 0f65ca2f2d6b5e0a6cff25bff6be49588d8aa769; legacy downgrade, rollback and incomplete operational backup remain. |
| PG-SEC-008 | Optional independently sourced expected manifest SHA-256 | Implemented in Python verifier and PowerShell installer; Windows CI publishes digest in workflow summary and tests mismatch rejection. CI pending. |

## Package integrity usage

Obtain the manifest SHA-256 from the exact successful workflow run summary independently of the downloaded bundle, and confirm the full source commit and intended edition. Run the inspected installer using -Confirmed -ExpectedCommit FULL_COMMIT -ExpectedManifestSha256 FULL_LOWERCASE_SHA256. The Python verifier accepts --expected-commit and --expected-manifest-sha256. Never trust a digest from an untrusted copy of the same package. Existing bundles remain compatible without this optional argument; matching a digest is not digital signature verification. The Python verifier also rejects hardlinked package files. The PowerShell installer does not yet independently reject hard links; filesystem races remain possible.

## Production acceptance gates — all required before claiming production readiness

- All six relevant workflows successful for the exact release candidate commit, including a fresh dependency audit (trigger workflow manually if not invoked by paths); inspect findings and SBOM. Verify edition-specific artifact and manifest digest from trusted CI.
- Lock dependency artifact hashes by supported platform; review native and OS/browser dependencies, container digests and action revisions; sign binaries and establish independently trusted distribution.
- Independent security assessment including real Windows ACLs, local same-account threat model, outbound authorization and browser attacks, secrets, web isolation and backup rollback. No unresolved high/critical findings without documented remediation and retest.
- Disposable Windows install/upgrade/uninstall and scheduler tests, current-user DPAPI enrollment/revocation/expiry; Ubuntu and Secret Service tests. No production vaults or credentials in CI.
- Actual backup and isolated restoration drill; reconcile operational request ledgers and current consent before any activation. Never remove inspection barriers to bypass reconciliation.
- Live supervised self-only pilot: verify provider policy, scope, exact listing, actual request/response and later recurrence observations. No automatic claim of deletion or submission.
- Review provider catalog sources, privacy/consent UX, operational reliability, failure handling, support and rollback. Real-data multi-user and server deployment require separate acceptance.

Status: internal source remediation and synthetic validation are not independent penetration testing, compliance certification or a production release approval. No personal data or secrets used. No release published. Outstanding gates are explicit blockers.
