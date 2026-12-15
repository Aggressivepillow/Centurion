# Recovery comparison (inspection only)

When a surviving current data directory is available, close every application instance and stop scheduled reviews. Run:

```
python -m privacy_guardian.backup_cli compare BACKUP_DIRECTORY CURRENT_DIRECTORY
```

Enter both vault passphrases at the prompts. Only authenticated operational PG-BACKUP-3 backups are supported. The current reference must contain the required operational ledgers and cannot be an inspection recovery or retired/pending migration. The directories must be independent. No external calls, writes, credentials copied, activation, or automatic consent or request merges are performed.

The report contains only member names and states: unchanged, different, backup_only, or current_only. Operational database comparisons use validated logical digests; encrypted identity/exposure stores, key wrappers and verification attempt history use conservative byte comparisons. A changed file does not establish which individual records changed or whether consent was withdrawn. Identical files do not establish that a backup is current or that any request is safe to repeat. File stability checks are not a global lock or a defense against a malicious same-account process. Close other processes before use. No live directory available means manual reconciliation is still required. Never remove the recovery barrier based on this report.
