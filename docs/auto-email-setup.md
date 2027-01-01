# Setup checklist

Added December 21, 2026. Code: `privacy_guardian/auto_email_setup.py`; tests: `tests/test_auto_email_setup.py`.

Open it from Home, Removal plan, the Automation dashboard or Ctrl+K. One window lists seven steps in order, from the
first run on. Each shows Done, To do, Waiting or Check, one plain sentence, and a button for that step:

1. **Choose a passphrase.** One window, typed twice, at least 12 characters. Creates the encrypted vault and pauses
   external actions.
2. **About you.** One window for your name, email, and optionally home address and phone, with a box confirming they are
   your own. If a saved name or email cannot be used in a letter, the step says what to change and Fix profile opens it.
3. **Allow Centurion to send.** Not paused. The Gmail sign-in and review key cannot be saved or checked while paused.
4. **Connect your Gmail.** A saved Gmail sign-in exists. **Get the Google file** explains the Google desktop client file and has an **Open Google's page** button. **Connect Gmail** offers the newest usable `client_secret*.json` in Downloads, so it does not have to be browsed for.
   When no client file is found, the checklist highlights **Use app password**. It links to account creation, two-step verification and the app password page. Only use this with a separate mailbox. Centurion tests read-only sign-in before saving the credential. No test email is sent. See [gmail-app-password.md](gmail-app-password.md).
   Reconnect signs in again for the same address without the Google file, and keeps the old sign-in unless the new one
   works. To change the address or file, use Disconnect locally on the Mailbox authorization page first.
5. **Let it send without your passphrase** (the local review key). Works, with its expiry date. Renew asks to revoke the old key first.
6. **Read and approve your emails.** Counts verified, unexpired approvals and the emails still ready to review. You include or skip each one.
   After a first real email has been sent, **Send all now** sends the rest one after another. See [auto-send.md](auto-send.md).
7. **Send a few each day.** Asks Windows Task Scheduler whether `PrivacyGuardian-AutoSend` is registered and enabled, and shows
   the last run. Turning it on asks once in the app, showing that real emails will be sent, and the window that opens does not ask to type it again. Turning it off opens the window directly.

Once Gmail is connected, **Do the rest for me** covers steps 5 to 7 with one agreement, through [Automate everything](hands-off.md).

**Emails** on Home opens the list of removal emails with their status: Approved with the date, Sent with the date,
or Not included. If something above is still missing, it opens this checklist instead.

The window only reads local state. It does not connect, approve, register or send by itself. Every existing prompt
stays: mailbox consent, vault passphrase, typed `SEND AUTOMATICALLY`, and the daily-run agreement. The rules in
[auto-send.md](auto-send.md) are unchanged.

**Limits:** a saved Gmail sign-in may already have ended at Google. While the Google app is in Testing, sign-ins last 7
days ([Google's audience help](https://support.google.com/cloud/answer/15549945)). A run that cannot sign in sends
nothing and keeps the approvals, and the window asks you to reconnect. A build outside
the one-folder app cannot register the task from this window.

Tests use a fictional profile, a fake key protector and a fake Task Scheduler answer. No real mailbox or task was used.
