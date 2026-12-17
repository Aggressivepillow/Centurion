# Research directory and assisted operation — v0.8

The bundled directory is adapted from Opt Out Rights Foundation, Broker Directory, https://github.com/OptOutRights/broker-directory/blob/main/data/brokers.csv, licensed Creative Commons Attribution 4.0 International (https://creativecommons.org/licenses/by/4.0/). Source blob 9b9c9579c26fd038dddcbe2f6063a6360976b471; retrieved 2026-12-13. 1002 input records; 1002 retained, 0 skipped. Changes: selected names, normalized website hostnames (including bare domains), retained category labels, dropped incomplete/duplicate rows and all opt-out URLs, contacts, risk ratings and descriptive claims. This adapted dataset retains attribution. Research metadata is unverified, not a validated list of active brokers; no requests or scans have occurred. It is separate from the application code and the verified procedure catalog. No Optery NC dataset imported.

## Registry-derived leads (second source)
`privacy_guardian/data/research_candidates_registries.json` adds 645 broker hosts that are not in the directory above. It is adapted from the f*ck_data_brokers broker list at commit 8b8aec5fe292b093a64fd5092bf5bfbe0c5b3de0 (MIT; notice in THIRD_PARTY_NOTICES.md and inside the data file), which draws on the California, Oregon and Texas data broker registries, reviewed reports and large platforms. Categories record provenance only: "Registered data broker (State)", "Reported broker" (with EU or UK where upstream limited it to those regions) and "Platform". Every email address, opt-out or rights URL and note was dropped: upstream contact data is unreviewed and changes hourly, so it is never trusted here. Rows are unverified research leads; nothing is sent, scanned or promoted to a procedure by importing them. Rebuild from a pinned local checkout, offline, with:
    python -I scripts/build_registry_leads.py PATH_TO_CHECKOUT COMMIT_SHA YYYY-MM-DD
Review the diff before committing a refresh. Never point this at a live branch without pinning the commit.

Run from the virtual environment:
    python -m privacy_guardian.research_cli inspect
    python -m privacy_guardian.research_cli import
The import populates the local dashboard registry (default data/demo-registry.sqlite3), is idempotent, preserves matching curated entries, and never promotes an imported row to verified status. Refresh the dashboard after import. The import may contain multiple brands under one corporate group; coverage counts are candidate records, not unique legal entities. No network calls on import.

PeopleConnect's official suppression tool (https://suppression.peopleconnect.us/login) covers TruthFinder, Instant Checkmate, Intelius and US Search for name-search report visibility. Review terms and complete verification yourself. The shared account privacy center (https://suppression.peopleconnect.us/privacy-center) warns deleting user data also deletes associated suppressions. Do not equate account deletion with suppression. The catalog now has six reviewed procedures across four organizations.

Browser assistance: python -m privacy_guardian.assist_cli open peopleconnect-suppression --confirm
Uses the OS browser, not a bot. Only opens a fixed reviewed HTTPS URL after explicit user confirmation and a 90-day review freshness check. No data injection, automated submit, or verification. Browser runtime not smoke-tested in this environment; tests use a mock opener. Spokeo, BeenVerified and Acxiom direct pages could not be accessed for independent verification, and remain research candidates. Playwright live adapters remain outstanding.

Reminders: python -m privacy_guardian.assist_cli due
Run a local polling session: python -m privacy_guardian.assist_cli watch --seconds 3600
Shows due manual requests when the due set changes while the process runs; no email/desktop notifications, no installed service, no external traffic. Ctrl+C stops. Actual submissions and outcomes remain operator-attested. No personal attributes are collected.
