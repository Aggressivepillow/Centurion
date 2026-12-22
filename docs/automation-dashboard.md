# Automation dashboard (roadmap Phase 5)

Added December 19, 2026 under the owner's "Build all 5 phases" decision (docs/ROADMAP.md). Code:
`privacy_guardian/automation_dashboard.py`; UI: **Automation dashboard** button in Removal plan and in Reports; tests:
`tests/test_automation_dashboard.py` (including a Tk test under xvfb). Read-only: it changes nothing.

**Automatic email setup** at the bottom opens the [setup checklist](auto-email-setup.md).

One window with three lists:

1. **What ran.** For each automatic job (automatic email requests, inbox handling, monthly re-checks, scheduled
   discovery, scheduled backup): whether it is turned on, when it last ran (UTC) and what it did, from the job's own
   count-only status file. Automatic email requests count as on only with an authenticated, unexpired pending approval. A job that is on but has not run for 3 days is marked late.
2. **Waiting on you.** In order: external actions paused; local review key missing, not working or expiring within
   7 days (scheduled jobs need it; it lasts 30 days); Gmail not connected while email or inbox jobs are on; late
   jobs; unreviewed inbox replies for active self profiles; eligible listings with a return hint still awaiting a conclusive observation; email
   requests in manual review, uncertain delivery or recurrence; form requests in manual review or recurrence.
   Each row says where in the app to act.
3. **Due in the next 14 days.** Form tracker follow-ups, email request reviews and listing reviews, soonest first,
   with overdue ones marked.

No privacy score, deletion percentage or "protected" badge. A submission or a broker saying "done" is not proof of
removal, and anything not tracked stays unknown. Dark theme only (owner decision). The dashboard reads the Phase 2 and
Phase 4 tables only if they exist, so it works whichever phases are installed or turned on.

`service_credentials.status()` was added so the dashboard can warn before the local review key expires.
