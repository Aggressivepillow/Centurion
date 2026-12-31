# Fill it in for me

Added December 31, 2026. Code: `privacy_guardian/form_fill.py`; tests: `tests/test_form_fill.py` and `tests_browser/test_form_fill.py`.
Open **Do these one by one** from [Next steps](next-steps.md). The button shows only for the forms below and needs the browser edition,
which the one-folder release includes.

1. Centurion lists the site and the exact details it would enter. Nothing opens until you say yes.
2. It opens the reviewed form in a temporary Edge window and fills in those boxes. The site may see them before you send the form.
3. You check them, choose anything else it asks, do any human check and send the form. Then click OK, which closes that window.
4. Click **I sent it** only if the site accepted it. Filling a form records nothing.

It never clicks, ticks, uploads, solves a human check or sends. A page that asks for a password or code gets nothing. Pause external
actions stops it.

## Forms

| Boxes filled | Sites |
|---|---|
| Name, email, address, phone | Data Axle, Aged Solar Leads, Statara, Xcelerated |
| Name, email, address | Dataline, Innovative Database Solutions, LeadPost, IDM, Webbula, SimioCloud, NFocus, OnPoint Data Strategy, USRecords, USWarrants |
| Name, city, state, ZIP | QuickPublicRecords, SearchPublicRecords, Public Info Services, Public Data Check, KidsLiveSafe |
| Name, street, city, state | Tracerfy |

## How a box is recognised

By its own label on the page at that moment, using exact wordings only. No position or selector is stored, so an outdated map cannot put
a detail in the wrong box. The page must have one form with every expected box exactly once, all empty, sending by HTTPS POST to the same site.
A label that disagrees with the page's autofill hint, a hidden trap box or a missing state choice stops it before anything is entered.
Each box is read again just before it is filled.

All 20 were matched on the live sites on December 31, 2026. The pages were only read: no detail was typed and nothing was sent, so how
each site reacts to a filled form is untested.

## Checked and left out

- **Turned the check away:** ThatsThem, Absolute People Search, MyLife, CallerSmart, CourtRec, PropertyRec, CheckPeople. FastBackgroundCheck could not be opened
  from the machine that ran the check.
- **Sent by page script, so the address it goes to cannot be checked:** People Data Labs, GladIKnow, Sync.ME, Speedeon, Audience Acuity.
- **Sent to another company's address:** Postie.
- **Boxes unclear, repeated or shown after a choice:** Focus USA, AGR Marketing, Giant Partners, Homeowners Marketing Services,
  Enformion, PeopleSearcher.

The People Data Labs result also means the older email prefill and One-click opt-out refuse that form as it is today.

To add a form, run `find` on its live page, read only, then add it to `READY` and to the table above. The *arrests.org* request portals
resemble the USRecords one but have not been checked.
