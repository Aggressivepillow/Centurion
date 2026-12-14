# Security assessment phase 3 — outbound authorization

Reviewed SMTP/IMAP transport, saved OAuth review, interactive sign-in, optional search API, exact listing HTTP probes, initial request and follow-up. Existing TLS certificate/hostname verification, fixed SMTP/IMAP endpoints, no automatic HTTP redirects on probes, minimum disclosure and uncertain-delivery no-retry controls retained.

PG-SEC-004: Initial and follow-up SMTP paths checked profile and route before a credential callback, but not afterward. Recheck current eligibility, approved content and pause state after that callback before reservation/send. Optional search rechecks self profile after consuming its local budget and before transport. No request is reserved after callback revocation in the tested path; a reserved search attempt still counts against its budget.

PG-SEC-005: Require literal True for dedicated mailbox, outbound approval, sign-in, token review, form handoff and optional search/billing confirmations in the reviewed paths. Nonliteral email approval cancels without reservation.

Residual limitations: local checks and network transmission cannot be atomically combined, including the interval after reservation. Existing TLS defaults are not certificate pinning; operating-system trust configuration and DNS remain relevant. Google full-mail scope is broader than read-only use; dedicated mailbox remains mandatory. OAuth library HTTP behavior and mailbox response resource limits require further review. No live requests, accounts or personal information used. CI pending.
