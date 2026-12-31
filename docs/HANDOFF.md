# Handoff guide: picking up this project with any AI assistant

This repository is set up so that Claude, ChatGPT (Codex), Grok or another assistant can continue the work from
GitHub alone. Rules are in [AGENTS.md](../AGENTS.md); the plan is in [ROADMAP.md](ROADMAP.md).

## Current state (update this section when it changes)
- [Search all sites](self-search.md): in the owner's first live run, copied pages did nothing visible. A small window above the browser now answers
  every copy, and copies without the full page address are accepted when they match the open search. Not yet confirmed on the owner's PC.
- [Opt-out checklist](opt-out-checklist.md): six more by-hand forms, eight unconfirmed leads and a **Do first** order, from a comparison with a public list. Fictional data only.
- [Email breach check](breach-assistance.md#email-breach-check-inside-centurion) asks XposedOrNot about one address at a time. Off by default. Fictional data only.
- December 31, 2026: every main screen was opened with fictional data to remove rough spots. The main Home button was hidden when a review
  was due, tools stopped to ask for a profile when only one exists, and nothing led to setup before it was done. In a row that
  `flow_rows` has laid out, show or hide a control with `desktop_theme.show_in_row`, never `pack`.
  Do these one by one broke this rule and stopped with `TclError at by_hand.py:238` when it reached a company that replied asking for its form.
- [Fill it in for me](form-fill.md) in Do these one by one enters name, address, phone and email on 20 forms whose boxes were matched on
  the live sites on December 31, 2026 without typing or sending anything. Filling was tested on made-up pages only.
- [Standalone review](autopilot.md#standalone-review) connects supervised due searches, pre-request capture, guided Gmail setup and resumable mailbox checks. Synthetic tests only.
- [Discovery](autopilot.md#recurring-public-listing-reviews) includes newly selected reviewed email domains and distinguishes public-index outcomes from listing evidence.
- [Autopilot](autopilot.md) coordinates enabled jobs, discovery, verification, diagnostics and local adult case reports. Custom preserves existing installations. Fictional testing only.
- [Removal evidence](removal-evidence.md) matches Sent receipts, queues uncertain replies and tracks original pages separately from company claims.
- Home has **Do today's work** with one progress bar, and optional Windows pop-ups and monthly report. See [today's work](todays-work.md). Fictional data only.
- [Clear from Google](google-cleanup.md) opens Google's tool for pages you saw as gone, and a
  [monthly search](self-search.md#searching-again-each-month) marks only new listings. Fictional data only; no real Google request.
- Home is simpler for a non-technical person: one next step, profile tools behind **Show my details**, an
  install button on Home, **Update** at the top of every page, and an easier Gmail connection. See [home](privacy-home.md). Fictional data only.
- [Install](install.md) on this PC copies the program to the user's account and the data to Documents. Tested with
  fictional data only; the owner has not run it yet.
- Home has an **Emails** button that lists approved and sent emails with dates, and first run is one seven-step
  [setup checklist](auto-email-setup.md). Not yet tried on a second Windows account.
- Reviewed December 23, 2026 against main at 28932d8, the merge of PR #101. Each merge that changes the app is published as a Release, so
  the newest Release is the current build. Phases 26–37 merged in PRs #55–66 and the later work in PRs #68–101. See ROADMAP.md
  and authorization-audit.md.
- On December 23 the whole path was run in the app with fictional data made by build 835db4f47116: search, tick, approve, Send all
  now, one-by-one forms including the 36 registry forms it had then, sorting replies, Check back with an approved follow-up and later dates,
  then a backup. Mail went to a simulated server and no browser page was opened. It found the two problems fixed in the same PR
  as this note. Not covered: the packaged update from that build on a real PC, a real Gmail sign-in, and any real request.
- **Rules learned that night.** Never let a test use the owner's clipboard: a browser started from a private window station still
  writes to the real one. In tests replace `by_hand.copy`, `by_hand.clear` and `search_browser.clipboard_html`.
- 220 form procedures, 63 email procedures (22 of them can be approved for automatic sending) and letter wording for
  20 places are in the catalog. Count them from the code before quoting them, because they change often.
- Light mode was removed on December 22, 2026. The app is dark only.
- The adult consent screens were removed and Add profile is for the owner only. See [own profile only](own-profile-only.md).
- PRs #68 and #69 added twelve manual broker forms (Release build-a0a516debab2). The owner installed that build on
  December 21 and could not find Batch review queue or a way to fill it, so [Add a listing](first-listing.md) and
  clearer empty screens followed.
- [Next steps](next-steps.md) turns saved pages into emails to approve and one list of forms to send by hand.
- **Do these one by one** in Next steps goes through that list one site at a time, with only the details each form requires ready to copy.
  Required boxes are in `by_hand.ASKS`; add new forms there after reading them. Fictional data only.
- [Check back](check-back.md) shows each request and saved page, when to look again, and prepares one follow-up to approve. Fictional data only.
- [Sort a reply](reply-sort.md) moves a company to the right place in Next steps from a pasted email. Made-up replies only.
- [Search for me](self-search.md) searches all sites through pages the owner copies, opens a results file made
  outside Centurion, offers single searches and saves ticked pages together. The owner declined a paid search account, so the Brave pass is hidden. Tested with fictional data only.
- [Records and breaches](records-check.md) guides eleven official and free lookups the owner runs in their browser and reminds
  them to look again. Centurion does not see the results.
- [Speed and stability](speed-and-stability.md): windows stay quick with 1,000 saved pages, internet steps no longer freeze the app, and unexpected errors say so. Fictional data only.
- [Photo check](photo-check.md) finds hidden details in JPEG and PNG photos and saves a clean copy, offline.
- [Account cleanup](account-cleanup.md) imports username results from Sherlock, Maigret, SpiderFoot and WhatsMyName files.
- [Find my accounts](account-tools.md) runs those tools in a separate WSL environment on the owner's PC and adds account deletion links.
- [Setup checklist](auto-email-setup.md) puts the profile, pause, Gmail, review key, approval and daily run steps
  on one screen, opened from Home. Tested with fictional data only; no real Google sign-in or scheduled task was used.
- Letter law gained eleven states with official citations (see jurisdiction-letters.md). Iowa and Utah stay on the
  general wording because their deletion right does not reach data a broker collected elsewhere.
- No roadmap phase is left unbuilt. The owner will test manually later and asked for work to continue meanwhile on
  parts that need no manual testing.
- All five automation phases merged in PRs #18 and #20–23. Remembered Windows unlock requires local confirmation.
- Centurion (previously Overwatch) is the Windows Tk desktop app. The internal package remains privacy_guardian.
  See [one-folder updates](one-folder-updates.md) for the first switch to a Centurion build.
- Owner testing of the five phases remains unconfirmed. Synthetic checks do not establish real removals.
- This repository is public: do not record which companies the owner has contacted, their replies or the owner's progress here.
- PRs #25 and #26 merged at 3f94265. Form receipt checks, inbox backlog, dashboard alerts and Tk cleanup are included.
- See coverage-expansion.md for the next directory, email and supervised prefill additions.
- The PostgreSQL lab can encounter Docker Hub rate limits. Use windows-exact-acceptance.yml for artifact checks.

- No reviewed broker confirmation-link route exists yet (Phase 2 leaves all confirmations to the owner); add one
  only from a broker's own documentation.
- The local review key used by scheduled jobs expires every 30 days, and Home warns in the last 7 days; Google OAuth clients in "Testing" expire refresh
  tokens after 7 days. Both need the owner to renew.

## How to pick up the work
1. Clone the repo and read AGENTS.md, this file and ROADMAP.md.
2. Check open pull requests and branches first; continue an open PR instead of starting a duplicate.
3. Set up and run the tests (AGENTS.md "Running tests locally"). Confirm the suite passes before changing anything.
4. Read the docs and modules listed for the phase in ROADMAP.md.
5. Create a branch, make one small change set with tests and a doc, push, and open a PR against `main`.
6. Update the ROADMAP.md status table and the "Current state" above in the same PR.

## Prompt to paste into another assistant
Paste this, with the repository attached or linked:

> You are continuing work on the GitHub repository Aggressivepillow/Centurion (app name "Centurion").
> First read AGENTS.md, docs/HANDOFF.md and docs/ROADMAP.md, and follow AGENTS.md as binding rules: work on a new
> branch and open a pull request to main, never push to main or force-push, never use real personal data or send
> real emails/requests, never bypass CAPTCHAs or identity checks, keep new automation opt-in and off by default,
> and do not skip or disable tests. Check open pull requests first. Then implement the next unfinished phase in
> docs/ROADMAP.md as one small PR with tests and docs, and update the status table. Explain any step I must do on
> my Windows PC as single copy-paste PowerShell lines with full paths.

Tool notes:
- **Claude Code**: reads `CLAUDE.md`, which imports AGENTS.md.
- **ChatGPT Codex / OpenAI agents**: read `AGENTS.md` automatically.
- **Grok and chat-only assistants** without repo access: paste the prompt above plus the contents of AGENTS.md and
  the file(s) you want changed. They cannot run CI; ask them for a patch and apply it on a branch, then let CI test it.
- **GitHub Copilot / Cursor**: point them at AGENTS.md (Copilot also reads it when present).

## What an assistant cannot do for you
- Test on your Windows PC: you install the Release ZIP and run it.
- Approve real sends or real data use: those approvals happen in the app, by you.
- Pass CAPTCHAs, ID checks or phone codes: by design, these stay with you.
