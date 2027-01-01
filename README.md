# Centurion — private-use desktop pilot

Previously Overwatch. See [Windows installation and migration](docs/one-folder-updates.md) before switching builds.

> **Contributors and AI assistants:** start with [AGENTS.md](AGENTS.md), then [docs/HANDOFF.md](docs/HANDOFF.md) and [docs/ROADMAP.md](docs/ROADMAP.md).

Self-hosted, local-first personal privacy management pilot. Includes a 1,002-record research source directory plus 481 additional and 645 registry-derived research leads (see docs/research-directory.md, docs/coverage-expansion.md and THIRD_PARTY_NOTICES.md), 220 documented assisted form procedure records (including alternative scopes), 63 reviewed email procedures (32 of them can also be approved for automatic sending), jurisdiction-specific letter wording for 20 places (docs/jurisdiction-letters.md), 25 supervised email prefill routes (one with optional separately approved full-name assistance), 85 forms that can be filled in for you to check and send (docs/form-fill.md), [Autopilot](docs/autopilot.md) modes for the jobs you enable, encrypted profiles and exposure review, recurring discovery watches, approved follow-ups, optional renewable mailbox authorization, local monitoring sessions, aggregate reporting, locked scheduled reminders, and backup and maintenance tools. **Zero fully automated live broker integrations.** Synthetic tests are not proof of real removals.

## Project scope
Private personal use for the maintainer and individually consenting close friends and family. No commercial distribution, subscription, public hosted service or unattended broker access is in scope. The standalone Windows desktop is the primary deployment target. See [private-use readiness and testing plan](docs/private-use-readiness.md) and [feature-gap assessment](docs/private-feature-gap-assessment.md). The Docker and PostgreSQL laboratories remain synthetic and separately blocked from real-data deployment.

## Windows desktop
Download `Centurion-Windows-x64.zip` from the newest [GitHub Release](https://github.com/Aggressivepillow/Centurion/releases/latest), extract all files and run `Start Centurion.cmd`. Builds are unsigned. Once it is open, **Install on this PC** and **Update** are in the app. See [installing](docs/install.md) and [updates](docs/one-folder-updates.md). Or run from source:
```powershell
# Install Python 3.14.11 x64 from a trusted source first.
py -3.14 -c "import sys,struct; assert sys.version_info[:3]==(3,14,11) and struct.calcsize('P')==8"
if ($LASTEXITCODE -ne 0) { throw 'Expected Python 3.14.11 x64' }
if ((Test-Path .venv) -or (Test-Path .verified-wheels)) { throw 'Use a fresh checkout and wheelhouse' }
py -3.14 -m venv .venv
if ($LASTEXITCODE -ne 0) { throw 'Venv creation failed' }
$py = ".\.venv\Scripts\python.exe"
& $py -m pip download --only-binary=:all: --no-deps --require-hashes -r requirements-lock-windows.txt --dest .verified-wheels
if ($LASTEXITCODE -ne 0) { throw 'Wheel verification failed' }
& $py -m pip install --no-index --find-links .verified-wheels --only-binary=:all: 'pip==26.3.1'
if ($LASTEXITCODE -ne 0) { throw 'Pip installation failed' }
& $py -m pip install --no-index --find-links .verified-wheels --only-binary=:all: -r requirements-oauth.txt
if ($LASTEXITCODE -ne 0) { throw 'Offline dependency installation failed' }
& $py -m pip check
if ($LASTEXITCODE -ne 0) { throw 'Dependency check failed' }
& $py -m privacy_guardian.desktop
```
The desktop keeps its data in ~/.privacy-guardian. **Install on this PC** copies it to `Documents\Centurion Data` and uses that copy from then on. Use fictional identities for development testing. Do not upload profile data, keys, tokens or databases to the repository.

## Local web demo and Ubuntu
Windows: scripts/start-windows.ps1. Ubuntu: sh scripts/start-ubuntu.sh. Open http://127.0.0.1:8765 with the locally generated dashboard token and username guardian. The web demo is synthetic except the separately protected manual operations console. Do not expose outside loopback. Docker Compose instructions in docs/operational-deployment.md. Desktop on Ubuntu may require python3-tk.

## Scheduled local checks
See docs/locked-monitor.md for Ubuntu user timer and Windows signed-in task configuration. The locked monitor writes aggregate due counts and freshness status, not decrypted schedules or live broker observations. Optional OS-protected local-review enrollment is disabled by default; see docs/service-credentials.md and docs/linux-service-review.md. No scheduled external submissions, except the opt-in, owner-approved automation phases in docs/ROADMAP.md (Phase 1 sends only emails you approved one by one, see docs/auto-send.md, and Phase 2 can open only reviewed confirmation links, of which there are none today, see docs/inbox-automation.md).

## Release and validation
Maintenance includes an opt-in published-release version check; it does not download or install updates. See docs/release-check.md. Docker deployment smoke testing validates the synthetic dashboard only. See docs/release-candidate-0.68.md and docs/production-readiness.md for release gates and the supervised pilot checklist. The release candidate is not a signed production release.

## PostgreSQL laboratory
Optional synthetic transactional queue and dedicated PostgreSQL integration workflow; see docs/postgres-lab.md. No live records are migrated. The isolated subject laboratory now has a local authenticated dashboard and launcher; see docs/lab-dashboard.md.

## Tests
Install requirements-dev.txt, then run python -m unittest discover -s tests -v. Use the reviewed platform wheel hash baseline and check current audit evidence before private use. See docs/desktop.md, docs/oauth-cache.md, docs/backup-and-exposure-desktop.md, docs/local-integrations.md and docs/architecture.md for remaining gates and limitations.
