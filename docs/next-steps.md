# Next steps

Added December 22, 2026. Code: `privacy_guardian/search_flow.py`; tests: `tests/test_search_flow.py`. Open it from
[Search for me](self-search.md), Home or Jump to (Ctrl+K). It covers every page you saved, with one row per request even when one
request covers several sites.

1. **Centurion can email these for you.** Sites on the [automatic sending](auto-send.md) list. Select one, click **Read and
   include**, read the exact email and say yes. Then **Approve included** once for all of them. Nothing is sent from this window.
   The daily run in [Setup checklist](auto-email-setup.md) sends approved emails under its usual rules.
   With first emails allowed in [Automate everything](hands-off.md), up to 3 a day go without this step.
   **Read all on one page** shows all of them together and approves them at once. See [Automate everything](hands-off.md).
2. **Do these yourself.** Everything else: opt-out forms, forms whose address Centurion could not confirm, and sites with no known
   form. **Open link** opens it in your browser. Fill it in yourself, including any CAPTCHA or identity check, then click **I sent
   it**. The list keeps the status and a date to check back.

Well-known sites come first and say **Do first**. See [opt-out checklist](opt-out-checklist.md).

## Do these one by one

Code: `privacy_guardian/by_hand.py`; tests: `tests/test_by_hand.py`. This button works through list 2 one site at a time.

1. **Open the form** opens that site's link in your browser. Each click opens one link, with no second question.
2. Click **Copy** next to a detail and paste it into the form. Fill in and submit the form yourself, including any human check.
3. Click **I sent it** if the site accepted it. That records the request and shows the next site. The button stays off until you have
   opened the link. **Skip for now** records nothing, and **Back** returns to a skipped site. **Not listed there** works as in the list.

**Only what the form requires.** Centurion shows the boxes a form marks as required. Those lists come from reading the public form
pages on December 21 and 22, 2026 without filling anything in. They change over time, so trust the form. Some forms ask for an email
address first and send a link to the real form, so only the email address is offered. For Spokeo and Nuwber the list comes from other
guides. When nobody has read the form, Centurion offers only the address of your saved page. Pick anything else from
**It also requires**, for that site only. Birth dates, Social Security numbers and ID documents are never offered.

**Fill it in for me** appears for the 75 forms in `form_fill.READY`. It shows the exact details, and after a yes enters them in a temporary
browser window. You check them, answer anything else, do any human check and send the form. See [form filling](form-fill.md).

**Copied details** are marked so Windows does not keep them in clipboard history or sync them. Centurion empties the clipboard when
you move on or close the window, if it still holds that detail.

## Good to know

The line at the top counts requests started and still to do. "Site says done" is the site's claim, not proof.

**A company wrote back?** Click **Sort a reply** and paste the email. See [Sort a reply](reply-sort.md).

**Pages held for more details** are listed too. You ticked them as yours, and a request here names you, not the page. The page itself
stays held in Removal plan until more details match. Pages last seen as gone are left out.

**Companies without a public search page** are separate, because nobody can look up whether they hold anything about you. Emailing one
gives it your name and email address either way. The button says so and opens the one-by-one review of those emails.

**Limits.** Reviewed forms share one status with Removal tracker, which does not separate profiles. A form or email due for its
90-day check is not opened or sent. While external actions are paused, nothing opens and no email can be approved.

Tests use fictional people and a made-up mailbox. No real request has been made from this window.
