# v0.2 development milestone

Vault and registry are offline library components. The demo web application remains synthetic-only; no routes expose identity data. Do not enter real personal information until the authenticated application and deployment threat model have been validated.

## Vault
AES-256-GCM with fresh random 96-bit nonces and profile ID bound as authenticated associated data. The caller provides a separate 32-byte key; no key stored in SQLite. Authorization type and identity attributes encrypted together. Unsupported fields are rejected. Transactional key rotation and consistent SQLite backups are implemented. Old backups require their old key; securely retain keys outside GitHub. Logical profile deletion is not forensic erasure and old backups may retain ciphertext. A database snapshot can be restored to a new path with its corresponding key. File permissions, secret storage, crash-safe key rotation orchestration, authenticated user access, passkeys, revocable consent records, audit logs and backup retention remain production tasks.

## Registry
24 original candidate records, manually curated as research targets, not verified active broker integrations. No third-party dataset copied. Candidate domain names and official opt-out procedures require independent validation; live official pages could not be retrieved during this milestone. External imports cannot set adapter, approval or verification metadata. Explicit documentation metadata expires after 90 days. A candidate or documented procedure is not an operational adapter. No network actions are implemented. The demo database is separate from the registry and vault.

## Acceptance
CI exercises encryption, wrong keys, tampering, cross-record ciphertext substitution, key rotation, backup recovery, logical deletion, candidate import and validation, and previous lifecycle behavior. Tests use synthetic data only. This milestone is not a production security certification.
