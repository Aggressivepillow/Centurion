# Scheduled dependency audit

Dependency vulnerability audit runs on requirement changes, manual dispatch and Mondays at 08:37 UTC. Overlapping runs for the same ref are serialized; GitHub may delay or skip scheduled runs, and inactive public repositories may have scheduling disabled. The workflow resolves runtime, development, OAuth/build, browser and PostgreSQL dependency requirements in a clean Python 3.12 environment, records the resolved packages, runs pip check and strict pip-audit, and preserves JSON evidence for 14 days. The job summary reports the number of dependency records, advisory entries and skipped records; missing or incomplete evidence fails the summary step. A successful scan is not a guarantee of safety and is not a scan of the Windows executable, OS, native browser binaries or every possible dependency resolution. Weekly scheduling was chosen to balance newly published vulnerability detection with CI resource consumption. Each scheduled run is bounded by the existing ten-minute timeout. No paid vulnerability service is introduced.

## Cross-platform evidence upgrade

The audit now runs separate Linux and Windows jobs (including weekly and requirements-triggered scans), using isolated Python 3.12 environments and interpreter-derived package paths. Each retains its own pip list, freeze, SBOM and vulnerability report. The summary requires exact normalized package/version coverage of the installed inventory and fails on skipped records, missing evidence, mismatches or known advisories. This is additional CI usage, not a paid audit service. Results remain pending the first matrix run. The audit still does not cover the OS, native browser binaries, final executable contents, hash-locked dependency artifacts or publisher signing. Never infer Windows vulnerability coverage from Linux-only results.

The Windows audit now runs on Python 3.14.11 x64 with the matching reviewed hash baseline from candidate run 49448717504. Linux continues to run on Python 3.12. The platform-specific coverage and hash comparison requirements are unchanged.

## Final functional baseline audit refresh

At 51a23cc application tests (599), desktop/browser and synthetic PostgreSQL passed. Refresh the existing Linux/Windows dependency audit with a comment-only workflow change because the connected interface has no manual dispatch action. No package versions, hashes, scan scope, advisory suppression, or security thresholds changed. Fresh audit results pending; previous successful audit does not establish current native or application safety. No repeated unchanged container audit or candidate runtime regression triggered intentionally.

Audit refresh 49547190553 at 111195b completed successfully: Windows job 152551452654 and Linux job 152551453051 passed, logs report no known vulnerabilities found; strict inventory equality and hash verification gates passed. Application run 49547190568 passed. Point-in-time dependency evidence, not a native scan or guarantee of security.

## Integrated libffi baseline refresh

At 872a083, application run 49586374254 passed 622 tests; desktop 49586374343 and optional browser 49586374257 passed with the exact qualified libffi 3.8.3 runtime. Refresh both strict Python dependency audits via existing push trigger; no change to pins, scanner, coverage or fail-closed criteria. Results pending. The audit covers resolved Python distributions, not the embedded native libffi DLL, Microsoft CRT, OS or optional container vulnerabilities.

Refresh 49588908351 at 6fa830e passed both Linux (152700467339) and Windows (152700468087) jobs, each reporting no known vulnerabilities found; strict installed inventory and wheel hash gates passed. Application 49588908314 passed. Point-in-time Python distribution evidence, not comprehensive native security clearance.
