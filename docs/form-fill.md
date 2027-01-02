# Fill it in for me

Added December 31, 2026 with 20 forms; 65 more added January 1, 2027. Code: `privacy_guardian/form_fill.py`; tests: `tests/test_form_fill.py` and `tests_browser/test_form_fill.py`.
Open **Do these one by one** from [Next steps](next-steps.md). The button shows only for the forms below and needs the browser edition,
which the one-folder release includes.

1. Centurion lists the site and the exact details it would enter. Nothing opens until you say yes.
2. It opens the reviewed form in a temporary Edge window and fills in those boxes. The site may see them before you send the form.
   Sites marked *pick first* keep their boxes hidden: pick **Remove My Information** there, and Centurion fills the boxes as soon as they show.
3. You check them, choose anything else it asks, do any human check and send the form.
4. When the site clearly says it accepted the form, Centurion records it and closes the page. If it does not notice, click **The site accepted it**
   in the small window, or **Not yet**. Filling a form records nothing. It only reads the page for this, and an unclear or error message never counts.

**Fill in N, one after another** does this for up to 10 forms after one yes. See [Automate everything](hands-off.md#forms-one-after-another).

On some sites it also gives a reviewed answer, by exact wording, to questions such as *for myself*, *delete my information* or *opt out of sale*
(`ANSWERS`). It never ticks a legal certification.

It presses the send button only when the owner allowed that in [Automate everything](hands-off.md#first-emails-forms-and-the-access-key).
Otherwise it never sends. It never uploads anything or solves a human check. A page that asks for a password or code gets nothing. Pause external
actions stops it.

## Forms

| Boxes filled | Sites |
|---|---|
| Name, email, address, phone | Data Axle, Aged Solar Leads, Statara, Xcelerated, EVS7 (telephonelists), BIGDBM |
| Name, email, address | Dataline, Innovative Database Solutions, LeadPost, IDM, Webbula, SimioCloud, NFocus, OnPoint Data Strategy, Deep Sync, USRecords, USWarrants, and the 35 state *arrests.org* sites other than Virginia |
| Name, email, city, state, ZIP (*pick first*) | BackgroundCheckers, CheckSecrets, MugshotLook, PeopleSearch123, PeopleSearcher, PeopleSearchUSA, PersonSearchers, PrivateRecords, PrivateReports, PublicSearcher, SealedRecords, SecretInfo, TruthRecord, WeInform |
| Name and address | L2 Data, VirginiaArrests (it asks for the email twice, so type that yourself) |
| Name, email, state | Rooftop Digital |
| Name, email | Heartbeat.ai, Swordfish, Wiza, Findem, AeroLeads, Homeowners Marketing Services (type the address yourself: one box holds all of it) |
| Email | AtData, ContactOut (it then emails you a link), StatSocial (pick your country and state yourself) |
| Name | M1 Data |
| Name, city, state, ZIP | QuickPublicRecords, SearchPublicRecords, Public Info Services, Public Data Check, KidsLiveSafe |
| Name, street, city, state | Tracerfy |

## How a box is recognised

By its own label on the page at that moment, using exact wordings only. No position or selector is stored, so an outdated map cannot put
a detail in the wrong box. The page must have one form with every expected box exactly once, all empty, sending by HTTPS POST to the same site.
A label that disagrees with the page's autofill hint, a hidden trap box or a missing state choice stops it before anything is entered.
Each box is read again just before it is filled.

The first 20 were matched on the live sites on December 31, 2026 and the other 65 on January 1, 2027. The pages were only read: no detail
was typed and nothing was sent, so how each site reacts to a filled form is untested. On the 14 *pick first* sites the check also picked
**Remove My Information** to show the boxes. Those forms require a birth date, which Centurion never enters.

EVS7's own state list is broken: two-word states appear as only "New", "North" and so on. For those states nothing is entered.

## Which can be sent without the owner

On January 1, 2027 the 61 forms that are not *pick first* were opened read only and put through the same check the form run uses. Nothing was typed or sent.

- **16 passed:** Aged Solar Leads, Rooftop Digital and 14 state *arrests.org* sites (Arkansas, Hawaii, Illinois, Louisiana, Montana, New Hampshire, New Mexico,
  Rhode Island, South Carolina, Tennessee, Washington, West Virginia, Wisconsin, Wyoming).
- **35 have a human check**, some of them invisible. The owner sends those.
- **10 ask something else**, such as a typed captcha, a sum or a legal certification.

Sites change, so the check runs again each time. The 10 added later that day were not part of this count.

On January 2, 2027 all 85 forms were matched again on the live sites and the same 16 passed. See [broker data check](broker-data-check.md).

## Checked and left out

- **Turned the check away:** ThatsThem, Absolute People Search, MyLife, CallerSmart, CourtRec, PropertyRec, CheckPeople,
  4LegalLeads, TargetSmart, Unmask, FreePeopleSearch.com, TruePeopleSearch.net, ZoomInfo, RocketReach, Information.com, Accurate Append, VeriPages,
  SignalHire, Wyty, Lead411, PeopleWin, AllPeople, Seamless, LocateFamily, Retention.com, Radaris, UNPAN, ThisNation, Spokeo, FreePeopleDirectory. FastBackgroundCheck could not be opened
  from the machine that ran the check.
- **Sent by page script, so the address it goes to cannot be checked:** People Data Labs, GladIKnow, Sync.ME, Speedeon, Audience Acuity, 5x5 Data,
  DealMachine, Milestone Marketing, Realeflow, WealthFeed, Decision Links, Address Clearing House, Datonics,
  Coresignal, Bookyourdata, Stirista, Attribits, Adttribution, AroundDeal, FinalScout, Muraena, Sprouts, Datafy, Direct Marketing Solutions.
- **Sent to another company's address, or the form is another company's:** Postie, Faraday, Data Partners, True Blue Analytics, Merkle, Resonate,
  Pipl, Everleads, US Data Corporation, Epsilon DMS.
- **Asks for an emailed code on the same page:** HealthWise Data. Leadspace has hidden boxes marked as codes, so it is refused too.
- **No form on the page when it was read:** Alliant, Claritas, i360, RRD, Tunnl, Deep Root, Giant Partners. Some load it from other companies the check could not reach.
- **Boxes unclear, repeated or shown after a choice:** Focus USA, Enformion, Moving Leads, UpLead, PhoneValidator,
  RelPro, Melissa, Porch Group Media, SocialCatfish, Wiland.
- **The send address cannot be read by the shared safety check:** AGR Marketing, BDEX.

The People Data Labs result also means the older email prefill and One-click opt-out refuse that form as it is today.

To add a form, run `find` on its live page, read only, then add it to `READY` and to the table above. Add it to `CHOICE` too if its boxes
show only after the owner picks something. InfoTracer, RecordsFinder and CourtCaseFinder
get the automatic email instead. Not checked: Searchbug, USA People Search, SearchPeopleFree, PeopleSearchNow,
Advanced Background Checks and Spy Dialer (they would not open), FastPeopleSearch and
USPhoneBook (this check may not open them), and portals that need an account, ID or phone code.
