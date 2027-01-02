# Automatic sending of pre-approved removal emails (opt-in, off by default)

Added December 16, 2026 at the owner's explicit request. I advised against it, and it should not be enabled for real data until the build has passed owner acceptance.

**Set it up:** Home > More tools > Setup checklist lists every step, shows what is missing and opens the right screen for each one. See [Setup checklist](auto-email-setup.md).

**What it sends:** only the initial removal email for an exposure whose Removal plan recommendation is "review_email_request" at one of the 32 companies listed under Who can be emailed. It also sends the one status follow-up you read and approved in [Check back](check-back.md). If you turned on [automatic follow-ups](hands-off.md#automatic-follow-ups), it writes that follow-up itself. No recurrence renewals, web forms, verification links or replies.

**How you approve:** select the exposure in Removal plan and choose Standing approval (auto-send). The app shows the exact message (From, To, Subject and body) that would be sent. Approve it and type `SEND AUTOMATICALLY`. The approval:
- pins a SHA-256 digest of From/To/Subject/body (the Message-ID is excluded);
- is used once: the first attempt to hand the email to the mail server consumes it, whatever the outcome. If the Gmail sign-in or the mail server connection fails before that, nothing was sent and the approval waits for the next run;
- expires after 30 days;
- is authenticated with a key derived from the vault key, so an edited or copied approval file is ignored.

**Without approving each one (added January 1, 2027 at the owner's request):** [Automate everything](hands-off.md#first-emails-forms-and-the-access-key) can allow the daily run to prepare and send first emails by itself, only where a page was saved.

**When a scheduled run sends:** at most 3 per run and 3 per day unless you chose another number in [Options](options.md) (a second run within 20 hours shares the same allowance, and matching requests and follow-ups you sent by hand count), and only when every check passes at that moment: external actions are running, there is no recovery or migration block, the profile is an active self profile, the procedure was reviewed within 90 days, no request was already sent, the saved Gmail mailbox revision is unchanged, and the freshly built message matches the approved digest exactly. Any profile edit, mailbox change or procedure text change means the message differs, so it is not sent and the approval is dropped. If the connection fails once the email is being handed over, the request is recorded as delivery uncertain, never retried, and the run stops.

**Proactive requests (Phase 1, added December 19, 2026 at the owner's request):** Removal plan > Automatic email requests lists the initial request for each of the 32 companies below that has not been sent for the chosen self profile, without waiting for a discovery finding. Nothing is included at first. You read each exact message and choose Include or Skip, then type `SEND AUTOMATICALLY` to grant one approval per included message. These approvals follow the same rules as above (digest-pinned, single use, 30-day expiry, at most 3 per run, ledger duplicate guard, Pause stops them). Brokers without a reviewed email route are never emailed automatically.

**Needs:** the optional OS-protected local review key, an enrolled saved Gmail mailbox (Mailbox authorization) and a scheduled task. In the one-folder app, the dialog offers to register it for you (`overwatch.ps1 -Action Schedule -Job AutoSend`). You agree once in the app, so the window passes `-Confirmed`; run by hand, the script still asks for a typed `REGISTER`. That task always runs the build named in `current.txt`, so updates and rollbacks carry over, and it refuses to run if the payload fails its manifest check. Outside the one-folder app use `deploy/windows/register-auto-send.ps1`.

**Gmail sign-in expiry:** use Google's Personal mode for a new Google project (console.cloud.google.com/auth/overview/personal). Google says those apps have no 7-day limit, verification or unverified-app warning, and work only for the account that created them ([Google's help](https://support.google.com/cloud/answer/15544987), read December 22, 2026; not yet tested with a real account here). Existing projects cannot be switched. If your Google OAuth client is in "Testing" publishing status, Google expires its refresh tokens after 7 days. A scheduled run then sends nothing, keeps your approvals and tells you. Reconnect the same address in Setup checklist. A different address changes the emails, so those approvals are dropped. See Google's OAuth 2.0 documentation on refresh token expiration.

**Who can be emailed:** the owner approved this list on December 21, 2026. It was cut to 22 on December 22, and 10 were added on January 1, 2027 when the owner asked for more. Every one is on [California's 2026 data broker registry](https://cppa.ca.gov/data_broker_registry/), itself or through its owner, so it has told the state that it sells personal data. That does not prove it holds yours. Each address is fixed in `auto_send.py`, so adding a company to the general email catalog does not add it here.

- People-search sites, sent first: BeenVerified, PeopleLooker, Ownerly, InfoTracer, RecordsFinder, StateRecords, CourtCaseFinder and Pipl. Their own pages, read again December 22, give an email address for privacy requests. BeenVerified, PeopleLooker and Ownerly describe these as state privacy rights, and Pipl's email option is described mainly for EU, UK and Swiss residents, so any of them may decline. These letters also give your city and state, taken from the first address in your profile, because a name and email rarely identify a listing. The street and postal code are never included. If the city and state cannot be read clearly, they are left out.
- Record-search sites added when the owner asked for as many sources as possible: CourtRecords.us and PropertyChecker, both run by InfoPay. The same address appears on the opt-out pages of 48 state sites such as alabamacourtrecords.us, so one CourtRecords.us email names all of them. Letters include city and state as above.
- Business contact and marketing companies: Apollo, Aidentified, Aviato, Circana, Clay, Cognism, Converge Marketing, Persistent ID, RealSource Data, Site Impact, Snov.io and US Marketing Group.
- Added January 1, 2027: Trestle, Affinity, Enigma, Outward Media, VentiveIQ, Semcasting, GrayHair Software, Anteriad, Evorra and Steppingblocks. Each one's page, read that day or from a copy saved the day before, gives this address for deletion or opt-out requests and asks for nothing the letter lacks. VentiveIQ may ask for a mailing address, and Enigma asks you to write from the address it holds for you.

Taken off the list on December 22, 2026 after their pages were read again:

- ZoomInfo: its policy, effective December 1, 2026, sends removal requests to its Trust Center form and shows no email address. Removal plan now opens the form.
- Allant: opt-outs need your phone number and deletion needs a photo of a government ID.
- SearchQuarry: not on the registry. Its page says reports for new customers come from TruthFinder and BeenVerified.
- Traackr: registered, but the address is for social media influencers.
- SimioCloud: its policy says requests sent by email will not be processed. Removal plan now opens its form.

An approval already given for one of these is dropped, not sent.

A company may answer by pointing to its web form. PeopleLooker has one, although its policy (section 18.3, read December 22) accepts requests by email.

The pages of the first 22 companies were read again on December 22 and still show the address used here. Pipl points California residents to its web form, so it may refuse. US Marketing Group may ask for ID or other proof before it acts.

The other 31 companies in the email catalog stay one at a time. Of those read on January 1, 2027:

- Needs details the letter does not hold: Carney Direct (mailing address), RevenueBase and The Org (work email), Brooks (its own fixed wording and full address), Matchbook Data (device ID), Liminal (its web form).
- Email route covers one state, profession or kind of account only: Crunchbase (Texas), ClearCompany, EverTrue and Redi-Data (California), MMS (medical lists), Experience.com (its own profiles).

The rest are mostly advertising and location companies that match by device ID.

On January 2, 2027 every company's address was checked again. [Broker data check](broker-data-check.md) lists the results and the companies
on this list that may ask for more than the letter holds.

**Email companies may know:** if removal emails go out from a new address, save your usual one under this name in View / Edit Profile. Only letters to the 22 companies that are not people-search or record-search sites name it: the 10 added January 1, 2027, and Apollo, Aidentified, Aviato, Circana, Clay, Cognism, Converge Marketing, Persistent ID, RealSource Data, Site Impact, Snov.io and US Marketing Group. It appears in each preview, is never the sender, and people-search sites never get it. An approval given before you add, change or remove it no longer matches those letters, so it is dropped and you review them again. A company may write to that address to check it is yours. The review list shows whether each company finds you by email or by name, city and state. Builds before December 22, 2026 can read a profile with this entry but cannot save edits to it.

An email tells the company your name and email address even if it has no record of you. No reply, a refusal or a request to verify who you are is possible. If you already sent a company's web form, skip its email. The letter holds your name, one email address and, for people-search and record-search sites, city and state. It never holds your street address, phone or birth date. A state law you chose for letters names that state. The email address should be one the company may already know, because that is how it finds your record.

**Main window line:** the line under the title says whether automatic emails are off, approved or paused. It counts unexpired approvals in the approvals file. It is display only: it cannot authenticate the file without the vault key, and it does not know whether the daily task is registered.

**Stop it:** Removal plan > Revoke standing approvals, pause external actions, revoke the local review key, or unregister the `PrivacyGuardian-AutoSend` task (one-folder: `overwatch.ps1 -Action Unschedule -Job AutoSend`).

**Send all now (added December 22, 2026 at the owner's request):** Setup checklist, step 6, shows this button once the mail server has accepted a first real request. Sorting the reply to that request does not hide it again. After a confirmation it sends the approved emails one at a time, about 20 seconds apart, at most 30 in 24 hours counting any already sent, while its window stays open. Personal Gmail allows [500 a day](https://support.google.com/mail/answer/22839). Every email goes through the same checks as a scheduled run. It stops at the first uncertain send, failed sign-in or lost connection, and when you press Stop, close the window or pause external actions. Unsent emails stay approved. The scheduled run keeps its limit of 3 a day.

**After a run:** the result is saved first, then a count-only reminder appears if anything was sent or failed. SMTP acceptance is not removal. Review replies and record outcomes as usual.

Tests (`tests/test_auto_send.py`, `tests/test_batch_review_ui.py`) use a fictional profile, a fake OS protector and a fake mail transport. `tests/test_auto_send_end_to_end.py` runs the real TLS and SMTP client code (and the real Google client where it is installed, as on Windows) against a simulated mail server on the same computer, including failed sign-ins, lost connections and a crash after sending. No real email has been sent by this feature.
