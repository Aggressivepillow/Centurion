# Privacy Guardian — v0.68 release-candidate pilot

Self-hosted, local-first personal privacy management pilot. Includes a 1,002-record research source directory, 18 documented assisted form procedures, three email procedures, four supervised email prefill routes (one with optional separately approved full-name assistance), encrypted profiles and exposure review, recurring discovery watches, approved follow-ups, optional renewable mailbox authorization, local monitoring sessions, aggregate reporting, locked scheduled reminders, and backup and maintenance tools. **Zero fully automated live broker integrations.** Synthetic tests are not proof of real removals.

## Windows desktop
Use the successful **Windows desktop build** GitHub Actions artifact (unsigned onedir build; extract all files). Verify the package manifest before running. See docs/release-integrity.md. Or run from source:
```powershell
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install --upgrade 'pip>=26.2,<27'
.venv\Scripts\python.exe -m pip install -r requirements-oauth.txt
.venv\Scripts\python.exe -m privacy_guardian.desktop
```
The desktop defaults to ~/.privacy-guardian. Use fictional identities for development testing. Do not upload profile data, keys, tokens or databases to the repository.

## Local web demo and Ubuntu
Windows: scripts/start-windows.ps1. Ubuntu: sh scripts/start-ubuntu.sh. Open http://127.0.0.1:8765 with the locally generated dashboard token and username guardian. The web demo is synthetic except the separately protected manual operations console. Do not expose outside loopback. Docker Compose instructions in docs/operational-deployment.md. Desktop on Ubuntu may require python3-tk.

## Scheduled local checks
See docs/locked-monitor.md for Ubuntu user timer and Windows signed-in task configuration. The locked monitor writes aggregate due counts and freshness status, not decrypted schedules or live broker observations. Optional OS-protected local-review enrollment is disabled by default; see docs/service-credentials.md and docs/linux-service-review.md. No scheduled external submissions.

## Release and validation
Maintenance includes an opt-in published-release version check; it does not download or install updates. See docs/release-check.md. Docker deployment smoke testing validates the synthetic dashboard only. See docs/release-candidate-0.68.md and docs/production-readiness.md for release gates and the supervised pilot checklist. The release candidate is not a signed production release.

## PostgreSQL laboratory
Optional synthetic transactional queue and dedicated PostgreSQL integration workflow; see docs/postgres-lab.md. No live records are migrated. The isolated subject laboratory now has a local authenticated dashboard and launcher; see docs/lab-dashboard.md.

## Tests
Install requirements-dev.txt, then run python -m unittest discover -s tests -v. Dependencies are development ranges; lock and audit before production. See docs/desktop.md, docs/oauth-cache.md, docs/backup-and-exposure-desktop.md, docs/local-integrations.md and docs/architecture.md for remaining gates and limitations.
