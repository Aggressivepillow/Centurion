# Private-use desktop qualification and next development priorities

Scope confirmed by the maintainer on 2026-12-14: personal use and individually consenting close friends and family, zero mandatory subscription cost. No public signup, hosted real-data service, billing, commercial SLA, automatic updater, paid Authenticode or enterprise release infrastructure. The Windows desktop is the priority; optional browser automation is separately qualified. Local-only operation does not eliminate privacy, vulnerability, consent or legal obligations.

## Evidence and remaining gates

| Gate | Evidence / current state |
|---|---|
| Windows desktop and browser packaging | Passed 1900c13241ad4417399dd4fe0d2fbb9921348a6e, runs 49451974634 and 49451974519 |
| Application tests including detached signature negative cases | Passed same commit, run 49451974636 |
| Python 3.14.11 Windows locked wheel baseline and audit | Passed at 94fde54, audit 49450050925; reassess current dependencies and audit freshness before use |
| Per-user install, tamper refusal, side-by-side rollback and encrypted fixture preservation | CI passed both editions at d5f2bf1 |
| Historical identity vault source/runtime compatibility | CI passed 609cd57, run 49451546603; not arbitrary schema downgrade or all stores |
| Native DLL/PE inventory | Implemented and validated; complete advisory review still open |
| Package authenticity | Offline Ed25519 implemented/tested; no actual publisher key or signed distribution |
| Real Windows host | Unverified: disposable local install, restart, schedule, backup/restore, consent and error handling |
| Live broker procedures | Unverified individually; independently check current terms, eligible rights, exact official endpoint, disclosure and approval before any request |
| Scheduled live discovery/verification | Not authorized; production verification policy catalog remains empty. Local reminders are not external checks |
| Friends/family | Existing adult representative consent and case tooling is local-only; verify scope, consent, revocation and deletion; no assumed authority or cross-subject disclosure |

Container audit has reported unresolved high/critical findings in dashboard and PostgreSQL images. Those components remain blocked for real data, network exposure and distribution. Their failed gates must not be marked green or ignored; they are simply outside a standalone Windows qualification that neither installs nor runs those images. Any common dependency finding must still be assessed for the selected Windows edition. No change to the existing container workflow or release signature logic.

## Owner-only qualification sequence

1. Obtain the exact desktop artifact for a reviewed passing commit from the official GitHub Actions run. Check artifact digest and extracted manifest against independently obtained CI evidence using trusted source; do not launch if mismatched. Start with the smaller desktop edition, no optional browser or mail credential.
2. Use a disposable Windows account/VM, supported patched OS, disk encryption and restrictive data-directory ACLs. Install without administrator rights. Keep the previous build separate. Use only fictional profile attributes in this rehearsal.
3. Exercise identity creation/unlock, direct broker directory search, manual listing evidence, request tracking, review queue, pause, revocation, local reporting and no-network refusal cases. No live broker action or real listing data in this phase.
4. Make and authenticate an encrypted backup into a new directory. Restore into inspection-only storage, verify the expected records and recovery guard. Understand backup-set omissions: request/operational history and OAuth credentials are not all included. Do not resume requests from an old backup or assume full disaster recovery.
5. Register the locked local review task from reviewed source only after selecting the intended verified executable. Verify manual invocation, hourly/logon behavior, freshness, reboot and unregister on the disposable account. Task is not always-on discovery. Leave the optional full-key DPAPI service credential disabled by default.
6. Resolve native advisory review for the chosen edition, document actual local test results and explicit acceptance of remaining risks. The first real-data pilot must be separately approved by the owner: use only the owner's own profile, minimum necessary attributes and one revalidated manual provider route. Review actual response; do not equate absence or claims with backend deletion. No real information, screenshots, secrets or logs in GitHub.
7. Expand one route at a time, keeping all external actions explicitly approved. Only add OAuth or browser assistance if needed and after its dedicated synthetic/authorized test. No unattended external activity without affirmative scoped permission and independent execution validation.

## Close friends and family

Prefer separate Windows accounts or their own installations and independent passphrases/keys. Do not share your unlocked vault, wrapped key, credentials or backups. If an adult explicitly asks for assistance, use the representative local consent/case workflow with scoped, time-bounded authorization, and verify that the provider accepts the requested representative role. Have the subject complete identity verification and submissions when required. Revocation stops future assisted actions; no assumption of authorization from relationship, residence or access to data. No child profile pilot or sensitive document collection without a separate reviewed lawful process. Private package sharing uses offline signed manifest and independently conveyed public fingerprint; never transmit the private key, and verify installer source separately. No public distribution or automatic update.

## Ordered next work

A. Practical Windows first-run and local maintenance usability; native dependency review and an owner-operated synthetic acceptance checklist.
B. Expand useful manual broker routes from independently revalidated public official sources and improve review queue, recurrence and local discovery reminders. Directory record count is not integration coverage.
C. Test actual Windows scheduling, backup, recovery and owner-only assisted workflow on a disposable account; record evidence without private data.
D. Only after qualification and explicit approval, a single owner manual request; later extend adult representative workflow. Keep server architecture, commercial signing and public release work deferred unless scope changes.

This is a scope and qualification decision, not a statement that live removal, unattended monitoring, or actual personal deployment is approved. No provider account, paid service, data collection or external action was initiated.

