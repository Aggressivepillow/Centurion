# Automate everything

Added January 1, 2027 at the owner's request to automate as much as possible. Code: `hands_off.py`, `auto_followup.py`, and parts of
`search_flow.py` and `by_hand.py`; tests: `tests/test_hands_off.py`. Everything here is off until the owner turns it on.

## One button for the daily jobs
Open **Home > More tools > Automate everything**, Autopilot, **Do today's work** or Ctrl+K. It lists what runs by itself as On or Off.
**Turn on everything** shows one agreement, then:

- sets Autopilot to Automatic, and turns on inbox handling, monthly re-checks, automatic follow-ups and count-only Windows pop-ups;
- registers the email, inbox and re-check jobs with Windows in one window (`overwatch.ps1 -Action Schedule -Job Daily`). A time chosen
  earlier is kept. It does not set up discovery or backups, which need a search key or a folder first.

It stays unavailable until the profile, Gmail and daily access key steps in [Setup checklist](auto-email-setup.md) are done and external
actions are running. The one agreement replaces the typed phrases `HANDLE INBOX` and `RECHECK MONTHLY` and the typed `REGISTER` on this route only.
**Stop everything** holds all scheduled jobs (Autopilot Manual). Emails already approved stay approved. **Pause external actions** still overrides all of it.

## Automatic follow-ups
One status follow-up to a company that is late, without the owner reading that one first. This is a standing approval per route: the
fixed wording is shown in the agreement and the recipients are only the companies in `auto_send.DESTINATIONS`. The daily email run sends one when:

- the request is past its check-back date, has no answer waiting for review and has had no follow-up;
- no page there was seen gone, seen back again or found missing by a re-check;
- inbox handling is on and its last run, within 48 hours, read all new mail without errors. This stands in for the owner checking the
  mailbox first. An answer from an address Centurion cannot match to the request can still be missed, so a follow-up may cross with one;
- Autopilot is not Manual or Assisted.

Follow-ups share the limit of 3 emails a day, after the owner's own approvals. The run writes its approval just before sending and removes what it did
not use, so Send all now never uses one. Check back shows "Centurion sends the follow-up by itself" for 7 days, then asks the owner.
The setting is `auto-followup.json`, authenticated with a key derived from the vault key. An edited or copied file counts as off.

## Approve emails on one page
**Next steps > Read all on one page** shows every exact email that is ready. **Approve all** works only after scrolling to the end, and grants the same single-use,
digest-pinned approvals as before. It covers only companies where a page was saved.

## Forms one after another
**Do these one by one > Fill in N, one after another** lists up to 10 checked forms and every detail each would get, and asks once. Each form then opens filled in.
The owner checks it, does any human check and sends it, then answers one question: Yes records it and opens the next, No leaves it, Cancel stops.
The rules in [form filling](form-fill.md) are unchanged.

## Still the owner's
Starting a search and saying which pages are theirs, approving each first email, human checks, ID requests, sending forms, unclear replies, and renewing the access
key every 30 days. These follow AGENTS.md or the sites' own rules.

Tests use fictional people, a fake mail server and a fake browser. No real follow-up or form has been sent by this feature.
