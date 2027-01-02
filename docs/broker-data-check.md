# Broker data check, January 2, 2027

Every route in the catalog was checked again: 220 forms and 68 email addresses. Pages were only read. Nothing was typed, sent or emailed.
The app shows each result with the route, as "The page opened on", "The page was read on" or "Not confirmed on".
Code: `check_note`, `NOT_OPENED`, `FORM_UNSEEN` and `EMAIL_NOTES` in `privacy_guardian/expanded_routes.py`.

## How

- Each form page was opened in a browser, and its boxes were compared with what Centurion says the form asks for.
- Each of the 85 forms in Fill it in for me was matched again with the app's own `form_fill.find`. All 85 still match, and the same 16 can be sent
  without the owner.
- Each email address was looked up on the company's own page, and compared with the one the company gave
  [California's 2026 registry](https://cppa.ca.gov/data_broker_registry/).

A check does not move a route's review date, even for a corrected route, so every route still expires 90 days after its first review.

## Corrected

| Route | Was | Now |
|---|---|---|
| iSpot.tv email | privacy@ispot.tv | privacy+ispot@ispot.tv, which its policy gives for deletion and opt-out |
| Acxiom form | A portal page that its policy no longer links to and that stayed empty | https://www.acxiom.com/optout/ |
| The Org email | Not confirmed | Confirmed. It finds people by work email |
| TransUnion, LexisNexis, Versium | General notes | What the page says it needs and how long it takes |
| Enformion, hireEZ, Wiland, Datasys, Alliant | No mention of the link or choice that leads to the form | Named |
| Coresignal, AroundDeal, Melissa, HealthWise Data | Missing something the form asks for | LinkedIn address, company and country, or an emailed code |

## Emails that may not be enough

Centurion's letter gives a name and one email address, and city and state for people-search sites. Some companies ask for more, so the app now
says so beside each one. None of the companies that need an advertising ID is on the automatic list. On that list:

- **Aidentified** also asks for phone number, state, job title and company.
- **VentiveIQ** also asks for a mailing address.
- **US Marketing Group** may ask for ID or three details it already holds.
- **Enigma** asks you to write from the address it holds.

## Not confirmed on that day

- **The site refused the check:** Seamless, People Data Labs (opt-out form), Information.com, Accurate Append, SignalHire, IDCrawl, MyLife, CheckPeople,
  RocketReach, Lead411, PeopleWin, LocateFamily, Absolute People Search, CourtRec, PropertyRec, PropertyRecord, PublicRecords.info,
  TargetSmart, Retention.com, ThatsThem, Spokeo, Free People Directory, Wyty, CallerSmart, 4LegalLeads, Radaris, UNPAN, ThisNation, UnMask,
  TruePeopleSearch.net, Veripages, Truecaller, and the BeenVerified email page.
- **Opened empty or kept redirecting:** Getcontact, Lusha, Real Intent, PublicRecords.us,
  PropertyRecs, Searchbug.
- **Never confirmed since December 22 and 23, 2026:** the routes in `UNCONFIRMED`, such as FreePeopleSearch, FastPeopleSearch and Whitepages.

For BeenVerified the registry gives the same address. PeopleLooker and Ownerly are registered under BeenVerified; their own pages give theirs.

A refused check does not mean the page is gone: many sites turn away automated visits. Open the page in a normal browser to see.

On another 41 forms the page opened but the form itself did not show, because it is behind a link, a choice or another company's script. The app says to check
what those ask for.
The research leads in `research_handoff.py` stay marked as not confirmed.

## Radaris

A New Jersey court moved radaris.com and related domains to Atlas Data Privacy in August 2026
([KrebsOnSecurity](https://krebsonsecurity.com/2026/09/data-broker-radaris-loses-domains-in-privacy-fight/)). One later
[guide](https://delistmydata.com/learn/radaris-domain-seized-daniels-law) says radaris.com and its opt-out form were back from late November, which fits
the form being read here on December 31. On January 2 the site answered but turned the check away. The route stays, with a note. radaris.net is
[reported](https://www.pk-sharma.com/briefing/radaris-domain-seizure-daniels-law-radaris-net-still-live) as not part of the order.
