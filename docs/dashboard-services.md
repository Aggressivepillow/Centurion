# v0.5 — reporting and assisted privacy services

The loopback demo dashboard now shows registry coverage, synthetic cases, recent activity, recent event counts, isolated demo scheduler status and manual queue counts. JSON export is aggregate-only and excludes case/profile identifiers and identity fields. No actual privacy score or verified real-world removal count is fabricated. Event counts cover only the most recent 50 events, not full history. The demo queue is not the production worker queue. The UI is read-only with no authentication; do not enter real PII or expose it beyond loopback. Security response headers are defense in depth, not authentication.

The service catalog distinguishes search deindexing, public listing removal, account closure, sale opt-out, breach review and professional listing removal. Google and Bing official guidance was checked 2026-12-13:
- https://support.google.com/websearch/answer/9673730?hl=en
- https://support.microsoft.com/en-gb/bing/how-to-report-a-concern-or-contact-bing?nochrome=true

These are assisted manual guides, not automated integrations. Search result removal is not deletion at the source. Eligibility depends on provider policy and jurisdiction. Generic templates are local previews and contain no identity data. Account closure previews require explicit consequence review. No passwords, leaked datasets, actual account closures, search queries, breach API requests or automatic legal claims. Target URL validation checks syntax only; it is not an egress/SSRF policy. Privacy rights engine, verified broker expansion, authenticated profile management, report history, actual case/queue integration, production health checks and real service adapters remain deferred.

For tests install requirements-dev.txt. Run the existing demo launch commands from README.
