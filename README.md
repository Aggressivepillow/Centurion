# Privacy Guardian — v0.20 development pilot

Self-hosted, local-first personal privacy management application. Includes an attributed 1,002-record research directory, eight reviewed assisted procedures, encrypted local profiles, manual request tracking and reminder scheduling, supervised Epsilon browser prefill, three reviewed email procedures, encrypted exposure review, backup sets and optional renewable Google/Microsoft mailbox credentials, removal planning, pause controls and local maintenance. **Zero fully automated live broker integrations.** Synthetic lifecycle tests are not proof of real removals.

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

## Tests
Install requirements-dev.txt, then run python -m unittest discover -s tests -v. Dependencies are development ranges; lock and audit before production. See docs/desktop.md, docs/oauth-cache.md, docs/backup-and-exposure-desktop.md, docs/local-integrations.md and docs/architecture.md for remaining gates and limitations.
