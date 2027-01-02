# Roadmap: automating opt-outs (owner-approved December 19, 2026)

Desktop milestone for phases 1 and 2 and discovery — [standalone review](autopilot.md#standalone-review) adds a supervised free watch queue, original-page prompts, guided Gmail setup and UID-based catch-up. Live owner acceptance remains open.

The owner approved building five automation phases, in order. Each phase is opt-in, off by default, capped per run,
logged, and stopped by **Pause external actions**. The owner installs each phase's Release build and tests it on
their own PC before the next phase starts. Everything else in AGENTS.md still applies.

**Never, in any phase:** solve or bypass CAPTCHAs; fake or automate ID, selfie, SMS or phone-code checks; break a
broker's terms; follow arbitrary links from emails or pages; send real data from tests or CI.

## Desktop pilot review
- [Discovery](autopilot.md#recurring-public-listing-reviews) includes newly selected reviewed email domains and distinguishes public-index outcomes from listing evidence.
- [Autopilot](autopilot.md) coordinates enabled jobs, discovery, verification, diagnostics and local adult case reports. Custom preserves existing installations. Fictional testing only.
- Phases 2 and 4 now distinguish [mail receipts and original listing checks](removal-evidence.md). A public disappearance still needs a human observation.

Build 1db7f31598d8 includes release ordering, guided setup, privacy home, action inbox, supervised broker assistance, Windows tray controls and the phase 25 audit. The packaged offline checks passed. Follow-up work includes lab image remediation, repair on update, four manual forms and a read-only pilot. See pilot-audit.md for scope and limitations.

## Desktop extensions

The baseline through phase 11 is build 5e2f4130ee33. The following changes shipped in eb1f50fcc267.

| Phase | Scope | Document |
|---|---|---|
| 12 | Scheduled recipient safeguards | send-guard.md |
| 13 | Discovery confidence | match-signals.md |
| 14 | Listing verification | return-alerts.md |
| 15 | Exposure dashboard | exposure-score.md |
| 16 | Monitoring preferences | monitoring.md |
| 17 | Broker outcomes | broker-outcomes.md |
| 18 | Recovery and update checks | recovery-checks.md |
| Health | Local diagnostics and weekly route reports | health-check.md |

## Status

| Phase | What | Status | PR / doc |
|---|---|---|---|
| 1 | Scheduled automatic email requests | Merged to `main` Dec 19, 2026; awaiting owner test on a Release build | PR #18, docs/auto-send.md |
| 2 | Inbox handling and reviewed confirmation links | Merged to `main` Dec 19, 2026; awaiting owner test | PR #20, docs/inbox-automation.md |
| 3 | One-click forms for the 4 prefill brokers | Merged to `main` Dec 19, 2026, awaiting owner test | PR #21, docs/one-click-forms.md |
| 4 | Monthly re-checks | Merged to `main`, awaiting owner test | PR #22, docs/monthly-rechecks.md |
| 5 | Single dashboard | Merged to `main`, awaiting owner test | PR #23, docs/automation-dashboard.md |

Update this table in the same PR that changes a phase.

## Phase 1: automatic email requests (done in code, owner testing)
Removal plan > Automatic email requests shows the exact initial email for each of the 22 approved companies
(listed in docs/auto-send.md) that has not been sent for the chosen self profile. The owner types `SEND AUTOMATICALLY` to grant
one digest-pinned, single-use, 30-day approval per message. A scheduled task (`overwatch.ps1 -Action Schedule -Job
AutoSend`) sends at most 3 per run from the owner's enrolled Gmail. Code: `privacy_guardian/auto_send.py`
(`grant_initial`, `initial_candidates`), `desktop.py` dialog, `deploy/windows/onefolder/overwatch.ps1`.
Tests: `tests/test_auto_send.py`, `tests/test_batch_review_ui.py`, `tests/test_one_folder.py`.
Known limit: a Google OAuth client in "Testing" status expires refresh tokens after 7 days.

## Phase 2: inbox handling (built, see docs/inbox-automation.md)
Goal: read broker replies automatically and keep the tracker current.
- Poll the enrolled mailbox read-only on a schedule (reuse `mail_watch.py`, `inbox_review.py`, `mail_transport.py`).
- Classify replies to sent requests into done / needs info / refused / unknown (start from `replies.py`,
  `reply_review.py`, `mail.py` parser) and record them in the tracker. Unknown or low-confidence goes to the owner.
- Open a confirmation link automatically **only** when its exact HTTPS host and path match the broker's reviewed
  route (the parser already checks this; see docs/mail-scheduler.md). Never follow redirects to other hosts, never
  open attachments. Anything that needs a login, CAPTCHA or ID goes to the owner.
- Acceptance: synthetic mailbox fixtures for each class, spoofed-sender and lookalike-host tests, pause stops it,
  no message bodies or PII in logs, new doc `docs/inbox-automation.md`.

## Phase 3: one-click forms for the 4 prefill brokers (built, see docs/one-click-forms.md)
Goal: one click fills **and submits** the reviewed form for the four procedures in `playwright_assist.SUPPORTED`:
Epsilon DMS, People Data Labs sale/sharing opt-out, PeopleConnect suppression and AtData opt-out
(see docs/desktop-browser.md, docs/browser-prefill-expansion.md, docs/atdata-prefill.md).
- Submit only when the page still matches the reviewed URL and field layout; otherwise stop.
- Detect CAPTCHA, verification or unexpected pages and hand the visible browser to the owner. Never interact with
  the CAPTCHA.
- Record the submission in the tracker with time and outcome; respect per-run caps and pause.
- Acceptance: tests with local fixture pages (no live sites in CI), changed-page and CAPTCHA-page stop tests.

## Phase 4: monthly re-checks (built, see docs/monthly-rechecks.md)
Goal: catch listings that come back.
- Monthly scheduled re-check of sites where the owner was found (build on `discovery_watch.py`,
  `scheduled_discovery.py`, `listing_verification.py`).
- If a listing returns, reopen the request (see `renewal.py`, docs/recurrence-renewal.md) and notify the owner.
  Resending still follows Phase 1 approval rules.
- Acceptance: due-date tests, recurrence detection tests, count-only notifications.

## Phase 5: dashboard (built, see docs/automation-dashboard.md)
Goal: one screen showing what ran, what waits on the owner, and what is due next.
- Build on `dashboard_overview.py` and `profile_dashboard.py` (docs/private-profile-dashboard.md).
- No invented "privacy score" or deletion percentage; unknown is shown as unknown.
- Acceptance: Tk layout/accessibility tests under xvfb, dark theme only.

## Follow-on work approved December 20, 2026

6. Windows release validation. PRs #25 and #26 merged at 3f94265. Synthetic validation only.
7. [Coverage expansion](coverage-expansion.md). Added 481 research entries, 47 individually supervised email choices and 21 supervised form options.
8. Owner review queue, confirmation handling and follow-up reminders. Merged in PR #28.
9. Per-profile history graphs, progress and deadlines. Merged in PR #29.
10. Family consent and individual case reports. Merged in PR #29. The consent screens were removed later, see [own profile only](own-profile-only.md).

## Longer-term ideas
More reviewed email routes and form adapters from the research catalogs, per-jurisdiction letters for more places
(`laws.py`).

## December 21 extensions

Phases 26–37 merged in PRs #55–66 and shipped in build da76ef6b5098, awaiting owner test. Testing is synthetic and no additional external action is authorized by this list.

| Phase | Scope |
|---|---|
|26|Schedule search watches and stop on revoked enrollment|
|27|Compare 30-day privacy check scores|
|28|Rank high-confidence returns and sensitive listings|
|29|Detect possible reappearance across outages|
|30|Flag verification, refusal and deadline language|
|31|Count-only Windows tray alerts|
|32|Preserve backup generations and extend recovery checks|
|33|Manual directory deletion and phone visibility controls|
|34|Printable calendar-month reports|
|35|Searchable navigation and Back|
|36|Registry startup and indexed lookups|
|37|Credential, approval and failure-path audit|

## December 21 and 22 additions

Merged and published, awaiting owner test. Tested with fictional data only.

| PR | Scope | Document |
|---|---|---|
|#68, #69|Twelve more manual broker forms|coverage-expansion.md|
|#70–#73|Add a listing, clearer empty screens, nine state letters and ten manual people-search routes|first-listing.md, jurisdiction-letters.md|
|#74|22 more companies for automatic emails|auto-send.md|
|#75|MyLife listing addresses|first-listing.md|
|#76|Automatic email setup screen|auto-email-setup.md|
|#77|Opt-out routes for 112 more sites|coverage-expansion.md|
|#78|Search for me from free results files|self-search.md|
|#79|Light mode removed|direct-discovery-and-theme.md|
|#80|Records and breaches checks|records-check.md|
|#81|Offline photo check|photo-check.md|
|#82|Username results in Account cleanup|account-cleanup.md|
|#84|Indiana and Tennessee letters|jurisdiction-letters.md|
|#85|Polish and fixes for the four free tools|self-search.md|
|#86|Home warning before the daily runs' key ends|privacy-home.md|
|#90|One search for all sites, then emails to approve and a by-hand list|next-steps.md|
|#92, #94|Find my accounts and account deletion links|account-tools.md|
|#95|Sort a pasted reply into Next steps|reply-sort.md|
|#99|37 sites from California's 2026 data broker registry, by hand only|registry-companies.md|
|#107|24 more registry sites by hand only, MyLife confirmed again|registry-companies.md|
|#98|Check back on each page, and approve one follow-up|check-back.md|
|#97|By-hand forms one site at a time|next-steps.md|
|#100|Same look and plainer wording in every window|desktop-layout.md|
|#101|Faster large lists and no freezing during internet steps|speed-and-stability.md|
|#106|Likeliest accounts first and more deletion links in Find my accounts|account-tools.md|
|#102–#105|Fixes from a full run with fictional data, Search all sites with fewer pages, better reply sorting|self-search.md, reply-sort.md|
|#108, #109|Emails button, and first run as one checklist|auto-email-setup.md|
|#110, #112|Centurion icon|one-folder-updates.md|
|#111|Install on this PC, with data under Documents|install.md|

## December 24 additions

Awaiting owner test. Tested with fictional data only.

| Scope | Document |
|---|---|
| Clear removed pages from Google | google-cleanup.md |
| Monthly search that marks only new listings | self-search.md |
| Gmail app password (#121) | gmail-app-password.md |
| Fixes to installing, scheduled jobs and the data move (#113–#119) | install.md |

December 27: **Do today's work**, optional Windows pop-ups and an optional monthly report ([todays-work.md](todays-work.md)). Awaiting owner test.

## December 27 to 31 additions

Awaiting owner test. Tested with fictional data only.

| PR | Scope | Document |
|---|---|---|
|#122|16 more by-hand forms with a sharing warning|registry-companies.md|
|#124–#126|Sent receipts, indirect mail and original pages tracked separately|removal-evidence.md|
|#127–#130|Autopilot modes, discovery of reviewed email domains, standalone review and Gmail catch-up|autopilot.md|
|#131|NFocus form moved, and failing pages named in the weekly route check|health-check.md|
|#132, #133|Main Home button restored, dead ends removed, **Update** at the top of every page|privacy-home.md|
|#134|Optional email breach check, off by default|breach-assistance.md|
|#135|Missing people-search sites and a **Do first** order|opt-out-checklist.md|
|#136|**Fill it in for me** on 20 forms, and on 65 more from January 1, 2027|form-fill.md|
|#137|Search all sites answers every copy|self-search.md|
|#138|Crash fixed in Do these one by one|next-steps.md|
|#139|Recover original listings from broker lookups and Gmail, and **Needs you only** in Check back|autopilot.md|
|January 1, 2027|**Before and after screenshots** of a listing, encrypted on the PC|page-screenshots.md|
|January 1, 2027|**Search by itself** with the owner's free Brave key, in place of copying results pages|self-search.md|

January 1, 2027: the owner asked for a simpler app. Home shows one next step with one button, and rarely used tools moved under More tools
([privacy-home.md](privacy-home.md)). No tool was removed. Awaiting owner test.

January 1, 2027: a polish pass over every page and window: headings everywhere, sorting and searching in lists, Esc to close, and plainer
wording ([desktop-layout.md](desktop-layout.md)). Awaiting owner test.

January 1, 2027: the owner asked to automate as much as possible. **Automate everything** turns on the daily jobs with one agreement, late companies get
one follow-up without a separate approval, emails can be approved on one page, and forms open one after another ([hands-off.md](hands-off.md)).
Off by default. Awaiting owner test. Later that day the owner also approved sending first emails, sending checked forms and renewing the access key without
a click each time, for saved pages only ([hands-off.md](hands-off.md#first-emails-forms-and-the-access-key)). Off by default. Awaiting owner test. One button then finishes setup after
Gmail, and forms the owner sends are recorded when the site says it accepted them. Confirmation links from verified companies are opened by default
([inbox-automation.md](inbox-automation.md#confirmation-links)). Awaiting owner test.
January 2, 2027: [Options](options.md) lets the owner pace the automatic runs, leave companies alone and turn on single steps. Awaiting owner test.

January 2, 2027: the owner asked for research on similar programs and for what is missing. **Other places** covers specialty report files, home photos,
caller ID, AI chatbots and public accounts by hand ([other-places.md](other-places.md)). **File a complaint** writes up a request a company ignored or refused, for the owner to file ([complaints.md](complaints.md)). Awaiting owner test.

January 2, 2027: the owner asked for accurate broker data. All 288 routes were checked again, two were corrected, and the app says which could not be
confirmed ([broker-data-check.md](broker-data-check.md)).

No approved item above is left unbuilt. What remains is owner testing on a real listing, which only the owner can do.
