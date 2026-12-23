# Next steps

Added December 22, 2026. Code: `privacy_guardian/search_flow.py`; tests: `tests/test_search_flow.py`. Open it from
[Search for me](self-search.md), Home or Jump to (Ctrl+K). It covers every page you saved, with one row per request even when one
request covers several sites.

1. **Centurion can email these for you.** Sites on the [automatic sending](auto-send.md) list. Select one, click **Read and
   include**, read the exact email and say yes. Then **Approve included** once for all of them. Nothing is sent from this window.
   The daily run in [Automatic email setup](auto-email-setup.md) sends approved emails under its usual rules.
2. **Do these yourself.** Everything else: opt-out forms, forms whose address Centurion could not confirm, and sites with no known
   form. **Open link** opens it in your browser. Fill it in yourself, including any CAPTCHA or identity check, then click **I sent
   it**. The list keeps the status and a date to check back.

The line at the top counts requests started and still to do. "Site says done" is the site's claim, not proof.

**A company wrote back?** Click **Sort a reply** and paste the email. See [Sort a reply](reply-sort.md).

**Pages held for more details** are listed too. You ticked them as yours, and a request here names you, not the page. The page itself
stays held in Removal plan until more details match. Pages last seen as gone are left out.

**Companies without a public search page** are separate, because nobody can look up whether they hold anything about you. Emailing one
gives it your name and email address either way. The button says so and opens the one-by-one review of those emails.

**Limits.** Reviewed forms share one status with Removal tracker, which does not separate profiles. A form or email due for its
90-day check is not opened or sent. While external actions are paused, nothing opens and no email can be approved.

Tests use fictional people and a made-up mailbox. No real request has been made from this window.
