# Gmail app password

Added December 24, 2026. Code: `privacy_guardian/app_password_ui.py`, `enroll_app_password` in `oauth_sessions.py`;
tests: `tests/test_oauth_sessions.py`.

An easier alternative to the Google credential file. Open it with **Use app password** in the Setup checklist, or
**Use Gmail app password** on Mailbox authorization.

**An app password opens the whole mailbox:** anyone who has it can read, send and delete every email. Use it only with a
separate Gmail address made for opt-outs, never an everyday one. The window says this and will not connect until the box
"This address is used only for opt-out email" is ticked. Centurion cannot check that the address really is separate.

1. Turn on [2-Step Verification](https://support.google.com/accounts/answer/185833) for the opt-out address.
2. Create an app password at <https://myaccount.google.com/apppasswords>.
3. Paste the 16 letters into Centurion. It signs in once over TLS and reads nothing else, then saves it.

- Stored in `oauth.vault`, encrypted with a key derived from your vault key, like the Google sign-in. It is excluded from
  backups and migration the same way.
- It is used with IMAP and SMTP `LOGIN` over TLS to Gmail only. Every approval, pause, cap and duplicate check for
  sending is unchanged.
- To stop it: **Disconnect locally**, and delete the app password on Google's page. Changing the Google password also
  revokes it. **Reconnect** in the checklist accepts a new one for the same address.
- Google does not offer app passwords to every account (for example Advanced Protection, or some work and school
  accounts), and recommends Sign in with Google where possible. Use the Google file then.

Tests use a fictional address and fake servers. No real mailbox was used.
