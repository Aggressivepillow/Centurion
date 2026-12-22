# Automatic sending of pre-approved removal emails (opt-in, off by default)

Added December 16, 2026 at the owner's explicit request. I advised against it, and it should not be enabled for real data until the build has passed owner acceptance.

**Set it up:** Home > Automatic email setup lists every step, shows what is missing and opens the right screen for each one. See [Automatic email setup](auto-email-setup.md).

**What it sends:** only the initial removal email for an exposure whose Removal plan recommendation is "review_email_request" at one of the 27 companies listed under Who can be emailed. No follow-ups, recurrence renewals, web forms, verification links or replies.

**How you approve:** select the exposure in Removal plan and choose Standing approval (auto-send). The app shows the exact message (From, To, Subject and body) that would be sent. Approve it and type `SEND AUTOMATICALLY`. The approval:
- pins a SHA-256 digest of From/To/Subject/body (the Message-ID is excluded);
- is used once: the first attempt to hand the email to the mail server consumes it, whatever the outcome. If the Gmail sign-in or the mail server connection fails before that, nothing was sent and the approval waits for the next run;
- expires after 30 days;
- is authenticated with a key derived from the vault key, so an edited or copied approval file is ignored.

**When a scheduled run sends:** at most 3 per run and 3 per day (a second run within 20 hours shares the same allowance, and matching requests you sent by hand count), and only when every check passes at that moment: external actions are running, there is no recovery or migration block, the profile is an active self profile, the procedure was reviewed within 90 days, no request was already sent, the saved Gmail mailbox revision is unchanged, and the freshly built message matches the approved digest exactly. Any profile edit, mailbox change or procedure text change means the message differs, so it is not sent and the approval is dropped. If the connection fails once the email is being handed over, the request is recorded as delivery uncertain, never retried, and the run stops.

**Proactive requests (Phase 1, added December 19, 2026 at the owner's request):** Removal plan > Automatic email requests lists the initial request for each of the 27 companies below that has not been sent for the chosen self profile, without waiting for a discovery finding. Nothing is included at first. You read each exact message and choose Include or Skip, then type `SEND AUTOMATICALLY` to grant one approval per included message. These approvals follow the same rules as above (digest-pinned, single use, 30-day expiry, at most 3 per run, ledger duplicate guard, Pause stops them). Brokers without a reviewed email route are never emailed automatically.

**Needs:** the optional OS-protected local review key, an enrolled saved Gmail mailbox (Mailbox authorization) and a scheduled task. In the one-folder app, the dialog offers to register it for you (`overwatch.ps1 -Action Schedule -Job AutoSend`, typed `REGISTER`). That task always runs the build named in `current.txt`, so updates and rollbacks carry over, and it refuses to run if the payload fails its manifest check. Outside the one-folder app use `deploy/windows/register-auto-send.ps1`.

**Gmail sign-in expiry:** use Google's Personal mode for a new Google project (console.cloud.google.com/auth/overview/personal). Google says those apps have no 7-day limit, verification or unverified-app warning, and work only for the account that created them ([Google's help](https://support.google.com/cloud/answer/15544987), read December 22, 2026; not yet tested with a real account here). Existing projects cannot be switched. If your Google OAuth client is in "Testing" publishing status, Google expires its refresh tokens after 7 days. A scheduled run then sends nothing, keeps your approvals and tells you. Reconnect the same address in Automatic email setup. A different address changes the emails, so those approvals are dropped. See Google's OAuth 2.0 documentation on refresh token expiration.

**Who can be emailed:** the owner approved this list on December 21, 2026. Each address is fixed in `auto_send.py`, so adding a company to the general email catalog does not add it here.

- People-search sites, sent first: BeenVerified, PeopleLooker, Ownerly, InfoTracer, RecordsFinder, StateRecords, CourtCaseFinder, SearchQuarry and Pipl. Their own pages, read December 21, give an email address for privacy requests. BeenVerified, PeopleLooker and Ownerly describe these as state privacy rights, and Pipl's email option is described mainly for EU, UK and Swiss residents, so any of them may decline. These letters also give your city and state, taken from the first address in your profile, because a name and email rarely identify a listing. The street and postal code are never included. If the city and state cannot be read clearly, they are left out.
- Record-search sites added when the owner asked for as many sources as possible: CourtRecords.us and PropertyChecker, both run by InfoPay. The same address appears on the opt-out pages of 48 state sites such as alabamacourtrecords.us, so one CourtRecords.us email names all of them. Letters include city and state as above.
- Business contact and marketing companies: Traackr, Apollo, ZoomInfo, Aidentified, Allant, Aviato, Circana, Clay, Cognism, Converge Marketing, Persistent ID, RealSource Data, SimioCloud, Site Impact, Snov.io and US Marketing Group.

The other 41 companies in the email catalog stay one at a time. Their pages could not be read again, need a device ID, portal or fixed wording, or cover only one state, profession or account type.

An email tells the company your name and email address even if it has no record of you. No reply, a refusal or a request to verify who you are is possible. If you already sent a company's web form, skip its email.

**Main window line:** the line under the title says whether automatic emails are off, approved or paused. It counts unexpired approvals in the approvals file. It is display only: it cannot authenticate the file without the vault key, and it does not know whether the daily task is registered.

**Stop it:** Removal plan > Revoke standing approvals, pause external actions, revoke the local review key, or unregister the `PrivacyGuardian-AutoSend` task (one-folder: `overwatch.ps1 -Action Unschedule -Job AutoSend`).

**After a run:** the result is saved first, then a count-only reminder appears if anything was sent or failed. SMTP acceptance is not removal. Review replies and record outcomes as usual.

Tests (`tests/test_auto_send.py`, `tests/test_batch_review_ui.py`) use a fictional profile, a fake OS protector and a fake mail transport. `tests/test_auto_send_end_to_end.py` runs the real TLS and SMTP client code (and the real Google client where it is installed, as on Windows) against a simulated mail server on the same computer, including failed sign-ins, lost connections and a crash after sending. No real email has been sent by this feature.
