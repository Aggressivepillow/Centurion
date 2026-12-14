# v0.13 — Direct mailbox reply review and Google desktop sign-in

Install requirements-oauth.txt for interactive Google or Microsoft sign-in. Google requires an OAuth Desktop app client JSON created in your own Google Cloud project, authorized for the dedicated test mailbox. Keep the file outside the repository. The full mail scope https://mail.google.com/ is required by Gmail IMAP/SMTP; this is a broad restricted scope, even though this program selects the inbox read-only. Review Google consent and production verification requirements. The browser flow uses the official Google endpoints, local loopback redirect, PKCE and temporary credentials; no token storage or automated renewal.

Run python -m privacy_guardian.review_cli gmail --google-client PATH_TO_LOCAL_CLIENT_JSON
or python -m privacy_guardian.review_cli outlook --microsoft-client YOUR_PUBLIC_CLIENT_ID
or omit the client option to provide a temporary access token locally.

The program reads up to 50 recent message headers using BODY.PEEK over TLS and compares References/In-Reply-To to the delivery ledger. The output contains candidate request identifiers and mailbox UIDs; no raw headers or message bodies are persisted. A match does not authenticate the sender, confirm delivery or change request status. Manually inspect the actual message in your dedicated mailbox and attest the appropriate state via outbound_cli record. Sequence numbers and UIDs are session/mailbox-specific; they are not permanent global message identifiers. No unattended monitoring or automatic confirmation link following.

Provider sources: https://developers.google.com/identity/protocols/oauth2/native-app and https://developers.google.com/workspace/gmail/imap/xoauth2-protocol . Live sign-in and mailbox operation remain untested; mocked tests exercise policy and transport selection.
