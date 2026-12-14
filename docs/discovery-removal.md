# v0.3 development milestone — discovery and removal core

## Discovery
An offline fixture scanner validates listing IDs, broker domain and HTTPS URL. It accepts only reserved .invalid domains. Exact normalized name or alias plus two independent corroborating fields including email or US phone are required for high confidence. Any conflicting provided strong identifier results in review. Name alone remains review; different name is no match. This is deliberately conservative, not an accuracy guarantee. Synthetic examples are not actual broker search results.

## Removal
A separate encrypted SQLite case store uses a caller-supplied 256-bit case key (distinct from the identity vault key). HKDF-derived HMAC indexes deduplicate subject/broker/listing combinations; evidence is encrypted and raw discovered identity attributes are not persisted. State, opaque IDs, time and attempts are plaintext metadata; do not treat this as full database encryption. Explicit review and current subject authorization are required before approval; authorization is checked again for simulated submission. Duplicate transitions fail. Simulated confirmation is distinct from simulated absence, blocked/inaccessible verification leads to manual review, recurrence requires reapproval. Due dates are persisted; follow-up transition is time-gated; maximum three synthetic submissions per case. No external action occurs and no job worker consumes these new case due dates yet. The current three-attempt budget is intentionally conservative and will need reviewed reset/escalation policies for recurring real-world cases.

Local deletion, public listing removal and sale opt-out previews are differentiated. Preview uses only documented registry field allowlist. No email sends, API calls, browser sessions or live form submissions. Do not log or export previews containing sensitive attributes. A current documented procedure is not an independently validated adapter or authorization. Review flags are internal prototype arguments, not authenticated consent or audit proof.

## Deferred integration and validation
Official broker procedure searches did not yield usable verification evidence for this batch. No broker was promoted to verified/live. Playwright, site-specific parsers, search APIs, permission-aware rate limits, actual evidence capture, secure authenticated UI, revocable consent, real task worker, case key rotation and backups, delivery idempotency, verified observation provenance, email and manual interaction are future milestones. No CAPTCHA bypass, access-control evasion or unattended real submission.

Tests use synthetic identities and reserved domains. This milestone is not a production privacy service and the existing web dashboard remains synthetic-only.
