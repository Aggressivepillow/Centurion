# Records and breaches

**Records and breaches** guides lookups that Centurion cannot do for you: official records, known data breaches, alerts and a few
free search tools. It is on Home, Privacy services and Jump to (Ctrl+K).

Select a check, read what to do, open the page and search there yourself. Then click **Nothing new** or **Found something**.
Centurion saves only that answer and the date in the encrypted exposure vault. It reminds you after 30 days, or after 7 days when
something needs follow-up. A check marked **Follow up** repeats what to do next when you select it.

| Check | Opens | Cost |
|---|---|---|
| Google Results about you | Google | Free, Google account |
| Google Alerts for your name | Google | Free, Google account |
| Email in known data breaches | Have I Been Pwned | Free |
| State and county court records | usa.gov courts, or Pennsylvania's court search for a Pennsylvania address | Varies by state |
| Federal court and bankruptcy records | uscourts.gov PACER page | Account needed, can charge |
| Property and deed records | usa.gov local governments | Varies by county |
| Voter registration | usa.gov, or Pennsylvania's voter status page | Free |
| Accounts using your usernames | WhatsMyName | Free |
| Copies of your photos | Google Lens, TinEye, Yandex Images | Free |
| Old copies of removed pages | Wayback Machine | Free |
| A website or domain you own | crt.sh, Shodan, Censys | Free, some need an account |

- Only these fixed addresses are opened, with no profile data in them. What you type there goes to that site.
- Centurion does not search, read the pages or see results. The one exception is **Check inside Centurion** for email breaches,
  which is off until you turn it on and sends the address to an outside service. See [email breach check](breach-assistance.md#email-breach-check-inside-centurion). **Nothing new** is your own answer, not proof.
- Official records usually cannot be deleted with an opt-out. Leaked data cannot be recalled.
- Pause external actions blocks opening pages. Recording an answer still works.
- To add a state's direct court or voter page, use its official site only and add it to `STATE_LINKS` in `records_check.py`.

[Photo check](photo-check.md) finds and removes hidden details in a photo before you share it.

## Tools left out

Reviewed December 22, 2026 from the owner's list:

- **Holehe** tests addresses against other sites' sign-up and password-reset pages. That probes accounts and can break site terms.
- **theHarvester, Recon-ng, Amass, Subfinder and Maltego** map companies and servers, not pages about a person.
- **archive.today** covers the same need as the Wayback Machine check.

Addresses were opened on December 22, 2026, except Google Results about you, Google Alerts, Have I Been Pwned alerts and the Wayback
Machine, which were not opened. TinEye showed its browser check. Tests use a fictional profile and a mocked browser.
