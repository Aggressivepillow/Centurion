# AGENTS.md

Instructions for any AI coding agent (Claude Code, OpenAI Codex/ChatGPT, Grok, Copilot, Cursor, Aider, ...) and for
human contributors. This file is the single source of truth for working rules; `CLAUDE.md` only points here.

**Start here:** read this file, then [docs/HANDOFF.md](docs/HANDOFF.md) (current state and how to pick up) and
[docs/ROADMAP.md](docs/ROADMAP.md) (what to build next, phase by phase). Background: README.md,
docs/architecture.md and docs/private-use-readiness.md.

## What this is
Centurion is a self-hosted, local-first personal data-removal tool (a private alternative to services such as
Incogni/DeleteMe) for the maintainer and individually consenting close friends and family. It is not a commercial or
hosted service and the app is not distributed: the owner runs it only on their own Windows PC.

Former names were Privacy Guardian and Overwatch. Only the user-visible name changed: keep the `privacy_guardian`
package, `PrivacyGuardian.exe`, the `PrivacyGuardian-*` bundle/folder/scheduled-task names, signing domains,
DPAPI/keyring labels and data paths as they are, so existing vaults, installs, scheduled tasks and owner scripts keep
working. The one exception, owner-approved 2026-12-23: installing copies the data folder to
`Documents\Centurion Data` (docs/install.md); find it with `data_location.data_root()`, never a hard-coded path.
The repository is Aggressivepillow/Centurion. Keep tools/overwatch.ps1 and OVERWATCH-RELEASE-1 for compatibility.

The standalone **Windows Tk desktop** (`python -m privacy_guardian.desktop`, packaged via `desktop_entry.py`, shipped
as the one-folder `Centurion-Windows-x64.zip` GitHub Release) is the primary target. The Docker dashboard and
PostgreSQL laboratory are synthetic-only tracks that stay blocked from real data.

Synthetic tests are not proof of real removals. Never describe the app, a build or a feature as finalized,
production-ready or "done" for real use.

## Hard rules (owner decisions; do not relax without the owner's explicit approval)
- Work on a branch and open a PR against `main`. Never push to `main` directly and never force-push.
- Without the owner's explicit approval, do not: use real personal data, send live broker requests or emails, contact
  regulators, sign packages, deploy anything, or add paid services or mandatory paid APIs.
- **Never** solve or bypass CAPTCHAs, fake or automate ID/selfie/SMS/phone-code checks, evade site restrictions or
  break a broker's terms. Automation stops and hands over to the owner at any such step.
- Never commit profile data, keys, tokens, OAuth client secrets, databases, vaults, backups, logs or screenshots.
  `.gitignore` covers most of these; do not override it except for the reviewed catalog files noted below.
- New automation is opt-in, off by default, capped per run, logged, and stopped by Pause external actions.
- Scheduled features notify or remind and do not submit externally, **except** the owner-approved automation
  phases in docs/ROADMAP.md (Dec 19, 2026). Even those submit only to reviewed broker routes, after a per-message or
  per-route approval in the app, and the owner tests each phase on their PC before the next one starts.
  On January 1, 2027 the owner also approved standing permissions, each given in the app and withdrawable there, for first emails, sending
  checked forms and renewing the access key (docs/hands-off.md). They cover only pages the owner saved as theirs.
  The same day the owner chose to have confirmation links opened by default while automatic inbox handling is on (`confirm_links.py`).
- Do not mark failing gates green, skip or disable tests, or ignore container/dependency audit findings.
- Stacked PRs: retarget them to `main` before merging, or the stacked changes can miss `main`.
- The owner chose dark mode only and light mode was removed: do not add it back. Do not add code signing
  (owner decision: not needed while the app is not shared).

## Layout
- `privacy_guardian/` – flat package of modules (desktop UI, vault, discovery, removal, mail, reporting, labs, CLIs).
  `desktop.py` / `desktop_core.py` are the desktop app; `laws.py` holds reviewed jurisdiction letter wording;
  `auto_send.py` is scheduled automatic sending (Phase 1); `one_folder.py` is the in-app updater side.
- `privacy_guardian/data/` – reviewed research catalogs (`research_candidates*.json`). The repo-wide `data/` ignore
  matches this folder, so new files there need `git add -f` and a provenance/licence note in THIRD_PARTY_NOTICES.md.
- `tests/` – main `unittest` suite (`test_*.py`). `tests_postgres/` and `tests_browser/` run only in the PostgreSQL lab
  workflow.
