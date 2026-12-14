# v0.66 — application readiness and practical free discovery

## Delivered in the local pilot
- Encrypted local identity and exposure tracking, self authorization checks, local review history, pause/recovery controls.
- Free grouped browser searches and manually corroborated candidate intake; optional Brave API searches with explicit consent and budget controls.
- 15 documented procedure routes, four supervised email-field prefill adapters and three email request procedures. These are documented/synthetic-tested, not live validated.
- Request tracking, bounded mailbox review, explicit follow-up and renewal approval, operator-attested listing checks and recurring review schedules.
- Windows portable and installed editions, Linux local review timer, Docker synthetic demo, synthetic PostgreSQL laboratory with RLS and encrypted data.
- Backup/rotation inspection copy, operational history comparison and controlled cutover scaffolding.

## Still needed for a DeleteMe-style service
1. Verified current provider-specific discovery and submission adapters with permitted transport, correct scope, and user authorization. Zero live validated automated broker integrations.
2. Broker-specific independent result verification and recurrence checks. Operator attestations are not proof of backend deletion.
3. End-to-end live opt-out pilot using a consenting user's own data; no real requests during CI.
4. A production web application and real data migration, authentication, access control, TLS and tenant isolation validation. PostgreSQL laboratory remains synthetic.
5. Signed release distribution, upgrade compatibility, production backup/restore and security review.
6. Actual free-service operating cost validation. No mandatory subscription, but hosting, mail and API provider charges may apply. No guaranteed continuous unattended removal.
7. Registry provenance, licensing and freshness review. Research records do not equal actionable integrations.

## New implementation
Free discovery can now include three curated research-only domains (Spokeo, Nuwber, BeenVerified), explicitly labeled separately from mapped procedures. Group searches, candidate review and encrypted watch enrollment are available without an API key; discovery of these sites cannot enable email, automated form fill, status probe or removal submission. Select next due group chooses up to five eligible domains for one profile, overdue first, with no request sent until separately approved. Search handoff never completes a watch. Imported unreviewed domains outside these curated lists remain excluded. The research list keeps its existing 90-day expiration; no unsupported freshness extension.

## Source verification, 2026-12-14
Brave documentation https://api-dashboard.search.brave.com/documentation/services/web-search and https://api-dashboard.search.brave.com/api-reference/web/search/post explicitly confirm JSON POST support, added January 27, 2026. This validates the documented transport shape, not a live request or billing eligibility.
Spokeo: historical California DOJ registration https://oag.ca.gov/node/186310 and recent third-party review https://databrokertracker.com/opt-out/spokeo/ identify its listing opt-out. BeenVerified: https://databrokertracker.com/opt-out/beenverified/ describes current policy and blocked form; Norton https://support.norton.com/sp/en/us/home/current/solutions/v2023040613553951 documents a separate search flow. Nuwber: Norton guidance describes a listing-specific removal flow and confirmation. Direct retrieval of the three provider pages was unavailable. No form selectors or new submission routes enabled. Research guidance is not proof of current availability or permission to automate.

Next: prioritize genuinely live-validated, permitted integrations over more synthetic scaffolding. No personal data or network requests in the new tests.