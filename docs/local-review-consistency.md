# Local review consistency

The profile dashboard now generates its priority rules after collecting all profile-scoped counts. Due email reviews and discovery broker identity conflicts receive explicit local work priorities. These may overlap with other tracked categories; counts and heuristic points must not be summed into a calibrated risk score or interpreted as confirmed exposures or verified deletions. Adult subject local-only reporting remains unchanged.

The removal workbench now compares a broker-form case's current profile, service, state and next-review timestamp against the list projection. If those values differ during refresh, it refuses to produce a stale mixed row; the user can refresh again. This does not make all independent stores a single atomic snapshot, nor guarantee another process will not change a record after projection. Existing attestation and authorization gates remain required at action time.

Tests cover cross-profile isolation, overdue email priority, changed broker mapping and stale case projections. No network activity, submissions, data migration or new dependencies. Previous enrollment consistency commit 675994c passed application 49480607705, desktop 49480607770 and browser 49480607673. New changes pending CI. Microsoft runtime redistribution authorization remains separate.
