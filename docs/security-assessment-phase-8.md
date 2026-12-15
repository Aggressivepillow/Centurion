# Security assessment phase 8 — recent verification controls
Reviewed source at ff21b855ab945a4042c4cbe785b19116368619dc: verification_readiness, verification_execution_state, verification_worker, local_storage, lab_api, security, associated tests and previous assessment. This is targeted source review, not a repository-wide penetration test.

## PG-SEC-009 — dependent approval withdrawal
Finding: execution state validated its own current snapshot but did not require continued presence of the readiness approval that authorized its creation. Withdrawal could leave a synthetic rehearsal eligible. Production catalog is empty and no external transport is enabled, so no live unauthorized access was demonstrated.
Remediation: HMAC-covered digest of original parent approval, required at execution reads and before publishing transitions. Old unbound state fails closed. Tests cover withdrawal with active reservation, replacement and legacy state. CI pending. Retained reservation requires reconciliation; no completion hint is published after detected withdrawal.
Residual: local same-account rollback, direct unsupported writers, filesystem race windows and non-atomic cross-store authorization checks remain. No OS isolation claimed.

## Reviewed existing controls and outstanding work
Local storage rejects direct links, hardlinks and reparse points; ancestor paths, existing ACLs and race conditions remain unverified. Lab API checks loopback host/peer, origin, bearer sessions, body bounds and synthetic scope; review was not an adversarial test. Current Windows/native scheduler, keyring, dependency audit, package signing, live provider permission and production isolation gates remain open. No actual personal data, broker contact, credential or external request used.
