# Previous provider removal history and adult local consent

Select the correct identity in Identity vault. An adult representative profile requires explicit consent at creation and a separate 90-day local-only attestation before importing or viewing prior provider history. This is an operator attestation, not independently authenticated consent, a legal power of attorney, or permission for external actions. Existing representative external-action gates remain unchanged. No dependent/minor support or remote accounts.

Use Previous removal history to type or paste a normalized CSV with exactly:
```csv
provider,broker_domain,reported_date,status
incogni,example.com,2026-12-13,reported_removed
pentester,example.org,2026-12-13,reported_pending
```
Examples are fictional. Supported provider codes: incogni, pentester, other. Statuses: reported_removed, reported_pending, reported_failed, reported_unknown. No native export format from either provider has been verified; normalize locally. Only lowercase bare domains and ISO dates not in the future. All-or-nothing validation; 500 rows/import, 3000 distinct rows/profile. Duplicate rows ignored. No raw reports, URLs, credentials or identifying attributes required. No network. No exposure or removal state is changed and no watch is enrolled. Provider claims are not proof of absence or deletion.

Records and consent metadata reside inside the existing encrypted profile payload (no new database or plaintext index); existing profile backup/rotation mechanisms cover that payload. Withdraw by revoking the profile; expired/revoked profiles cannot view or import history. Clear imported history even after revocation, or delete the profile using existing controls; backups and other operational ledgers may retain records. No secure erasure guarantee. Separate representative authority verification, full lifecycle deletion, broker-specific controls and recurring multi-person workflows are future work.
