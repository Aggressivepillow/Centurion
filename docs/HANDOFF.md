# Handoff guide: picking up this project with any AI assistant

This repository is set up so that Claude, ChatGPT (Codex), Grok or another assistant can continue the work from
GitHub alone. Rules are in [AGENTS.md](../AGENTS.md); the plan is in [ROADMAP.md](ROADMAP.md).

## Current state (replace this section when it changes, do not append to it)
Reviewed January 1, 2027 against `main` at 5dcc46c, the merge of PR #144.

- **Code:** [Automate everything](hands-off.md) is on `main`. Its first emails, form sending and key renewal came in a later pull request the same day. Check open pull requests. Before you start
  on a PC, look for uncommitted or unpushed work in the local clone.
- **Build:** each merge that changes the app publishes a Release, so the newest Release is the current build.
- **Backups:** since January 2, 2027 a backup can be put back into use, paused until the owner says what was emailed after it. See [restore-backup.md](restore-backup.md).
- **Plan:** every roadmap phase and later addition is built. See [ROADMAP.md](ROADMAP.md) for the list with a document for each.
- **Automation review:** on January 2, 2027 the daily jobs were reviewed for wrong, repeated, missed and hidden results. Regression tests are in `tests/test_automation_safety.py`.
- **Testing:** everything was tested with fictional data, fake servers and made-up pages. That is not proof of a real removal.
- **Catalog:** 220 form procedures, 63 email procedures that can be used (32 of them for automatic sending) and letter wording for 20 places.
  `outbound.PROCEDURES` holds 68, because the five in `expanded_routes.NO_EMAIL` no longer take email. Count from the code before quoting.

- **Screens:** Home has one highlighted next step, and everything else on it is a plain button or under More tools. Keep it that way: see
  [privacy-home.md](privacy-home.md) and [desktop-layout.md](desktop-layout.md).

### Next
1. The owner tests the newest Release on their PC, in particular: Search all sites and Do these one by one (both fixed December 31), Gmail app
   password setup, Automate everything, Fill it in for me, Install on this PC, and Recover original listings.
2. Fix what that turns up, with a regression test for each defect.
3. Otherwise continue with the longer-term ideas in the roadmap: more reviewed routes, form adapters and state letters.

### Known problems and limits
- People Data Labs changed its form, so the older email prefill and One-click opt-out refuse it. See [form-fill.md](form-fill.md#checked-and-left-out).
- Fill it in for me covers 85 of the 220 forms. None has been tried with real details. Nearly every other form was checked and left out.
- All 288 broker routes were checked again on January 2, 2027. 39 could not be confirmed that day, and the app says so beside each. See
  [broker-data-check.md](broker-data-check.md).
- Of the 61 forms checked on January 1, 2027, 16 can be sent without the owner. The rest have a human check or another question.
- No reviewed broker confirmation-link route exists. Since January 1, 2027 `confirm_links.py` opens other confirmation links under strict checks. No real one has been opened.
- The local review key for scheduled jobs expires every 30 days, and Home warns in the last 7. Google OAuth clients in "Testing" expire sign-ins
  after 7 days. An [app password](gmail-app-password.md) avoids the second. Automate everything can renew the first.
- Iowa and Utah stay on the general letter wording because their deletion right does not reach data a broker collected elsewhere.
- Not covered by any test here: the packaged update on a real PC, a real Gmail sign-in, a second Windows account and any real request.

### Decisions that still apply
- Dark mode only, and no code signing.
- Add profile is for the owner only, and the adult consent screens were removed. See [own profile only](own-profile-only.md). Autopilot's Family tab keeps local reports only.
- The owner does not want to pay for searching. On January 1, 2027 they chose Brave's free credit ($0 prepaid, no auto-reload) so
  [Search all sites can run by itself](self-search.md#search-by-itself). Keep the 400 a month limit and the way to copy pages without an account.
- This repository is public: do not record which companies the owner has contacted, their replies or the owner's progress here.

### Rules learned the hard way
- Never let a test use the owner's clipboard. A browser started from a private window station still writes to the real one. In tests replace
  `by_hand.copy`, `by_hand.clear`, `search_browser.clipboard_html` and `page_screenshots.copied`. The one real clipboard test runs only on a
  GitHub Windows runner.
- In a row that `flow_rows` has laid out, show or hide a control with `desktop_theme.show_in_row`, never `pack`. Breaking this caused the
  `TclError` crash in Do these one by one (PR #138).
- The PostgreSQL lab can hit Docker Hub rate limits. Use `windows-exact-acceptance.yml` for artifact checks.

### Where to read about each part
| Part | Document |
|---|---|
| Home and daily use | [privacy-home.md](privacy-home.md), [todays-work.md](todays-work.md) |
| Setup, Gmail, installing and updating | [auto-email-setup.md](auto-email-setup.md), [gmail-app-password.md](gmail-app-password.md), [install.md](install.md), [one-folder-updates.md](one-folder-updates.md), [restore-backup.md](restore-backup.md) |
| Modes and scheduled work | [hands-off.md](hands-off.md), [options.md](options.md), [autopilot.md](autopilot.md), [auto-send.md](auto-send.md), [inbox-automation.md](inbox-automation.md), [monthly-rechecks.md](monthly-rechecks.md) |
| Finding listings | [self-search.md](self-search.md), [first-listing.md](first-listing.md), [opt-out-checklist.md](opt-out-checklist.md) |
| Requests and forms | [next-steps.md](next-steps.md), [form-fill.md](form-fill.md), [registry-companies.md](registry-companies.md), [broker-data-check.md](broker-data-check.md), [coverage-expansion.md](coverage-expansion.md) |
| Replies and results | [reply-sort.md](reply-sort.md), [check-back.md](check-back.md), [removal-evidence.md](removal-evidence.md), [complaints.md](complaints.md), [google-cleanup.md](google-cleanup.md), [page-screenshots.md](page-screenshots.md) |
| Other tools | [records-check.md](records-check.md), [other-places.md](other-places.md), [breach-assistance.md](breach-assistance.md), [photo-check.md](photo-check.md), [account-cleanup.md](account-cleanup.md), [account-tools.md](account-tools.md) |
| Security review | [authorization-audit.md](authorization-audit.md), [speed-and-stability.md](speed-and-stability.md) |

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
> and do not skip or disable tests. Check open pull requests first. Then take the first open item under
> "Next" in docs/HANDOFF.md as one small PR with tests and docs, and update the handoff and roadmap. Explain any step I must do on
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
