# Desktop pilot review

## Scope and evidence

Reviewed the Windows desktop, authorization checks, outbound controls, queue access, recovery, distribution and background operation against baseline eb1f50fcc267. This is an engineering review with synthetic fixtures. No live broker, mailbox, personal vault, or production deployment was tested.

- Compared 377 files of the installed Windows release to the official ZIP after verifying its SHA-256. The app, Windows key protection and browser smoke checks passed. All 25 owner UI checks passed with zero network attempts and browser opens. This evidence covers the installed baseline only.
- The [dependency audit](https://github.com/Aggressivepillow/Centurion/actions/runs/50680902725) passed for Windows and Linux. Dependency inputs were unchanged since that run. The local test environment passed pip check. These results are point-in-time evidence.
- **Release blocker for container labs**. The [container audit](https://github.com/Aggressivepillow/Centurion/actions/runs/50680902823) failed on all three targets. The dashboard logged 54 high findings, PostgreSQL logged 119 high or critical findings including two critical, and the candidate logged 76 including one critical. Counts are package findings and may repeat a CVE. Rebuild with updated pinned base images and supported package fixes, check remaining upstream advisories, repeat the full scan, then repeat the synthetic lifecycle tests. Keep the labs synthetic-only. No scanner exemptions added.
- The Windows ZIP remains unsigned by design. Digest verification protects file integrity only. A compromised publishing account or local user remains outside these checks.

## Findings addressed

Monthly rechecks now require the email request to match the profile, exposure and procedure. Legacy form cases lack profile keys, so multi-profile vaults exclude them from automatic checks. Single-profile legacy forms still rely on a procedure match. The manual browser handoff checks pause and current authorization after confirmation. Review records use an operation-local snapshot and recheck active profile IDs. No snapshot authorizes a send.

The desktop approval ledger still limits scheduled mail to three pinned recipients. Supervised catalog matching requires review. A scheduled search hit, HTTP response or broker claim cannot prove backend erasure. Keep sign-in disabled unless the owner opts in. Tray mode retains the running session and must not be treated as a lock.

## Performance

Windows x64 Python 3.14.7, eight fictional profiles, 32 listings each, three timed samples. The unified review queue median fell from 0.838 s to 0.36 s after removing repeated per-listing database reads. Peak traced Python memory stayed near 3.5 MB. Both runs returned 266 tasks with matching counts and unchanged database bytes on read-only review. Timings depend on the machine and filesystem.

Reproduce in an isolated test environment with `python -m privacy_guardian.performance_benchmark --output trial.json` using an unused output filename.
