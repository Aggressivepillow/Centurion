# v0.14 — Operational exposure observations

This module is an actual local evidence ledger, not a synthetic case store, but collection and verification are operator-assisted. It does not issue automated search requests or scrape. Use a self profile and independently inspect the public listing. Do not enter other people's information. Only exact name plus corroborating attributes can become high-confidence (existing conservative matcher); conflicting attributes or name alone require review. No match is rejected. The prototype has no override for ambiguous matches.

The search helper generates a normal Google or Bing site-restricted query containing the profile name and broker domain only, then opens the user's browser after explicit consent. This discloses name to the search provider; search history, browser extensions and provider logging are outside the application's control. No automated querying, CAPTCHA bypass, or search result ingestion. The listing URL must be HTTPS, within the chosen broker domain, specific and without query/fragment. URL and identity association are encrypted using a separate HKDF-derived key from the local identity key. HMAC deduplication protects against plain-text URL indexes. Raw observed attributes are not persisted. Opaque IDs, record counts and event linkage remain plaintext metadata. Backup the exposure vault alongside the identity vault and wrapped key; key rotation must migrate both (no integrated rotation yet).

Run from source with an unlocked local pilot vault:
    python -m privacy_guardian.exposure_cli search PROFILE_ID BROKER_ID
    python -m privacy_guardian.exposure_cli add PROFILE_ID BROKER_ID
    python -m privacy_guardian.exposure_cli list
    python -m privacy_guardian.exposure_cli open EXPOSURE_ID
    python -m privacy_guardian.exposure_cli record EXPOSURE_ID explicit_absence
    python -m privacy_guardian.exposure_cli history EXPOSURE_ID

Record explicit_absence only after actually checking the same specific listing and observing an explicit not-found indication, never a blocked page, search omission, timeout, or access challenge. These are operator-attested observations, not independent automated verification. A missing public listing is not proof of backend deletion. Blocked or uncertain results schedule a seven-day review; conclusive observations schedule 30 days. Recurrence after previous absence is tracked. Revoked/deleted profiles stop new observations and browser opening; historical encrypted data remains. No automatic scheduling service unlocks this vault; due dates are shown on demand. No actual personal listing or live broker has been tested. Use fictional data until pilot/security validation.

The registry remains research-only; no new verified opt-out procedure was found in this batch. No live removal sends or personal data uploaded.
## Recurrence context retention

The encrypted listing payload retains a recurrence-context flag across blocked, uncertain and ambiguous-identity observations. These still require review and do not count as current verified presence. A subsequent high-confidence positive observation restores the observed-recurrence classification rather than silently downgrading it to ordinary presence. An explicit absence resets the flag; a later positive observation constitutes recurrence again. Older records are compatible without a schema migration: existing observed-recurrence states and last-conclusive absence establish context, but already-lost recurrence context in older inconclusive records is not reconstructed. Review intervals, external approvals and renewal eligibility rules are unchanged.

## Recurrence review cadence

New high-confidence observed recurrences schedule a next-day review rather than a 30-day review, consistently across manual attributes, operator-attested presence and corroborated excerpts. A fresh later high-confidence manual re-add of an already recurring listing records a new positive observation; identical-timestamp duplicates remain idempotent. Other conclusive observations retain 30-day reviews and blocked or uncertain checks retain seven-day reviews. Previously saved schedules are not silently migrated; freshly recheck those listings to apply the new cadence. No request is submitted or authorized by a due date.
