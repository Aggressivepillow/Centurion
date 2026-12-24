# Clear from Google

Added December 24, 2026. Code: `privacy_guardian/google_cleanup.py`; tests: `tests/test_google_cleanup.py`. Open it from
[Check back](check-back.md) or Jump to (Ctrl+K).

A page a site has removed can stay in Google's results for a while. The window lists the saved pages you last saw as **gone**.

1. Click **Copy and open Google's tool**. Centurion copies the old address and opens Google's Refresh Outdated Content tool in your
   browser.
2. Sign in to Google, paste the address and submit. If Google asks for words, type one or two that its result still shows but the page
   no longer has.
3. Click **I asked Google**. Google shows its decision on its own page; Centurion cannot see it.

**Results about you** opens Google's own watch for your phone, email and home address in search results.

## What Google says
Read December 24, 2026 on [Refresh Outdated Content](https://support.google.com/webmasters/answer/7041154),
[Refresh outdated content in Search](https://support.google.com/websearch/answer/6349986) and
[Results about you](https://support.google.com/websearch/answer/12719076).

- The tool is for people who do not own the page, when it no longer exists or has changed a lot. Information still on the live page is
  refused.
- It needs a Google account and can take a few days.
- Results about you is for adults in certain countries, which the page does not name. It removes results from Google Search only.

## What is stored
`google_asks` in `delivery.db`: the listing id and when you said you asked. No address or name. Copied addresses stay out of Windows
clipboard history and are cleared when you move on. Centurion sends Google nothing itself.

Tested with fictional pages only. No real request has been made to Google.
