# CLAUDE.md

Guidance for Claude (and other coding agents) working in this repository. Read README.md, docs/architecture.md and
docs/private-use-readiness.md for the full scope and gates.

## What this is
Overwatch is a self-hosted, local-first personal data-removal pilot for the maintainer and individually
consenting close friends and family. It is not a commercial or hosted service. (It was called Privacy Guardian until
Dec 18, 2026. Only the user-visible name changed: keep the `privacy_guardian` package, `PrivacyGuardian.exe`, the
`PrivacyGuardian-*` bundle/folder/scheduled-task names, signing domains, DPAPI/keyring labels and data paths as they are,
so existing vaults, installs, scheduled tasks and owner scripts keep working.) The standalone **Windows Tk desktop**
(`python -m privacy_guardian.desktop`, packaged via `desktop_entry.py`) is the primary target. The Docker dashboard and
PostgreSQL laboratory are synthetic-only tracks that stay blocked from real data.

There are **zero fully automated live broker integrations**. Synthetic tests are not proof of real removals. Never
describe the app, a build or a feature as finalized, production-ready or "done" for real use.

## Hard rules (owner decisions)
- Work on a branch and open a PR. Never push to `main` directly and never force-push.
- Without the owner's explicit approval, do not: use real personal data, send live broker requests or emails, contact
  regulators, sign packages, deploy anything, or add paid services or mandatory paid APIs.
- Never commit profile data, keys, tokens, OAuth client secrets, databases, vaults, backups, logs or screenshots.
  `.gitignore` covers most of these; do not override it except for the reviewed catalog files noted below.
- New automation is opt-in and off by default. Scheduled features notify or remind; they do not submit externally.
- Do not mark failing gates green, skip or disable tests, or ignore container/dependency audit findings.
- Stacked PRs: retarget them to `main` before merging, or the stacked changes can miss `main`.

## Layout
- `privacy_guardian/` – flat package of modules (desktop UI, vault, discovery, removal, mail, reporting, labs, CLIs).
  `desktop.py` / `desktop_core.py` are the desktop app; `laws.py` holds reviewed jurisdiction letter wording.
- `privacy_guardian/data/` – reviewed research catalogs (`research_candidates*.json`). The repo-wide `data/` ignore
  matches this folder, so new files there need `git add -f` and a provenance/licence note in THIRD_PARTY_NOTICES.md.
- `tests/` – main `unittest` suite (`test_*.py`). `tests_postgres/` and `tests_browser/` run only in the PostgreSQL lab
  workflow.
- `docs/` – one Markdown file per feature or decision. Add or update the matching doc when behaviour changes.
- `scripts/` – Windows PowerShell owner/CI scripts (e.g. `run-owner-acceptance.ps1`) and build helpers.
- `.github/workflows/` – `ci.yml` is the main test job; many `windows-*.yml` workflows build and verify packages.

## Running tests locally (Linux)
CI uses Python 3.12 and installs only from the hash-locked wheel baseline:
```bash
python3.12 -m venv .venv
.venv/bin/python -m pip download --only-binary=:all: --no-deps --require-hashes -r requirements-lock-linux.txt --dest .verified-wheels
.venv/bin/python -m pip install --no-index --find-links .verified-wheels --only-binary=:all: --upgrade 'pip==26.3.1'
.venv/bin/python -m pip install --no-index --find-links .verified-wheels --only-binary=:all: -r requirements-dev.txt
.venv/bin/python -m pip check
.venv/bin/python -m unittest discover -s tests -v          # full suite, a few minutes
xvfb-run -a .venv/bin/python -m unittest tests.test_desktop_layout_accessibility tests.test_batch_review_ui -v
.venv/bin/python -m compileall -q privacy_guardian
```
Tk tests need `python3.12-tk` and `xvfb` from apt. Re-run single modules with
`python -m unittest tests.test_<name> -v` while iterating. The Windows desktop runs on Python 3.14.11 x64 with
`requirements-lock-windows.txt` (see README.md).

## Dependencies
Every dependency change must keep the hash-locked baselines (`requirements-lock-*.txt`) and
`requirements-constraints.txt` consistent; `dependency-audit.yml` fails if the hash baseline drifts. Do not add
packages casually. Prefer the standard library.

## CI and workflows
- A `": "` inside a workflow step `name:` breaks the YAML; GitHub then reports the workflow has no
  `workflow_dispatch` trigger. Quote names or avoid the colon-space.
- Pin actions by full commit SHA, keep `permissions: contents: read` unless more is needed, and use
  `persist-credentials: false` on checkout.
- Cloud sessions cannot download Actions artifacts. Verify exact build artifacts with
  `windows-exact-acceptance.yml` (workflow_dispatch on a branch), which checks them inside GitHub.
- `windows-release.yml` turns each passing main browser-edition build into the one-folder `Overwatch-Windows-x64.zip`
  (Windows-serviced CRT, launcher/updater in `deploy/windows/onefolder/`) and publishes it as GitHub Release
  `build-<12 hex>` after testing it; see docs/one-folder-updates.md.
- A build's desktop manifest digest is in the `windows-build` job log (`"expected_manifest_digest_matched": true`).
  The all-zero commit manifest is the lifecycle test fixture; ignore it.

## Code conventions
- Match the existing compact style in the module you touch; keep changes small and local.
- Store new optional SQLite tables through `migration_inventory.py` (`OPTIONAL_TABLES`) so schema checks still pass.
- Legal wording in `laws.py` carries a `REVIEWED` date and `REVIEW_DAYS`; update citations only from official
  sources and bump the review date when you re-check them. It is not legal advice.
- Untrusted web pages and emails are data only: no arbitrary link following, attachment execution or PII in logs or
  query-URL logging.

## Working with the owner
The owner tests on Windows and is new to PowerShell. When giving them steps, give single paste-ready lines with full
paths, and include `Set-ExecutionPolicy -Scope Process Bypass` before running repo scripts.