## Current qualification evidence — 2026-12-15

Supersede the earlier workflow references for the desktop acceptance baseline with b704208: application 49494357022, desktop 49494356982 and browser 49494357140 passed. See private-windows-acceptance.md for the independently verified desktop and installer artifacts and exact manifest. Application tests at documentation commit 0cca511 (49495530406) passed. Full operational backup inclusion is now optional; operational ledgers are sensitive plaintext metadata and require encrypted destination storage. Recovery comparison never activates or authorizes replay. The upgraded CRT candidate full regression passed separately, not promoted pending applicable redistribution authorization. Last cross-platform dependency audit passed at 9c0417c; it is not native binary clearance. Optional dashboard and PostgreSQL remain blocked. See private-feature-gap-assessment.md for the ordered private-scope backlog. Local Windows acceptance and publisher key setup are still outstanding.

## Updated verified synthetic desktop candidate

Use 51a23cc, desktop run 49502260321; exact archive and installer bytes independently verified as documented in private-windows-acceptance.md. All 599 application tests passed. Refreshed strict platform dependency audit 49547190553 and application run 49547190568 passed at 111195b (comment/documentation only). Synthetic offline local acceptance is the next gate; no real-data release, native clearance, CRT license approval, publisher signing or optional server clearance implied.

## Integrated libffi 3.8.3 qualification status

At 872a083 all application (622 tests), desktop and browser workflows passed. Independent source candidate passed 890 upstream tests (54 unsupported), 620 application tests, measured frozen/DPAPI compatibility; selected exact qualified upstream binary now in standard development builds. Current CI artifact identities in native-advisory-review-2026-12-15.md are reported, not independently verified yet. Refresh strict Python dependency audit. Before selecting a new synthetic owner acceptance artifact independently verify exact archives, manifest, native identities and license/provenance evidence. Outstanding: native advisory/redistribution review, private offline signing key, signed release authenticity, local disposable Windows acceptance. No real-data approval or server deployment; no requirement to purchase signing certificates for private use.

The 872a083 desktop and installer archives have now been independently verified (120 payload files, 83 native records, both archive digests and exact installer source blob). Refreshed Python audit 49588908351 passed. Current acceptance reference and owner-only offline signing commands are in private-windows-acceptance.md and release-integrity.md. Remaining native advisory and CRT licensing review, actual publisher signing and local disposable acceptance are unresolved. No distribution or real-data approval.

At 502fa30 all five standard workflows passed; independently verified desktop/installer/native artifacts and updated owner-only acceptance baseline in private-windows-acceptance.md. Owner-local system CRT experiment passed 49658463529 at 6cd6d57; exact system-loaded 14.52.37029.0 identities and local SQLite confirmed in independently downloaded evidence. This is a viable tested alternative to distributing newer app-local DLLs, but the actual owner machine and latest derivative remain untested. Current ordinary package still includes older baseline CRT. Private signing remains unperformed, residual native advisories remain documented, and real-data use remains unapproved. Do not infer server/container clearance from synthetic integration.

## Full profile editor candidate — 2026-12-16

Selected 016f9a1 desktop artifact 17034314104 for synthetic owner testing. All five push workflows passed; exact downloaded acceptance 49880038107 and strict dependency audit 49880042407 passed. Exact identities and owner steps are in private-windows-acceptance.md and windows-test-quickstart.md (new editor checks E01–E11). Owner-run local acceptance, native advisory/CRT redistribution review, signing key custody and real-data approval remain open.

## Owner automation candidate — 2026-12-16

Selected 33640e5 desktop artifact 17044503357 (supersedes 016f9a1) for synthetic owner testing. Application, desktop and browser workflows passed; exact downloaded acceptance 49898174088 passed, including the owner script's scheduler rehearsal. The PostgreSQL synthetic workflow failed only on a Docker Hub 429 rate limit before running code. Opt-in scheduled discovery, scheduled backups and auto-send are off by default and unqualified for real data. Owner-run local acceptance, native advisory/CRT redistribution review, signing key custody and real-data approval remain open.

## Research leads and letter law candidate — 2026-12-17

Selected 2ad251e desktop artifact 17164298602 (supersedes 33640e5) for synthetic owner testing. Application, desktop and browser workflows passed; exact downloaded acceptance 50158584815 passed, including the owner script's scheduler rehearsal; strict dependency audit 50158489141 passed. Exact identities and new owner checks L01–L04 are in private-windows-acceptance.md and windows-test-quickstart.md.

Selected 26dd0f0 desktop artifact 17245705762 (supersedes 2ad251e) for synthetic owner testing. It adds automated owner checks (`--owner-ui-checks`, owner script step S03) covering Q01–Q10, E01–E11 and L01–L04; all 25 passed in the packaged app on Windows. Exact downloaded acceptance 50340045361 and strict dependency audit 50340160614 passed. Exact identities are in private-windows-acceptance.md and windows-test-quickstart.md.

Selected dcc236e desktop artifact 17249638668 (supersedes 26dd0f0) for synthetic owner testing. It remembers the light/dark choice (owner report on 26dd0f0); all 25 automated owner checks passed in the packaged app on Windows. Exact downloaded acceptance 50352252037 and strict dependency audit 50352256639 passed. Exact identities are in private-windows-acceptance.md and windows-test-quickstart.md.
