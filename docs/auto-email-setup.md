# Automatic email setup

Added December 21, 2026. Code: `privacy_guardian/auto_email_setup.py`; tests: `tests/test_auto_email_setup.py`.

Open it from Home, Removal plan, the Automation dashboard or Ctrl+K. One window lists six steps in order. Each shows
Done, To do, Waiting or Check, one plain sentence, and a button that opens the existing screen for that step:

1. **Your profile.** An active profile of your own exists, with a legal name and one plain email address as its first email entry.
   If either cannot be used in a letter, the step says what to change and Fix profile opens it.
2. **External actions allowed.** Not paused. First-run setup starts paused, and the Gmail sign-in and review key cannot
   be saved or checked while paused.
3. **Gmail connected.** A saved Gmail sign-in exists. **Get the Google file** explains the Google desktop client file.
   Reconnect signs in again for the same address without the Google file, and keeps the old sign-in unless the new one
   works. To change the address or file, use Disconnect locally on the Mailbox authorization page first.
4. **Local review key.** Works, with its expiry date. Renew asks to revoke the old key first.
5. **Emails approved.** Counts verified, unexpired approvals and the emails still ready to review. You include or skip each one.
   After a first real email has been sent, **Send all now** sends the rest one after another. See [auto-send.md](auto-send.md).
6. **Daily run.** Asks Windows Task Scheduler whether `PrivacyGuardian-AutoSend` is registered and enabled, and shows
   the last run. Turning it on or off opens the existing scheduler window.

The window only reads local state. It does not connect, approve, register or send by itself. Every existing prompt
stays: mailbox consent, vault passphrase, typed `SEND AUTOMATICALLY` and typed `REGISTER`. The rules in
[auto-send.md](auto-send.md) are unchanged.

**Limits:** a saved Gmail sign-in may already have ended at Google. While the Google app is in Testing, sign-ins last 7
days ([Google's audience help](https://support.google.com/cloud/answer/15549945)). A run that cannot sign in sends
nothing and keeps the approvals, and the window asks you to reconnect. A build outside
the one-folder app cannot register the task from this window.

Tests use a fictional profile, a fake key protector and a fake Task Scheduler answer. No real mailbox or task was used.
