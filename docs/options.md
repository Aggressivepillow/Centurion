# Options

Added January 2, 2027 at the owner's request for more flexibility. Code: `options.py` and the steps in `hands_off.py`; tests: `tests/test_options.py`.

Nobody has to open this. Without any choice, every run works as before. Open it from **Home > More tools > Options**,
**Automate everything > Options** or Autopilot > Mode & setup.

| Choice | Usual | Other values |
|---|---|---|
| Emails a day | 3 | 1, 2, 5, 10 |
| Opt-out forms a day | 5 | 1, 2, 3, 10 |
| Send on | every day | any days of the week, by this PC's clock |
| Start at | 10:15, 11:15, 12:15, 15:15 | hourly from 6:15 to 21:15, then the other runs 30 minutes apart |
| Follow up with a late company | as soon as it is late | 1 week, 2 weeks or a month later |
| Check removed pages again | every month | every 2 weeks, 2 months or 3 months |
| Leave these forms to me | none | forms that need a phone number, or a street address |
| Companies to leave alone | none | any company Centurion can search or ask |

## Rules
- An option paces or limits what was already allowed. It never turns anything on, and every other guard still applies: pause, mode,
  approvals, one request per company and the daily limits.
- Raising the number of emails or forms asks for confirmation.
- On other days the email run still renews the access key, and answers are still read. **Send all now** and anything the owner sends by hand ignore the days.
- A company left alone gets no search, email, follow-up, form or page check by itself. Next steps shows **You leave it alone**. An email already
  approved for it is dropped. One request can cover several sites, so leaving one of them alone stops the whole request. Answers
  to earlier requests are still read, and the owner can still open its form or email it by hand.
- The form run opens no new form after 8 minutes, because Windows ends the job after 14. The rest wait for the next day.
- **Start at** changes only the runs Windows already has. A run that was disabled there stays disabled.

## One step at a time
**Automate everything** has **Turn on** beside each step that is off. It shows only what that step does, registers only the Windows job it needs,
and also turns on reading answers when the step cannot work without it. If this changes the Autopilot mode, other permissions that the
old mode was holding are withdrawn, so nothing else starts unnoticed.

## Storage
The choices are encrypted in the vault's own settings table, so they are in every backup and another program cannot quietly change them.
Older builds ignore them and use the usual settings. If they cannot be read, the email, form and page-check runs stop until Options is saved again.

Tested with fictional people and a fake scheduler. The Windows part is tested in `windows-release.yml`. No real email or form was sent.
