# Handoff guide: picking up this project with any AI assistant

This repository is set up so that Claude, ChatGPT (Codex), Grok or another assistant can continue the work from
GitHub alone. Rules are in [AGENTS.md](../AGENTS.md); the plan is in [ROADMAP.md](ROADMAP.md).

## Current state (update this section when it changes)
- Last updated: December 19, 2026, `main` at the merge of PR #18.
- App: **Overwatch** (internal package `privacy_guardian`), Windows Tk desktop, shipped as a one-folder ZIP through
  GitHub Releases (`build-<12 hex>`) with Update and Roll back buttons. Main CI suite: about 730 tests.
- Done: encrypted vault and profiles, research catalogs (1,002 directory records plus 645 registry leads),
  jurisdiction letters for 10 places, supervised email routes (Traackr, Apollo, ZoomInfo), supervised form prefill
  for 4 brokers, opt-in scheduled discovery, backups and auto-send, automated owner UI checks, one-folder updater,
  roadmap Phases 1 and 2 merged; Phases 3-5 open as PRs #21-#23 (see below).
- Owner progress with real data: vault and own profile created; first supervised removal (PeopleConnect suppression)
  under way. Phase 1 still needs an owner test on a Release build that includes PR #18.
- Next work: roadmap **Phase 3** (one-click forms). The owner asked (Dec 19) to keep building the remaining phases
  without waiting; they test the Release builds as they land.
- Known infrastructure issues: PostgreSQL lab can hit Docker Hub 429; sandboxed agents cannot download Actions
  artifacts (use `windows-exact-acceptance.yml`).

## Open work at handoff (December 20, 2026, written for the next assistant)
All five roadmap phases are built; Phases 1 and 2 are merged. Three PRs remain open. Merge them in this order,
merging `main` into each one first (never rebase or force-push), then wait for CI:

| PR | Phase | Branch | State at handoff |
|---|---|---|---|
| #22 | 4 Monthly re-checks | `claude/phase4-monthly-rechecks` | `main` (with PR #20) already merged in at 5ad6587; CI not yet confirmed on that commit. Local unit tests for one_folder/recheck/inbox pass; full suite not re-run after the merge. |
| #21 | 3 One-click forms | `claude/phase3-one-click-forms` | CI green before PR #20 merged (incl. real-Chromium tests in the PostgreSQL lab workflow). Now **conflicts with `main`**. |
| #23 | 5 Automation dashboard | `claude/phase5-dashboard` | CI was running. Will conflict with `main` in docs and `desktop.py`. |

How to resolve the conflicts (they are all "keep both sides"):
- `privacy_guardian/desktop.py`: keep every new button in the Removal plan `checks` bar (Automation dashboard,
  Automatic email requests, Automatic inbox handling, Monthly re-checks) and every new method; keep each
  `--*-once` CLI flag and its `if a.<flag>:` block, each ending in its own `return`.
- `deploy/windows/onefolder/overwatch.ps1`: `[ValidateSet('AutoSend', 'Inbox', 'Recheck')]`, all three entries in
  `$Jobs`, one `$AtGiven = $PSBoundParameters.ContainsKey('At')` line, and the default-time lookup must use
  `$j.ContainsKey('DefaultAt')` (dot access on a missing key throws under StrictMode).
- `privacy_guardian/one_folder.py`: `JOBS=('AutoSend','Inbox','Recheck')`.
- `privacy_guardian/migration_inventory.py`: `OPTIONAL_TABLES={'delivery.db':{'letter_jurisdiction','inbox_findings','listing_rechecks'}}`.
- `.github/workflows/windows-release.yml`: keep both the Inbox and Recheck schedule/inspect/unschedule blocks.
- `tests/test_one_folder.py`: assert the three-job ValidateSet and each job's flag.
- `docs/ROADMAP.md` / this file: mark each merged phase "Merged to main; awaiting owner test".
After each merge: run the full suite (`xvfb-run -a python -m unittest discover -s tests`), push, wait for CI.
PR #21 also changed `.github/workflows/postgres-lab.yml` (browser tests run headed under xvfb with the Chromium
sandbox allowed via `sysctl kernel.apparmor_restrict_unprivileged_userns=0`); dispatch that workflow on the branch
to run `tests_browser/`.

What is left after these merge:
- The owner installs each Release (`Update Overwatch.cmd`) and tests Phases 1-5 on their PC.
- No reviewed broker confirmation-link route exists yet (Phase 2 leaves all confirmations to the owner); add one
  only from a broker's own documentation.
- The local review key used by scheduled jobs expires every 30 days; Google OAuth clients in "Testing" expire refresh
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

> You are continuing work on the GitHub repository Aggressivepillow/privacy-guardian (app name "Overwatch").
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
