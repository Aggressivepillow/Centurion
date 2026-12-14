# v0.6 — local AI, deployment, hardening and assisted operations

## Operational manual tracker
First verified procedure family: LexisNexis Risk Solutions. Official pages reviewed December 13, 2026: https://consumer.risk.lexisnexis.com/opt , https://consumer.risk.lexisnexis.com/optrequest , https://consumer.risk.lexisnexis.com/privacy , https://consumer.risk.lexisnexis.com/request . The marketing opt-out and state-rights request are tracked independently. Eligibility, scope and exemptions must be reviewed on the official portal; do not assert legal rights that do not apply. No identity documents or actual identities are collected. This tracker stores only procedure IDs, timestamps and operator attestations, for one operator/subject only. It never opens a link, sends requests, verifies a listing, or claims deletion. A 14-day follow-up and 30-day recheck are internal reminders, not statutory deadlines. Review age expires after 90 days; catalog dates are metadata, not a live availability guarantee.

Run from repository root in the virtual environment:
    python -m privacy_guardian.manage catalog
    python -m privacy_guardian.manage start lexisnexis-marketing
    python -m privacy_guardian.manage status
After actually submitting manually on the official site:
    python -m privacy_guardian.manage record lexisnexis-marketing record_submitted --attest
After actual completion claim:
    python -m privacy_guardian.manage record lexisnexis-marketing record_completion_claim --attest
    python -m privacy_guardian.manage history
Never attest simulated or imagined events in the operational ledger. Due items persist but no real monitoring daemon is installed. Run status periodically. Separate from synthetic dashboard and vault. Other people-search opt-out pages could not be retrieved during this batch, so remain candidates.

## Local advice
    python -m privacy_guardian.manage analyze-public public-policy.txt --confirm-public
Optional installed local Ollama model:
    python -m privacy_guardian.manage analyze-public public-policy.txt --confirm-public --model YOUR_MODEL
Only public text without PII, secrets or tokens. Fixed loopback endpoint, no proxies/redirects. Deterministic fallback. Model output is untrusted advisory text, never an action. No local model installed or live Ollama test performed; public-text confirmation is an operator attestation, not a PII detector. No cloud integration.

## Deployment
Windows: run scripts/start-windows.ps1 from PowerShell using your usual execution policy. Ubuntu: sh scripts/start-ubuntu.sh. Both use Python virtual environments and bind dashboard to loopback; temporary session token printed locally if no token configured. Open http://127.0.0.1:8765 with username guardian and the displayed password. This is still a synthetic read-only dashboard. Never publish the port, use real PII, or share tokens. Dashboard gate uses HTTP Basic with a high-entropy token, not a production identity provider or TLS. For compatibility the bare uvicorn demo may run without a token; launch scripts and Compose require one. Local processes can still access local files. Do not use unencrypted Basic authentication on a network.

Docker Compose on Ubuntu: create .env locally containing PG_DASHBOARD_TOKEN=<random 32+ character secret>. Generate via python3 -c 'import secrets; print(secrets.token_urlsafe(32))'. Restrict file permissions. Run docker compose up --build -d. Port published to host loopback only. Non-root container, read-only root filesystem, dropped capabilities, persistent named volume. The Docker deployment runs the demo dashboard, not the operational tracker or continuous removal service. Docker image/runtime, Windows script and Ubuntu script require platform smoke tests; no executable release, PostgreSQL migration, production auth, live mailbox, actual broker automation or secure vault integration yet. Dependency versions are ranges; reproducible lock and audits remain required.

## Production gates
Verify live procedures and permissions per broker; implement safe user-assisted browser adapters, authenticated mail correlation and consent; operational scheduler and notifications; secure key storage/rotation and encrypted backups; application-wide authentication and access control; PostgreSQL migration and crash-safe delivery; platform tests and pilot with actual authorized requests. No real PII in source or CI. Public repository. No automation bypass of CAPTCHA or verification.
