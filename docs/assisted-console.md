# v0.7 — protected assisted operations console

Use the existing Windows/Ubuntu launcher or Docker Compose with a configured token, and visit http://127.0.0.1:8765/operations. The console requires the dashboard token even when the synthetic dashboard allows unauthenticated demo use. It permits only a fixed catalog and explicit state transitions, validates the loopback origin, and requires a CSRF token and attestation for changes. No personal fields or arbitrary URLs. The local HTTP Basic token is not a production authentication system. Keep the port loopback-only. Existing CLI and console share data/operations.db with default local paths; in Docker it is /data/operations.db.

Five reviewed procedures across three organizations. In addition to the two LexisNexis workflows:
- Data Axle: https://www.data-axle.com/privacy-rights-request/ and https://www.data-axle.com/privacy-policy/
- Epsilon consumer request: https://legal.epsilon.com/dsr and https://legal.epsilon.com/us/consumer-information
- Epsilon DMS hashed-email opt-out: https://www.epsilon.com/us/privacy/dms/opt-out/email (limited advertising scope; email verification within 30 days).
Official public guidance reviewed 2026-12-13. This does not validate a live browser adapter, eligibility for every subject or successful submission. Operator follows current official instructions directly; record only actual outcomes. No automated network contact or independent verification. No real case data included in synthetic reports. Acxiom and several people-search sites remain unverified; no purported integrations. The single-subject assisted tracker persists dates and history but requires a person to check its due queue. No notification service yet.
