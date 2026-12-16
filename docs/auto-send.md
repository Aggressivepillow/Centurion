# Automatic sending of pre-approved removal emails (opt-in, off by default)

Added December 16, 2026 at the owner's explicit request. I advised against it, and it should not be enabled for real data until the build has passed owner acceptance.

**What it sends:** only the initial removal email for an exposure whose Removal plan recommendation is "review_email_request" (currently the Apollo, ZoomInfo and Traackr procedures). No follow-ups, recurrence renewals, web forms, verification links or replies.

**How you approve:** select the exposure in Removal plan and choose Standing approval (auto-send). The app shows the exact message (From, To, Subject and body) that would be sent. Approve it and type `SEND AUTOMATICALLY`. The approval:
- pins a SHA-256 digest of From/To/Subject/body (the Message-ID is excluded);
- is used once: the first send attempt consumes it, whatever the outcome;
- expires after 30 days;
- is authenticated with a key derived from the vault key, so an edited or copied approval file is ignored.

**When a scheduled run sends:** at most 3 per run, and only when every check passes at that moment: external actions are running, there is no recovery or migration block, the profile is an active self profile, the procedure was reviewed within 90 days, no request was already sent, the saved Gmail mailbox revision is unchanged, and the freshly built message matches the approved digest exactly. Any profile edit, mailbox change or procedure text change means the message differs, so it is not sent and the approval is dropped. A transport failure is recorded as delivery uncertain and never retried.

**Needs:** the optional OS-protected local review key, an enrolled saved Gmail mailbox (Mailbox authorization) and `deploy/windows/register-auto-send.ps1`.

**Stop it:** Removal plan > Revoke standing approvals, pause external actions, revoke the local review key, or unregister the `PrivacyGuardian-AutoSend` task.

**After a send:** a count-only reminder appears. SMTP acceptance is not removal. Review replies and record outcomes as usual.

Tests (`tests/test_auto_send.py`, `tests/test_batch_review_ui.py`) use a fictional profile, a fake OS protector and a fake mail transport. No real email has been sent by this feature.
