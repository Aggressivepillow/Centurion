# v0.16 — encrypted renewable mailbox authorization

The optional source CLI now supports explicitly enrolled renewable Google and Microsoft credentials for read-only, on-demand inbox correlation. Install requirements-oauth.txt. Register your own Google installed application or Microsoft public client as described in mailbox-review.md and desktop.md. Use a dedicated authorized mailbox. Provider consent requirements apply; Gmail's full mail scope is broader than read-only operations.

    python -m privacy_guardian.oauth_cli enroll gmail PATH_TO_CLIENT_JSON
    python -m privacy_guardian.oauth_cli enroll outlook PUBLIC_CLIENT_ID
    python -m privacy_guardian.oauth_cli status
    python -m privacy_guardian.oauth_cli review gmail
    python -m privacy_guardian.oauth_cli disconnect gmail

Each operation requires local passphrase unlock; enrollment and review require separate consent. Enrollment checks access to the nominated mailbox via read-only IMAP before saving credentials. Google uses installed-app PKCE and the official credential refresh library; Microsoft uses a serializable MSAL cache and silent acquisition for the matching account. No password, no token printed, no automatic send, no silent renewal daemon. One cached mailbox per provider. Cache content uses AES-GCM and HKDF-separated identity key material; only provider IDs and revisions are plaintext. SQLite transaction/CAS prevents a stale refresh overwriting a concurrent disconnect. It does not cancel already active network requests or guarantee secure memory deletion. Local disconnect does not revoke provider consent; remove application access in Google or Microsoft account settings separately. SQLite deletion is not guaranteed forensic erasure.

The credential cache is excluded from the identity/exposure backup set. Recovery inspection mode blocks access. Integrated key rotation must account for this additional database; do not invoke low-level key rotation on active multi-store data. Do not publish client JSON, tokens, databases or logs. Windows file ACLs must be locally verified. No actual provider enrollment, OAuth renewal or mailbox access tested live. Desktop still supports temporary tokens, and the optional OAuth libraries are not included in the executable.

References: https://learn.microsoft.com/en-us/entra/msal/python/advanced/msal-python-token-cache-serialization ; https://learn.microsoft.com/en-us/entra/msal/python/getting-started/acquiring-tokens ; https://google-auth.readthedocs.io/en/latest/reference/google.oauth2.credentials.html . Tests exercise fake provider and IMAP flows.