# Jurisdiction-specific request letters

Each self profile can choose which law its request letters cite. Desktop: **Profiles → select a profile → Letter law**. CLI:

    python -m privacy_guardian.outbound_cli laws
    python -m privacy_guardian.outbound_cli jurisdiction PROFILE_ID virginia
    python -m privacy_guardian.outbound_cli jurisdiction PROFILE_ID generic

The choice is stored as a key in `delivery.db` (`letter_jurisdiction` table: profile ID, key, timestamp). It holds no name, address or letter text. Without a choice, letters keep the original generic wording.

| Key | Letter cites | Reply period asked | Where the user can complain |
|---|---|---|---|
| california | Cal. Civ. Code 1798.105, 1798.120, 1798.130 | 45 days | California Privacy Protection Agency |
| colorado | C.R.S. 6-1-1306(1)(d), (1)(a) | 45 days | Colorado Attorney General |
| connecticut | Conn. Gen. Stat. 42-518(a)(3), (a)(5) | 45 days | Connecticut Attorney General |
| oregon | ORS 646A.574(1)(c), (1)(d) | 45 days | Oregon Department of Justice |
| texas | Tex. Bus. & Com. Code 541.051(b)(3), (b)(5) | 45 days | Texas Attorney General |
| virginia | Va. Code 59.1-577(A)(3), (A)(5) | 45 days | Virginia Attorney General |
| us_other | the state's privacy law where it applies, plus the company's policy | 45 days | the state attorney general |
| eu | GDPR Articles 17(1), 21(2)-(3), 19, 12(3) | one month | the national data protection authority |
| uk | UK GDPR Articles 17(1), 21(2)-(3), 19 | one month | ICO |
| canada | PIPEDA Schedule 1 Principles 4.3.8, 4.5.3 | 30 days | Office of the Privacy Commissioner of Canada |

## Safety
- **Not legal advice.** A law reaches a company only where it actually applies to that company. Every letter still relies on the company's own policy too.
- **Review date.** The wording was reviewed on 2026-12-17 against official statute and regulator pages (listed in `privacy_guardian/laws.py`). After 180 days (2027-06-15), building a letter with a jurisdiction is refused until someone re-reviews the wording and updates `REVIEWED`. This works like the 90-day procedure revalidation.
- **Regulator routes stay with the user.** The complaint route is shown to the user and never put in the letter. Nothing in the tool contacts a regulator.
- **No extra disclosure.** The letter discloses only what it disclosed before: name and the selected email.
- **Changes are caught before sending.** Changing the choice while a send is waiting for approval is rejected, because the approval recheck rebuilds the letter.
- **Backups.** `migration_inventory` accepts delivery ledgers with or without the new table, so backups made before this change still validate. It rejects unknown keys.

Idea source: the jurisdiction approach in gary23w/f-ck_data_brokers (MIT). No text or code was copied. The wording and citations were written and checked independently.