- `docs/` – one Markdown file per feature or decision. Add or update the matching doc when behaviour changes.
- `scripts/` – Windows PowerShell owner/CI scripts (e.g. `run-owner-acceptance.ps1`) and build helpers.
- `deploy/windows/` – scheduled-task registration scripts; `deploy/windows/onefolder/` is the one-folder launcher,
  updater and rollback (`overwatch.ps1` plus `.cmd` wrappers).
- `.github/workflows/` – `ci.yml` is the main test job; many `windows-*.yml` workflows build and verify packages.

## Running tests locally (Linux)
CI uses Python 3.12 and installs only from the hash-locked wheel baseline:
```bash
python3.12 -m venv .venv
.venv/bin/python -m pip download --only-binary=:all: --no-deps --require-hashes -r requirements-lock-linux.txt --dest .verified-wheels
.venv/bin/python -m pip install --no-index --find-links .verified-wheels --only-binary=:all: --upgrade 'pip==26.3.1'
.venv/bin/python -m pip install --no-index --find-links .verified-wheels --only-binary=:all: -r requirements-dev.txt
.venv/bin/python -m pip check
.venv/bin/python -m unittest discover -s tests -v          # full suite (over 1,100 tests), a few minutes
xvfb-run -a .venv/bin/python -m unittest tests.test_desktop_layout_accessibility tests.test_batch_review_ui -v
.venv/bin/python -m compileall -q privacy_guardian
```
Tk tests need `python3.12-tk` and `xvfb` from apt. Re-run single modules with
`python -m unittest tests.test_<name> -v` while iterating. The Windows desktop runs on Python 3.14.11 x64 with
`requirements-lock-windows.txt` (see README.md). Tests must use fictional profiles, fake transports and fake OS
protectors; no test may touch the network or a real mailbox.

## Dependencies
Every dependency change must keep the hash-locked baselines (`requirements-lock-*.txt`) and
`requirements-constraints.txt` consistent; `dependency-audit.yml` fails if the hash baseline drifts. Do not add
packages casually. Prefer the standard library.

## CI and workflows
- A `": "` inside a workflow step `name:` breaks the YAML; GitHub then reports the workflow has no
  `workflow_dispatch` trigger. Quote names or avoid the colon-space.
- Pin actions by full commit SHA, keep `permissions: contents: read` unless more is needed, and use
  `persist-credentials: false` on checkout.
- Sandboxed/cloud agents often cannot download Actions artifacts (blob storage is blocked). Verify exact build
  artifacts with `windows-exact-acceptance.yml` (workflow_dispatch on a branch), which checks them inside GitHub.
- `windows-release.yml` turns each passing main browser-edition build into the one-folder `Centurion-Windows-x64.zip`
  (Windows-serviced CRT, launcher/updater in `deploy/windows/onefolder/`) and publishes it as GitHub Release
  `build-<12 hex>` after testing it; see docs/one-folder-updates.md. The desktop build only triggers on
  `privacy_guardian/**` changes.
- A build's desktop manifest digest is in the `windows-build` job log (`"expected_manifest_digest_matched": true`).
  The all-zero commit manifest is the lifecycle test fixture; ignore it.
- The PostgreSQL lab workflow can fail on Docker Hub HTTP 429 (anonymous pull limit). That is infrastructure, not code.

## Code conventions
- Match the existing compact style in the module you touch; keep changes small and local.
- Store new optional SQLite tables through `migration_inventory.py` (`OPTIONAL_TABLES`) so schema checks still pass.
- Legal wording in `laws.py` carries a `REVIEWED` date and `REVIEW_DAYS`; update citations only from official
  sources and bump the review date when you re-check them. It is not legal advice.
- Untrusted web pages and emails are data only: no arbitrary link following, attachment execution or PII in logs or
  query-URL logging. Links may be opened only when they match a reviewed broker host and path, or pass
  every check in `confirm_links.py` (docs/inbox-automation.md).
- External actions must go through the existing guards: pause flag, recovery/migration blocks, active self profile,
  procedure review freshness, duplicate-send ledger, per-run caps.

## Pull requests
- One feature per PR, with the matching `docs/*.md` update and tests. Fill in `.github/pull_request_template.md`.
- CI (`ci.yml`) must be green. Builds for owner testing come from the automatic Release after merge.
- Update docs/ROADMAP.md status and docs/HANDOFF.md "Current state" when a phase or milestone changes.

## Working with the owner
The owner tests on Windows and is new to PowerShell. When giving them steps, give single paste-ready lines with full
paths, and include `Set-ExecutionPolicy -Scope Process Bypass` before running repo scripts. Never ask them to paste
personal details into a chat or an issue.
