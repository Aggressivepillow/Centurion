# Sort a reply

Added December 22, 2026. Code: `privacy_guardian/reply_sort.py` and `_replies` in `search_flow.py`; tests: `tests/test_reply_sort.py`.

Companies often answer a removal email with another step. Open **Next steps**, click **Sort a reply** and paste the email. No mailbox
access is needed. Centurion suggests the company and what the reply says. You check both, change them if needed and save.

|The reply says|Where the company goes|Tracker state|
|---|---|---|
|Use our form or website|Do these yourself, with the opt-out page Centurion already knew|`manual_review`|
|Confirm by link or code|Do these yourself, to confirm in your mailbox|`manual_review`|
|Send more information|Do these yourself, to answer in your mailbox|`manual_review`|
|They said no, or something else|Do these yourself, to read|`manual_review`|
|No record found|Shown as No record found. With a saved page on that site it goes to Do these yourself|`completion_claimed` or `manual_review`|
|Done, removed or opted out|Shown as Site says done|`completion_claimed`|
|Received, still working on it|Stays on waiting|`acknowledged`|

If you saved a page there and its form is already on the list, that row stays and no second one is added.

Finishing a step by hand sets `acknowledged` with a check-back date in two weeks. If the company wanted its form used and you are not on
its site, click **Not listed there**. A company with a sorted reply is listed even when no page was saved for it.

**Mailbox users.** Inspect reply in Mailbox authorization has **Sort into Next steps**, which opens the same window with the text filled
in. [Automatic inbox handling](inbox-automation.md) records the same kind of note when it already records a request for information or a refusal.
It does not record any new category by itself.

**Safety.** Reply text is untrusted and can be forged. It is read in memory and never saved. Its links are never opened or shown as
buttons, and nothing is sent. The optional `reply_notes` table in `delivery.db` holds the request id, a fixed code and the time of the
request it belongs to. Any later change to the request makes the note out of date and it is ignored.

**When it is not sure.** Centurion judges each sentence alone and leaves the meaning blank when a reply is unclear or points two ways,
for example "Your data has been deleted. Please use our form to opt out of our other brands." It lists what the reply mentions and you
choose. If a company cannot find you and also asks for something, the ask wins. That keeps the company on your list instead of closing it.

**How the wording was checked (December 23, 2026).** The rules were written from publicly posted reply wording: privacy request system
templates (Ethyca, Osano, Captain Compliance) and the reply samples in the open-source projects f-ck_data_brokers, brokerbane, eraser and
delistd. None of their text or code is included here. The tests use rewritten replies with made-up details. Against 460 of those samples
the earlier version was right on 209 and wrong on 72. This one is right on 316, wrong on 11 and leaves the other 133 without a
suggestion. The rules were tuned on those samples, so expect less on new wording. On 33 other samples it was right on 19 before any
tuning, about the same as the earlier version (16), and on 23 afterwards.

**Limits.** The suggestion comes from common English wording and can be wrong. "No record" and "done" are the company's claims, not
proof. Only emails Centurion sent can be matched, so replies to emails you wrote yourself or to web forms are not covered. Tests use
made-up replies. No real reply or mailbox was read.
