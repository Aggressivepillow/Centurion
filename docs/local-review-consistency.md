# Local review consistency

The profile dashboard now generates its priority rules after collecting all profile-scoped counts. Due email reviews and discovery broker identity conflicts receive explicit local work priorities. These may overlap with other tracked categories; counts and heuristic points must not be summed into a calibrated risk score or interpreted as confirmed exposures or verified deletions. Adult subject local-only reporting remains unchanged.

The removal workbench now compares a broker-form case's current profile, service, state and next-review timestamp against the list projection. If those values differ during refresh, it refuses to produce a stale mixed row; the user can refresh again. This does not make all independent stores a single atomic snapshot, nor guarantee another process will not change a record after projection. Existing attestation and authorization gates remain required at action time.

Tests cover cross-profile isolation, overdue email priority, changed broker mapping and stale case projections. No network activity, submissions, data migration or new dependencies. Previous enrollment consistency commit 675994c passed application 49480607705, desktop 49480607770 and browser 49480607673. New changes pending CI. Microsoft runtime redistribution authorization remains separate.

## Transaction-bound reminder removal and review feedback

Previous commit 34ed1fd passed application 49481449161, desktop 49481448741 and browser 49481448546. Scoped watchlist deletion now binds the exact confirmed encrypted payload and profile ID under BEGIN IMMEDIATE, refusing changed, missing, cross-profile or revoked records. Existing explicitly confirmed unscoped local cleanup remains available for revoked records. This does not make separate identity and exposure databases atomic. Due review workbench clears stale selections on refresh/error, separates persisted outcomes from post-commit refresh failures, and asks users to inspect saved state if a write cannot be confirmed. No external activity, deletion claims, dependency changes or CRT promotion. New tests pending CI.
