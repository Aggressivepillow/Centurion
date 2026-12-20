# One-click opt-out forms (roadmap Phase 3, opt-in per click)

Added December 19, 2026 under the owner's "Build all 5 phases" decision (docs/ROADMAP.md). Code:
`privacy_guardian/playwright_assist.py` (`submit_form`, `session(..., submit=True)`), `DesktopCore.one_click_form`,
Removal tracker > **One-click opt-out**. Needs the browser edition (shipped in the one-folder release).

## What one click does
For the four reviewed prefill procedures (Epsilon DMS, People Data Labs sale/sharing opt-out, PeopleConnect
suppression, AtData opt-out) the owner selects their own profile and the procedure and approves one dialog that names
the site, the email (and, for PDL only, the legal name if the form has a single full-name field) and says it will be
submitted. Then the app:

1. Opens the reviewed form URL in a visible Edge window and refuses redirects or a different page.
2. Fills the email (and optional PDL name) with the existing supervised prefill checks: one visible email field,
   empty, editable, in a same-site HTTPS POST form without overrides.
3. Stops and hands the open browser to the owner, without clicking, if any of these is true:
   - a CAPTCHA or challenge is on the page (reCAPTCHA, hCaptcha, Cloudflare Turnstile, Arkose, any `data-sitekey`),
     or a password or one-time-code field;
   - the form is not valid yet (required checkboxes, state/territory selects, acknowledgements or other fields the
     owner must choose: the app never ticks or chooses them);
   - the form does not have exactly one visible submit control inside it;
   - the page, form target or profile changed, or Pause external actions was turned on.
4. Otherwise clicks the single submit control once, waits for the result and checks again. A challenge after the
   click is handed over and **not** recorded. Recording requires one successful main-page POST to the checked form action, no redirect,
   no remaining email field, and an explicit receipt or email verification prompt without failure wording.
   Timeouts, blank pages, ambiguous messages and JavaScript-only responses require owner review.
   Check the page and email before retrying because a request may have reached the broker.
   On a clear receipt the app records submission in the Removal tracker and says
   whether the site asked to check email (email confirmation stays with the owner, or Phase 2 inbox handling when a
   reviewed confirmation route exists).

Duplicate guard: one-click only runs while the tracked procedure is `not_started` or `recurrence`, so it never
resubmits by itself. That is also the cap: at most one submission per broker until the tracker says otherwise.

## What it never does
No CAPTCHA interaction, no login, no identity, selfie, SMS or phone-code step, no file upload, no ticking of consent
boxes, no second submission. A submission is not proof of a matching record or of removal.

## Limits
- Real broker pages were not available to this build's CI. Whether a given site submits cleanly or hands over is
  only known when the owner tries it; sites that use a CAPTCHA (likely for several of these) will always hand over.
- Detection is selector-based and conservative. An unusual challenge widget that the selectors miss would still be
  stopped by the post-click check, but the click would already have happened.

## Tests
`tests/test_one_click_forms.py` (fake page: outcomes, no click on hand-over, pause, recording and duplicate guard) and
`tests_browser/test_one_click_forms.py` (real Chromium in the PostgreSQL lab workflow against local fixture pages via
request interception, with DNS and proxy blocked so nothing reaches the real sites: clean submit, check-email page,
three challenge types, required checkbox and select, ambiguous buttons, challenge after click, pause).
Run locally: `PG_TEST_NO_SANDBOX=1 PG_TEST_CHROMIUM=/path/to/chrome xvfb-run -a python -m unittest tests_browser.test_one_click_forms`
(`PG_TEST_NO_SANDBOX` only for root-only containers).
