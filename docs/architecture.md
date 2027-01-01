# Architecture and delivery gates

This is the original plan, kept for background. The app that exists today is the Windows Tk desktop with an encrypted vault, reviewed
broker routes and Gmail sending. See [HANDOFF.md](HANDOFF.md) for its current state.

## Approved working scope
Personal and consenting family profiles; self-hosted Ubuntu; browser dashboard and eventual Windows client; no mandatory paid APIs; optional local AI; private source repository recommended; possible future commercialization. Working name: Centurion.

## Release sequence
1. Foundation: synthetic state machine, persistent job schedule, event history, read-only local web dashboard, tests. No actual personal data or broker actions.
2. Vault: authenticated encryption with envelope keys, recovery and rotation, redacted logs, authorization/consent records, authenticated dashboard with passkeys or MFA, CSRF protections, encrypted backup/restore tests. No real data until threat model and tests pass.
3. Registry: independently sourced official broker links, provenance, jurisdiction, last-verified timestamp, approved fields, supported method, rate limits, licensing separation. Registry metadata does not imply integration coverage.
4. Discovery: permitted public lookup or official API; positive matching on multiple attributes, ambiguity to human review. Never query unauthorized subjects. Avoid logging query URLs containing PII.
5. Removal: versioned broker adapters, dry-run previews, approved recipients and fields, idempotency keys, per-site limits, retries with backoff, human CAPTCHA/identity verification, explicit distinctions between deletion, suppression, sale opt-out and deindexing. No evasion of site restrictions.
6. Mail: dedicated mailbox, scoped OAuth, verify domain and confirmation destination; no arbitrary link following or attachment execution. Separate broker claim from independently observed absence.
7. Recurring checks: persistent schedules, leases, bounded retries, manual queue, recurrence events. Production defaults 7–30 days subject to site constraints.
8. Reporting: count actual verified public absence separately from confirmation, inaccessible sites and pending requests. No invented exposure score.
9. Additional privacy services: search removal, breach notification via permitted sources, account closure with explicit confirmation.
10. Optional local AI: untrusted webpage/email parsing only; cannot grant permissions, send PII or execute arbitrary commands. Deterministic policy checks.
11. Deployment: PostgreSQL, Celery/Valkey, Docker Compose, private access, encrypted backups; React/Tauri clients as warranted.
12. Validation: adapter fixture tests, security testing, authorized pilot, recovery drills, documented limitations. Production release only after validation.

## Data handling
Never store real profile data, credentials, raw mailbox contents, screenshots or exports in GitHub or CI. Do not routinely collect SSNs or identity documents. Consent and minimum disclosure per subject and recipient. No shared broker dataset imported at this stage. Commercial dataset licensing must be reviewed before distribution.

## Prototype limits
These describe the first web prototype, not the Windows desktop.

SQLite and server-rendered HTML intentionally reduce dependencies at this stage. The demo is single-process oriented; no auth, encrypted vault, distributed worker, broker adapters, email, or external monitoring. All events are synthetic and must not be represented as completed removals. The API/dashboard is read-only and restricted to loopback by launch instructions, not by built-in authentication.
