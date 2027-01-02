# Monthly re-checks (roadmap Phase 4, opt-in, off by default)

[Options](options.md) can change how often pages are checked and which companies are left alone. Below are the usual settings.

Added December 19, 2026 under the owner's "Build all 5 phases" decision (docs/ROADMAP.md). Code:
`privacy_guardian/recheck.py`; tests: `tests/test_recheck.py`; UI: Removal plan > **Monthly re-checks**.

## What it does
A daily scheduled run (`PrivacyGuardian-Recheck`, default 12:15) finds every recorded listing (Exposure review) of an
active self profile whose broker has a mapped reviewed route and where a request was made:
- email route: the request for that listing was accepted, acknowledged or claimed complete;
- form route: the mapped form is tracked as submitted, acknowledged or claimed complete.

For separately approved [URL verification](removal-evidence.md), the same task and limits apply to corroborated pages on reviewed planning routes. It checks GET status starting at the next eligible run, then monthly, with one additional check at least 24 hours after a first missing result.

By default each listing is checked once every 30 days (counted from the request, then from the last check), at most 10 per run,
5 seconds apart, using the existing one-shot HEAD probe (`listing_probe`): the exact recorded URL on the broker's own
domain, no redirects, no page body, no retries. The result is stored as a hint:

| HTTP status | Hint |
|---|---|
| 404 or 410 | Page missing (404 or 410) |
| 2xx | May be back: check it |
| 401, 403 or 429 | Site blocks checks: look yourself |
| anything else, or no answer | Could not tell |

A site that answers 401, 403 or 429 is refusing automatic checks. None of its pages is asked again, by the daily run or by the
buttons in Verify original listing. Look at them yourself in [Check back](check-back.md).

## What it does not do
It never records presence or absence in the exposure ledger and never reopens a request by itself: a status code is not
proof (many sites answer 200 for a "not found" page, or block automated requests). When a listing may be back the owner
gets a count-only notification, opens the listing from the dialog, and clicks **It's back** only after seeing themself
on the page. That records the owner's observation (`present`, which becomes `observed_recurrence` after an earlier
absence) and, if the request was claimed complete, moves it to `recurrence`: the form tracker via `record_recurrence`,
or the email ledger via the attested `recurrence` review. From there the Phase 3 one-click form can submit again, or the
existing supervised email renewal (docs/recurrence-renewal.md) can send one repeat request.

The dashboard and monthly list use the same active requests. A newer observation of presence or
explicit absence clears the return alert. Inconclusive observations leave it open. The original
check stays in the history, and a later check can raise a new alert.

## Turning it on and off
**Turn on** needs the typed phrase `RECHECK MONTHLY`, then offers to register the daily task
(`overwatch.ps1 -Action Schedule -Job Recheck`, typed `REGISTER`). **Turn off** removes the setting and offers to remove
the task. Pause external actions stops it. The setting is authenticated with a key derived from the vault key.
Unattended runs need the optional local review key, which itself expires after 30 days and must be renewed in
Maintenance (this applies to every scheduled job).

## What is stored
`listing_rechecks` in `delivery.db` (optional table): exposure id, time, hint and HTTP status. No URLs, names or page
content. `recheck-status.json` and the notification hold counts only.

## When a site does not answer
A check that gets no answer, or a 500, 502, 503 or 504, is not a result. It is repeated the next day, at most three times in a row, and then again after 30 days.
