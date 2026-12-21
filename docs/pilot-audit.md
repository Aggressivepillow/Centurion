# Desktop pilot review

## December 21 follow-up

[Build 1db7f31598d8](https://github.com/Aggressivepillow/Centurion/releases/tag/build-1db7f31598d8) passed packaged smoke tests and 25 offline owner UI checks. A separate 56-test source rehearsal exercised simulated delivery, inbox handling, recurrence, recovery and duplicate protection. The [three image scans](https://github.com/Aggressivepillow/Centurion/actions/runs/50744691786) and [database integration](https://github.com/Aggressivepillow/Centurion/actions/runs/50744691627) passed on the proposed lab refresh. Those results apply only to that revision. The labs remain synthetic-only.

## Optional read-only inspection

Close Centurion first. From a trusted source checkout with dependencies installed, run `python -B -m privacy_guardian.readonly_pilot`. Use only the local prompt to unlock. Confirm your own profile or cancel. The tool reads the default vault using SQLite read-only mode and refuses sidecar files. It uses the vault profile list locally to offer self profiles, then reports field presence, the selected profile's delivery count and pause and recovery flags. A missing delivery ledger gives an unknown count. No message bodies, names, profile identifiers or credentials belong in reports. No scheduling, network activity, profile writes or export is performed. This cannot verify real removal.

## Earlier scope and evidence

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
