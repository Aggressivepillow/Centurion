# Privacy Guardian 0.68 — historical release-candidate pilot checklist

For current scope, see [private-use-readiness.md](private-use-readiness.md). The standalone Windows desktop pilot is now a separate qualification track from experimental Docker/PostgreSQL; the checks below describe earlier broader release criteria. This does not approve real-data use.

## Implemented in source
- 18 reviewed assisted form procedures and 3 email procedures; 4 email prefill adapters and optional PDL full-name assistance. Directory candidates are not verified integrations.
- Inmar privacy rights handoff: https://www.inmar.com/about/privacy-policy links https://inmar.bigidprivacy.cloud/consumer/. Official policy reviewed 2026-12-14. Dynamic portal requires JavaScript; no live form inspection or submission. Applicable rights depend on residence and relationship; business-customer data requests may need to go to that customer.
- PDL optional legal name: only a unique visible empty editable input with type=text and autocomplete=name is eligible, and separate literal approval is required. No name splitting or field inference. If absent or ambiguous, finish manually. Existing email-only routes remain available. Browser scripts may receive fields before submission. Revocation or pause during field inspection stops further disclosure but cannot retract previously entered data.
- Literal observation attestations and vault-directory binding; local monitoring, renewal gates, destination allowlist, encrypted backups, diagnostic and restore tooling.
- Weekly dependency audit; last pre-candidate audit run 49369244327 passed. Recheck all current candidate workflows before using the package.

## Automated candidate acceptance
Require green application tests, Windows desktop build, optional browser build, Docker smoke, and a fresh dependency audit. Version changes trigger all five workflows. Inspect full commit-specific artifacts and verified package manifests. Browser smoke uses intercepted fictional pages, never real data. Source tests include local email and supervised form lifecycle, recurrence, and authorization refusal paths. Candidate builds remain unsigned.

## Human and environment gates (not yet passed)
1. Install both builds on disposable Windows test systems, verify manifests against trusted source, test clean install/upgrade/uninstall, scheduled task and restart, DPAPI, backup and restore.
2. Test Ubuntu timer and optional Secret Service on a disposable system; verify expiry and revocation.
3. Use an authorized dedicated mailbox to verify OAuth provider scopes and delivery/reply behavior; never reuse production credentials in CI.
4. Confirm provider terms, current form structure, request scope, eligibility and minimal disclosure for each selected live route. Start with one explicitly approved self request. Check actual provider response and repeated listing absence; do not infer backend deletion.
5. Independent application/host/network security review, exact platform dependency lock/audit, publisher signing and trusted distribution before declaring production-ready.
6. No public deployment of the synthetic dashboard or real-data PostgreSQL migration until separate architecture and authorization validation.

No real profile data, tokens, screenshots of personal listings, or credential files in GitHub. No automatic submission, CAPTCHA handling, identity-document collection or production release publication. There is no promise of removal from every broker; new routes require independent documented review and a matching host allowlist.
