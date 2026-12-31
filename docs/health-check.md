# Health check

Maintenance → Health check refreshes every minute while open. It flags recent failed runs, missing or old status, overdue manual and email requests, and stale procedure dates. Status files cannot establish Windows task registration. Use the automation dashboard to investigate.

The [weekly route workflow](https://github.com/Aggressivepillow/Centurion/actions/workflows/route-check.yml) checks public pages independently. Pages that are gone or lead to another site are also named in the run's log as `Needs review`. Extract route-check.json from the official-route-check artifact and choose Load weekly route report. Only exact current catalog matches are used. The snapshot stays in memory and never changes a procedure or grants permission. Check its date in Actions. Blocked and inconclusive responses do not prove a link is broken.
