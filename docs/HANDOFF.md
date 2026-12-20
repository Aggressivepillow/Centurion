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
  roadmap Phase 1 (automatic email requests), Phase 2 (automatic inbox handling); Phase 4 (monthly re-checks) in review.
- Owner progress with real data: vault and own profile created; first supervised removal (PeopleConnect suppression)
  under way. Phase 1 still needs an owner test on a Release build that includes PR #18.
- Next work: roadmap **Phase 3** (one-click forms). The owner asked (Dec 19) to keep building the remaining phases
  without waiting; they test the Release builds as they land.
- Known infrastructure issues: PostgreSQL lab can hit Docker Hub 429; sandboxed agents cannot download Actions
  artifacts (use `windows-exact-acceptance.yml`).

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
