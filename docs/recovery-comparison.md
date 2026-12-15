# Recovery comparison (inspection only)

When a surviving current data directory is available, close every application instance and stop scheduled reviews. Run:

```
python -m privacy_guardian.backup_cli compare BACKUP_DIRECTORY CURRENT_DIRECTORY
```

Enter both vault passphrases at the prompts. Only authenticated operational PG-BACKUP-3 backups are supported. The current reference must contain the required operational ledgers and cannot be an inspection recovery or retired/pending migration. The directories must be independent. No external calls, writes, credentials copied, activation, or automatic consent or request merges are performed.

The report contains only member names and states: unchanged, different, backup_only, or current_only. Operational database comparisons use validated logical digests; encrypted identity/exposure stores, key wrappers and verification attempt history use conservative byte comparisons. A changed file does not establish which individual records changed or whether consent was withdrawn. Identical files do not establish that a backup is current or that any request is safe to repeat. File stability checks are not a global lock or a defense against a malicious same-account process. Close other processes before use. No live directory available means manual reconciliation is still required. Never remove the recovery barrier based on this report.

## Desktop access

In Removal plan, pause external actions. Stop other instances and scheduled reviews, then choose Maintenance / Compare operational backup. Confirm offline operation, select the original authenticated PG-BACKUP-3 folder, and enter the backup and current vault passphrases. Results appear in the maintenance panel as member-level statuses only. The existing Compare recovery copy action is separate and applies to staged key-rotation copies. The desktop wrapper requires an explicit confirmation and checks the pause before and after comparison. It never resumes operations. This is not a global lock or proof of current consent. Synthetic tests exercise the desktop core; manual GUI acceptance remains required.

## Aggregate consent reconciliation

The comparison also authenticates profile payloads read-only and compares stable profile IDs at the same local calendar date. It reports counts of matched and unmatched profiles, changed authorization and consent records, current revocations, lost history/case permission and expired or non-current permissions among matched profiles. Categories overlap; backup-only means absent from this reference, not proven deletion. No names, IDs, attributes or consent dates are returned (only the comparison date). This does not prove the current directory belongs to the same lineage, that permission remains valid outside the application, or that an old permission can be reused. No automated changes or activation. The report must be interpreted manually; a zero count does not eliminate review.

## Request reconciliation

The report additionally compares manual records by procedure and email records by exact profile/procedure pair, detecting added or missing entries, changed rows, state and request ID changes, event history and follow-up differences. Uncertain delivery states include reserved, followup_reserved and delivery_uncertain; current review-required counts also include manual_review and recurrence (not all date-based reminders). Counts overlap; history changes include new or missing histories. Results contain no identifiers, broker names, message digests or contact details. Matching is not proof of common lineage, absence is not proof that a request was never sent, and SMTP acceptance does not prove removal. Encrypted listing cases and independently managed requests still require separate manual review. Never replay or merge requests or remove the recovery barrier based on the comparison.
