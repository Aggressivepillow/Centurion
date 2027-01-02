# Automate everything

Added January 1, 2027 at the owner's request to automate as much as possible. Code: `hands_off.py`, `standing.py`, `auto_forms.py`,
`auto_followup.py`, and parts of `search_flow.py`, `form_fill.py` and `by_hand.py`; tests: `tests/test_hands_off.py`, `tests_browser/test_form_fill.py`. Everything here is off until the owner turns it on.

## One button for the daily jobs
Open **Home > More tools > Automate everything**, Autopilot, **Do today's work** or Ctrl+K. It lists what runs by itself as On or Off,
with **Turn off** or **Turn on** beside each step. **Options** sets how many, on which days and who to leave alone: see [Options](options.md).
That includes [opening confirmation links](inbox-automation.md#confirmation-links).
**Turn on everything** shows one agreement, then:

- sets Autopilot to Automatic (**Turn on** beside one step uses Assisted when that is enough), and turns on inbox handling, monthly re-checks, automatic follow-ups, first emails, form sending,
  key renewal and count-only Windows pop-ups;
- registers the email, inbox, re-check and form (3:15 PM) jobs with Windows in one window (`overwatch.ps1 -Action Schedule -Job Daily`). A time chosen
  earlier is kept. It does not set up discovery or backups, which need a search key or a folder first.

It stays unavailable until the profile and Gmail steps in [Setup checklist](auto-email-setup.md) are done and external
actions are running. It makes the daily access key itself from the vault that is already open, so the passphrase is not asked again. A key that
has ended is replaced and a working one is kept. The one agreement replaces the typed phrases `HANDLE INBOX` and `RECHECK MONTHLY` and the typed `REGISTER` on this route only.
**Stop everything** holds all scheduled jobs (Autopilot Manual) and withdraws every permission below. Emails approved one by one stay approved. **Pause external actions** still overrides all of it.

Someone who turned everything on before first emails, forms and key renewal were added must press it again: the new permissions stay off until then.

## First emails, forms and the access key
The owner asked for these on January 1, 2027. Each is a standing permission in `standing-<kind>.json`, authenticated with a key derived from
the vault key, so an edited or copied file counts as off.

- **First emails.** The daily email run approves and sends the initial request by itself, only to companies on the
  [automatic list](auto-send.md) where the owner saved a page as theirs. The usual checks and the shared limit (3 a day unless changed in [Options](options.md)) apply, after the
  owner's own approvals. Approvals it did not use are removed at the end of the run.
- **Forms.** The form run opens up to 5 [checked forms](form-fill.md) a day in a visible Edge window, only for saved pages, and sends each
  once. It stops **before entering anything** at a human check (also an invisible one), a sign-in, a legal statement, or any question without a
  reviewed answer. The attempt is saved before the click, so a crash or an unclear answer is never followed by a second request; Next
  steps then says to look for an email first. Such a form is left out of **Fill in N**, and **Fill it in for me** fills it but leaves sending to the owner. It counts as sent only when
  the site says so, and a sentence such as "once your request has been received" does not count. A form that does not open waits behind the others and goes to the owner after three days. With the permission on, **Fill it in for me** and
  **Fill in N** also send such forms, and wait for the owner at the others.
- **Access key.** In its last 15 days the daily email run extends the existing key by 30 days. The daily run never creates one: after it was revoked or
  has ended, **Turn on everything** or the checklist makes a new one. While this is on, programs in the owner's Windows account can keep reading the vault, which the agreement says.

Form attempts are kept in a new table of the delivery file. Builds from before this one refuse a backup that contains it.

## When a daily run stops working
A run that has failed for a second day shows one pop-up for all jobs, then one a week, until it works again. A pause is not a failure. Emails and forms that could not be
prepared, opened or recorded are counted in the pop-up of that run. Autopilot and Activity also watch the email run when only standing permissions feed it.

## Automatic follow-ups
One status follow-up to a company that is late, without the owner reading that one first. This is a standing approval per route: the
fixed wording is shown in the agreement and the recipients are only the companies in `auto_send.DESTINATIONS`. The daily email run sends one when:

- the request is past its check-back date, has no answer waiting for review and has had no follow-up;
- no page there was seen gone, seen back again or found missing by a re-check;
- inbox handling is on and its last run, within 48 hours, read all new mail without errors. This stands in for the owner checking the
  mailbox first. An answer from an address Centurion cannot match to the request can still be missed, so a follow-up may cross with one;
- Autopilot is not Manual or Assisted.

Follow-ups share the daily email limit, after the owner's own approvals. The run writes its approval just before sending and removes what it did
not use, so Send all now never uses one. Check back shows "Centurion sends the follow-up by itself" for 7 days, then asks the owner.
The setting is `auto-followup.json`, authenticated with a key derived from the vault key. An edited or copied file counts as off.

## Approve emails on one page
**Next steps > Read all on one page** shows every exact email that is ready. **Approve all** works only after scrolling to the end, and grants the same single-use,
digest-pinned approvals as before. It covers only companies where a page was saved.

## Forms one after another
**Do these one by one > Fill in N, one after another** lists up to 10 checked forms and every detail each would get, and asks once. Each form then opens filled in.
With the forms permission on, Centurion sends the ones that ask nothing else. For the rest the owner checks it, does any human check and sends it.
A small window stays above the browser. When the site clearly says it accepted the form, Centurion records it and opens the next one without a click. Otherwise
the owner clicks **The site accepted it**, **Not yet, next one** or **Stop here**.
The rules in [form filling](form-fill.md) are unchanged.

## Still the owner's
Starting a search, saying which pages are theirs, human checks, ID requests, legal certifications, forms with other questions, and unclear replies. These follow AGENTS.md or
the sites' own rules.

Tests use fictional people, a fake mail server and a fake browser. No real first email, follow-up or form has been sent by this feature, and no real key has been renewed.
