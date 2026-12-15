# Readiness gates — private desktop and separate experimental server tracks

**Scope decision (2026-12-14):** The maintainer confirmed personal use and close friends/family only. The controlling desktop qualification checklist is [private-use-readiness.md](private-use-readiness.md). Earlier production gates below are retained as historical context and as requirements for any future hosted or commercial deployment, not blanket prerequisites for a Windows-only synthetic rehearsal. No existing security gate, broker permission control or vulnerability finding is waived.

Implemented in the local development pilot: encrypted self profile/exposure storage, assisted reviewed procedures, supervised browser handoff/prefill, individually approved email submissions (including saved Gmail), duplicate prevention, read-only mail correlation, recurrence and follow-up rules, local scheduled reminders, opt-in OS-protected credentials, encrypted backup/rotation and offline cutover, local reports, search/advertising/account assistance, optional password range checks. Mandatory subscription cost is zero; optional API/provider access may have charges. Source and CI must contain only fictional data.

Validation gates:
- Automated unit tests and Windows executable builds are not proof of live broker removals. Check current commit's workflow outcomes, not prior version's artifacts.
- Docker smoke workflow builds and exercises only synthetic dashboard, loopback binding, authentication, non-root UID, dropped capabilities, read-only root, persistence and invalid Origin refusal. No real vault/API deployment.
- Current broker procedures need independent source revalidation, provider permission and scoped live pilot; do not infer deletion from provider claim or search failure. Newly discovered brokers remain research-only until verified.
- Real email/provider setup, authorization and restricted scopes must be tested with a dedicated authorized mailbox. No unattended external submission. Native OS scheduled task, keyring and restart validation required.
- Production web architecture, PostgreSQL schema and migration, transactional outbox/worker, per-subject authorization, API authentication, TLS, audit and deployment secrets are not complete. Do not point the synthetic dashboard at real data or expose it publicly. Do not introduce a second database of real records before a validated migration.
- Release version check is advisory only. Signed builds, dependency locking, package authenticity and upgrade recovery remain open.
- No live breach notification processing; HIBP enrollment is external. No actual paid provider or live broker operation is needed for tests.
- Before pilot: verify backup/restore and cutover offline, consent/revocation, refusal paths, network boundaries, error redaction, live procedure scope and logging. Human approval required to perform any live action.

This is an explicit readiness checklist, not a claim that production security validation has been completed.

v0.47: synthetic PostgreSQL queue, schema migrations, restricted runtime role, outbox and isolated subject-record RLS pilot are implemented. This does not establish production end-to-end tenant isolation, real vault migration or live delivery. See docs/postgres-subjects.md.
## v0.68 release-candidate pilot

See docs/release-candidate-0.68.md for the consolidated evidence checklist. Optional PDL full-name prefill requires a unique semantic name input and separate consent, with manual fallback. Inmar's official privacy portal is documented; dynamic fields are not verified. Browser and source tests remain synthetic. The release candidate is not approved for real data by version number alone. No production release, signing or public deployment is authorized by this update.

## First scheduled verification permission review

See docs/verification-permission-review-2026-12-14.md. Four provider groups covering seven mapped domains were assessed, with no affirmative permission established for the exact scheduled HEAD worker. The production policy catalog remains empty. Free manual privacy procedures and scheduled local reminders remain distinct from unattended access. A live pilot is blocked pending provider-specific permission and production execution controls.

## Second scheduled verification permission review

See docs/verification-permission-review-batch-2-2026-12-14.md for indexed official source references on 12 additional mapped domains. Combined preliminary coverage is 19 of 28 mapped domains; no live HEAD policy is approved. LiveRamp documents a customer privacy API, not an established free consumer monitoring API. Full terms and specific permission remain prerequisites. No executable change or live request was made.

## Third scheduled verification permission review

See docs/verification-permission-review-batch-3-2026-12-14.md. Preliminary survey coverage reaches 28/28 mapped domains; Spokeo is separately pending direct revalidation. This is route-level research, not a complete applicable terms review. No affirmative unattended HEAD authorization was established. Keep the production catalog empty; prioritize synthetic integration validation and assisted privacy workflows while the live pilot remains blocked.

## Cross-component lifecycle regression coverage

Added synthetic regression scenarios spanning enrollment, authenticated rehearsal, attempt history, backup/inspection recovery, staged cutover, fresh activation and duplicate throttling after rekey. Activation checkpoints are intentionally excluded from copies. Also exercise revocation during rehearsal and reject adult case state transitions dated before the latest listing inspection. CI results are required to validate these tests; they are not evidence of native Windows operation or live removal.
