# Automatic inbox handling (roadmap Phase 2, opt-in, off by default)

Added December 19, 2026 under the owner's "Build all 5 phases" decision (docs/ROADMAP.md). Code:
`privacy_guardian/inbox_auto.py`; tracker change: `DeliveryLedger.inbox_update` in `outbound.py`; tests:
`tests/test_inbox_auto.py`.

## What it does
A daily scheduled run (`PrivacyGuardian-InboxAuto`, default 11:15) opens the enrolled Gmail mailbox **read-only**
over IMAP. It checks up to 250 recent headers in Sent, then up to 250 in All Mail (Inbox if that is unavailable), oldest first,
and remembers where it stopped so the next run continues from there. The first run starts two days before the first request, not at the oldest mail. Each run handles at most 10 new replies. Previously handled
messages do not count. See [Standalone review](autopilot.md#standalone-review) for the checkpoint and what it cannot read.

1. **Correlate.** Only replies whose `In-Reply-To`/`References` name exactly one of our sent requests and whose
   `From` domain is that procedure's reviewed sender domain (`replies.correlate`). Everything else is ignored.
2. **Authenticate.** The reply counts as from the broker only if the **topmost** `Authentication-Results` header,
   which Gmail adds on receipt with authserv-id `mx.google.com`, says `dmarc=pass` with `header.from` equal to that
   domain. Lower `Authentication-Results` headers can be written by the sender and are ignored. Anything that fails
   this goes to the owner.
3. **Classify** the plain-text body (bounded, quoted text and signatures dropped, HTML not interpreted) with the
   existing `reply_detail.category_hint` phrases. Any negation or conditional wording makes it ambiguous. The sentence reading in `reply_sort` must agree, so
   "once your information has been removed" or a partial removal is never recorded as done. A disagreement goes to the owner.
4. **Record** an unambiguous category in the tracker:

   | Reply says | Tracker state |
   |---|---|
   | request received / being processed | `acknowledged` |
   | request completed / information removed | `completion_claimed` (a broker claim, **not** proof of removal) |
   | additional information or identity verification required | `manual_review` |
   | request denied / unable to process | `manual_review` |
   | ambiguous, unclassified, follow-up or renewal reply | unchanged, left for the owner |

   Allowed automatic transitions: `smtp_accepted` → acknowledged / completion_claimed / manual_review, and
   `acknowledged` → completion_claimed / manual_review. Everything else still needs the attested manual review.
5. **Confirmation links.** Opened only when the procedure has a reviewed `confirmation_host` and
   `confirmation_path` and the message holds exactly one link that `mail.MailPolicy.permits` (HTTPS, exact host,
   no user info, no `..`, no percent-encoded path, path under the reviewed prefix). One GET, redirects refused, no
   cookies, forms or attachments, at most 3 per run. **Today none of the reviewed procedures has a confirmation
   route**, so the checks under [Confirmation links](#confirmation-links) decide.

For a request for information or a refusal it also saves a fixed code, so [Next steps](reply-sort.md) shows what to do.

## Confirmation links

Added January 1, 2027. Code: `confirm_links.py`; tests: `tests/test_confirm_links.py`. The owner chose to have this on by default, so it works whenever
automatic inbox handling is on and Autopilot is not Manual or Assisted. **Automate everything** has **Turn off** for it alone. Some companies ignore a
request until the link they email is opened.

It covers answers to requests Centurion emailed, and new emails from companies whose form was recorded as sent in the last 7 days. A link is opened only when:

- Gmail's own check says the sender is genuine, and the sender's address is on that company's domain;
- the message asks to confirm a request, and mentions no identity check, code, password, upload, payment or subscription;
- exactly one link on the company's own site says confirm or verify, and that link says nothing like cancel, sign in or "not me".

Anything else is left for the owner. Each message is tried once, recorded before the click, at most 3 a run. Centurion makes one request, follows at most
3 redirects inside the same site, and sends no cookies or forms. A page that says the link expired, or that still has a confirm button, counts as not opened.
Oldest forms come first. A link still waiting for the daily limit five days after its form goes to the owner, because it may run out. Links through a mailing service, and pages that need a button pressed, still need the owner:
[Check back](check-back.md) then says to look in Gmail. An opened link does not prove that the company confirmed anything, and no request changes status because of it.

The optional `form_confirmations` table in `delivery.db` holds a keyed hash of the message, the form, the result and the time. Builds from before this one
refuse a backup that contains it.

## Turning it on and off
Removal plan > **Automatic inbox handling** shows what it has done (procedure, outcome, time). **Turn on** needs the
typed phrase `HANDLE INBOX`, then offers to register the daily task (`overwatch.ps1 -Action Schedule -Job Inbox`,
typed `REGISTER`). **Turn off** removes the setting and offers to remove the task. Pause external actions stops it
before every message and link. The setting is authenticated with a key derived from the vault key; an edited or
copied file counts as off. Unattended runs need the optional OS-protected local review key and an enrolled Gmail
mailbox, as in docs/auto-send.md (including the 7-day sign-in expiry of Google OAuth clients in "Testing" status).

## What is stored
Per handled message, in the optional `inbox_findings` table of `delivery.db`: a keyed HMAC of the raw message (so
it is handled once), the request id, the category, whether it was authenticated, the action and the time. No
bodies, subjects, addresses or links. `inbox-auto-status.json` and the notification hold counts only.

## Limits
- Relies on Gmail's authentication result. A broker sending from a domain without DMARC alignment will always be
  left for the owner. Only Gmail is supported.
- Phrase matching is English-only and conservative: many real replies will be "unclear" and left for the owner.
- A GET on a confirmation link does not prove the request was confirmed; some pages need a click, which stays with
  the owner. No CAPTCHA, login or identity step is ever attempted.
- Tests use fictional profiles, a fake read-only IMAP mailbox and a fake link opener. No real mailbox was read.

## Owner review queue

Open the Automation dashboard for Inbox queue, Returning listings and Due follow-ups.
Confirmation requests without a current reviewed destination stay in the local queue.
A matching reviewed route must also pass the procedure freshness check. No such route is enabled today.
Review the original message independently. Marking a reply reviewed clears its reminder while keeping
the original classification and duplicate guard. It cannot mark a request complete or open a link.
While the app stays open, the reminder bell repeats each new local day for pending form or email reviews.
