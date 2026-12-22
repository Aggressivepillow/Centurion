# Automatic sending of pre-approved removal emails (opt-in, off by default)

Added December 16, 2026 at the owner's explicit request. I advised against it, and it should not be enabled for real data until the build has passed owner acceptance.

**Set it up:** Home > Automatic email setup lists every step, shows what is missing and opens the right screen for each one. See [Automatic email setup](auto-email-setup.md).

**What it sends:** only the initial removal email for an exposure whose Removal plan recommendation is "review_email_request" (currently the Apollo, ZoomInfo and Traackr procedures). No follow-ups, recurrence renewals, web forms, verification links or replies.

**How you approve:** select the exposure in Removal plan and choose Standing approval (auto-send). The app shows the exact message (From, To, Subject and body) that would be sent. Approve it and type `SEND AUTOMATICALLY`. The approval:
- pins a SHA-256 digest of From/To/Subject/body (the Message-ID is excluded);
- is used once: the first send attempt consumes it, whatever the outcome;
- expires after 30 days;
- is authenticated with a key derived from the vault key, so an edited or copied approval file is ignored.

**When a scheduled run sends:** at most 3 per run, and only when every check passes at that moment: external actions are running, there is no recovery or migration block, the profile is an active self profile, the procedure was reviewed within 90 days, no request was already sent, the saved Gmail mailbox revision is unchanged, and the freshly built message matches the approved digest exactly. Any profile edit, mailbox change or procedure text change means the message differs, so it is not sent and the approval is dropped. A transport failure is recorded as delivery uncertain and never retried.

**Proactive requests (Phase 1, added December 19, 2026 at the owner's request):** Removal plan > Automatic email requests lists the initial request for every reviewed email route (currently Traackr, Apollo and ZoomInfo) that has not been sent for the chosen self profile, without waiting for a discovery finding. You see every exact message, then type `SEND AUTOMATICALLY` to grant one approval per message. These approvals follow the same rules as above (digest-pinned, single use, 30-day expiry, at most 3 per run, ledger duplicate guard, Pause stops them). Brokers without a reviewed email route are never emailed automatically.

**Needs:** the optional OS-protected local review key, an enrolled saved Gmail mailbox (Mailbox authorization) and a scheduled task. In the one-folder app, the dialog offers to register it for you (`overwatch.ps1 -Action Schedule -Job AutoSend`, typed `REGISTER`). That task always runs the build named in `current.txt`, so updates and rollbacks carry over, and it refuses to run if the payload fails its manifest check. Outside the one-folder app use `deploy/windows/register-auto-send.ps1`.

**Gmail sign-in expiry:** if your Google OAuth client is in "Testing" publishing status, Google expires its refresh tokens after 7 days. A scheduled run then cannot send and records nothing as sent; sign in again under Mailbox authorization. See Google's OAuth 2.0 documentation on refresh token expiration.

**Main window line:** the line under the title says whether automatic emails are off, approved or paused. It counts unexpired approvals in the approvals file. It is display only: it cannot authenticate the file without the vault key, and it does not know whether the daily task is registered.

**Stop it:** Removal plan > Revoke standing approvals, pause external actions, revoke the local review key, or unregister the `PrivacyGuardian-AutoSend` task (one-folder: `overwatch.ps1 -Action Unschedule -Job AutoSend`).

**After a send:** a count-only reminder appears. SMTP acceptance is not removal. Review replies and record outcomes as usual.

Tests (`tests/test_auto_send.py`, `tests/test_batch_review_ui.py`) use a fictional profile, a fake OS protector and a fake mail transport. No real email has been sent by this feature.
