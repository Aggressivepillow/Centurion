# File a complaint

Added January 2, 2027. Code: `privacy_guardian/complaint.py`; tests: `tests/test_complaint.py`. Open it from [Check back](check-back.md) with
**File a complaint**.

When a company ignores or refuses a request, Centurion writes up what happened and opens the regulator's page. You file it yourself.
Centurion never contacts a regulator.

The button turns on for a request when one of these is true:

- **No final answer in time.** 45 days have passed, or the time in the state law you chose for letters.
- **They said no.** You or the inbox sorter recorded their reply as a refusal.
- **They said it was done, but it is not.** You looked at the page after their answer and were still on it.

It stays off when the email bounced, a reply is waiting for you to read, sending is unclear, or you saw the page gone.

1. Read the text. It lists only dated steps Centurion recorded and what you said you saw. Change anything that is not exactly right.
2. Click **Copy text**, then **Open their page**, and paste it into their form.
3. Click **I filed it** once their site accepts it. Check back then shows the date.

The page comes from `laws.py`: the regulator for the law under **Letter law**, or the state attorney general finder when none is chosen. Without a
specific state law, the text asks them to look at it as an unfair or deceptive practice instead of citing one. **Report to the FTC** opens
reportfraud.ftc.gov. The FTC uses reports to find patterns and does not settle single cases.

Your name and email are left out because the form asks for them. The address of a saved page is included. The copy stays out of Windows
clipboard history and is cleared when the window closes. This is not legal advice.

**What is stored.** `complaints_filed` in `delivery.db`: the request id and the date you said you filed. Not the text.

Tests use fictional people and no network. No complaint has been filed with it.
