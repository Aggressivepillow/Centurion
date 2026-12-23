# Speed and stability

Measured on December 23, 2026 on the owner's Windows PC with fictional data only: 1,000 saved pages, 500 tracked forms and
17 search reminders. No website or mailbox was contacted.

| Step | Before | After |
| --- | --- | --- |
| Load the program code at start | 0.42 s | 0.24 s |
| Profile report | 8.4 s | 1.5 s |
| Next steps | 2.2 s | 0.4 s |
| Custom URL removal | 2.2 s | 0.4 s |
| Batch review queue | 2.1 s | 0.2 s |
| Refresh plan | 2.1 s | under 0.2 s |
| Search for me | 1.2 s | 0.3 s |
| Guided review, automation dashboard | 1.1 s each | 0.2 s each |

With a few dozen saved pages these were already quick, so the difference shows as the list grows.

## What changed
- `local_storage.reading()` keeps one checked database connection per file while a window is being filled, instead of
  opening and checking the file again for every row. It holds no transaction, so other runs are not blocked.
- Requests are grouped by broker once per window, and the desktop no longer loads the web dashboard's library.
- `waiting.run()` does a slow internet step beside the window and shows **Please wait** if it takes more than a quarter
  of a second. This covers the password check, release check, page checks, reading replies, sending an approved email
  and **Send all now**. Closing the app is ignored until the step has finished, so the record of an email is always written.
  Approvals still happen first, on the window itself, and nothing is sent that was not approved.
- Signing in to Google or Microsoft has a **Cancel** button. A sign-in finished in the browser after Cancel is not saved.
- **Stop** in Send all now works while an email is being sent. That email finishes, and the rest stay approved.
- "Not completed" says what to do for known causes, such as no connected mailbox or no internet connection.
- An unexpected error shows a short code such as `KeyError at desktop.py:120`. The error's own text is left out because
  it may hold personal details. Before this, the installed app showed nothing.
- If the reminder check fails, Home says so and tries again after a minute.
- If a records file is damaged or in use at start, Centurion names it and leaves it untouched.

## Rules for new code
- Decorate a function that reads many rows with `@reading()`. Never call the internet inside it.
- `waiting.run` pauses Python's automatic cleanup while a step runs, because that cleanup must not touch closed windows from the worker.
- Wrap new internet calls that start from a button in `waiting.run`. The step must not touch the window; use
  `waiting.on_screen` when it has to ask something.

Windows that open a visible browser for a form still wait for that browser.
