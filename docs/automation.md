# Automation options (December 16, 2026)

Owner request: automate as much as practical. Items 1–6 keep the assisted-only rule that every external action is approved individually. Items 7–9 loosen that rule. They are **off by default**, need explicit opt-in in the app, and should only be used after the build has passed owner acceptance.

| # | Feature | Default | Where | Loosens a safeguard? |
|---|---|---|---|---|
| 1 | One-command owner acceptance | n/a | `scripts/run-owner-acceptance.ps1` | No |
| 2 | Layout and keyboard checks | CI | `tests/test_desktop_layout_accessibility.py` | No |
| 3 | Next-day scheduler check | n/a | `scripts/check-scheduled-review.ps1` | No |
| 4 | Batch review queue | Manual | Removal plan > More tools > Batch review queue | No: each item is still approved individually |
| 5 | Count-only reminders | Off | `register-review.ps1 -Notify` | No |
| 6 | Weekly official-route check | Weekly CI | `.github/workflows/route-check.yml` | No: public pages only |
| 7 | Scheduled self-discovery, notify only | Off | Exposure review > Scheduled discovery (opt-in); `register-scheduled-discovery.ps1` | Yes: unattended searches, stored API key |
| 8 | Scheduled encrypted backups | Off | Maintenance > Scheduled backups (the release build also sets up the daily run; from source use `register-scheduled-backup.ps1`) | Uses the optional OS-protected local review key |
| 9 | Automatic sending, pre-approved only | Off | Removal plan > Standing approval (auto-send); `register-auto-send.ps1` | Yes: sends without asking again |

Items 7–9 all need the optional OS-protected local review key (Maintenance > Enroll OS local review key; see service-credentials.md). That key lets software running as your Windows account unlock the vault. Use it only on a trusted, encrypted, single-user account. All three stop when external actions are paused, when the vault is in inspection recovery, or when the local review key expires (30 days) or is revoked. Each writes a status file that contains only counts and times.

## 7. Scheduled self-discovery (notify only)
- Runs up to 1–5 due discovery-watch searches per run for one enrolled self profile. It uses the existing Brave Search API path, which sends only the legal name and the broker domain, and keeps the 60-second spacing and the 100-per-month local cap.
- The API key is stored with OS protection, bound to the data directory, and expires after 30 days. Enrolling again replaces it; Revoke deletes it.
- Provider terms limit storing results, so it keeps only the number of new unverified candidates per broker and shows a count-only reminder. Use Search for me to see the pages. It never records observations, completes watches or contacts brokers.
- A provider-side billing limit is your responsibility; the local cap is not a billing control.

## 8. Scheduled encrypted backups
- Each run writes an authenticated backup (PG-BACKUP-2, or PG-BACKUP-3 if you include the operational ledgers) to a new `PG-auto-<UTC time>` folder in a destination outside the data directory, then verifies it.
- It keeps the newest N copies (1–60). It deletes only older `PG-auto-*` folders that it can verify as backups; other folders are never touched.
- Backups keep the passphrase-wrapped key, so restoring still needs your passphrase. Put the destination on encrypted storage. Operational ledgers contain sensitive plaintext metadata.
- Runs stop while external actions are paused, because the local review key is unavailable then.

## 9. Automatic sending (see auto-send.md)
Only initial removal emails for the reviewed email procedures, one standing approval per exposure, single use, 30-day expiry, at most 3 per run. Details and limits are in auto-send.md.

## Not automated
Official web forms are still filled in by you (no automatic data entry, CAPTCHA handling or submission). Follow-ups, renewals, verification links, mailbox replies and representative (friends/family) requests are not automated. No live use of items 7–9 has been tested. Run them first with fictional data on a disposable account.
