# Do today's work, pop-ups and the monthly report

Added December 24, 2026. Code: `today.py`, `popups.py`, `monthly_summary.ready`; tests: `tests/test_today.py`.

## Do today's work
Home's main button when nothing else is urgent (also beside it, and in Ctrl+K). One bar shows removed (pages you saw gone),
sent and waiting, needs you, and not sent yet. Under it are today's jobs in order: look for pages, check replies (only when
inbox handling is on), read replies, send or approve emails, fill in forms, check back. Each button opens the screen that
already does that job, so approvals, questions, limits and Pause are unchanged. Opening the window contacts nobody.

The bar counts pages and requests, so it is a guide, not a count of companies. "Removed" is your own observation, not proof.

## Windows pop-ups (off until ticked)
Daily run messages become Windows notifications, with counts only. The daily email run also says how many requests need you.
Pop-ups come from the scheduled runs, so none appear unless a run is turned on. Windows notification settings or Do Not
Disturb can hide them. If Windows refuses one, the small reminder window is shown instead.

## Monthly report (off until ticked)
Once a month, when this window opens or the daily email run works, last month's counts are saved to
`Documents\Centurion Reports` (your user folder if Documents is in OneDrive). Nothing is written when last month had no
activity, and an existing file is never overwritten. It is the same report as **Reports > Export monthly progress**.
