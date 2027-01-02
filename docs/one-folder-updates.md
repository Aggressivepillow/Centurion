# One-folder Centurion build and click-to-update

## Switching from Overwatch

Older updaters expect the old repository address and ZIP name. Once a Centurion release is published,
close the old app and extract Centurion-Windows-x64.zip into a new folder. Keep the old folder for rollback.
Start Centurion under the same Windows account. The vault remains in %USERPROFILE%\.privacy-guardian.
Existing scheduled tasks still point to the old installation. Unregister them there before switching,
then register only the jobs you want from the new installation. Do not run both copies at once.
The internal updater filename and release format remain unchanged.

Owner decisions, 2026-12-18: use the Microsoft Visual C++ runtime installed in Windows (serviced by
Windows Update) instead of bundled copies; no Microsoft account or Visual Studio licence; one
self-contained folder with an Update button; publish tested builds as public GitHub Releases (app
code only). Since 2026-12-19 the release packages the browser-assist edition (desktop app plus
supervised form prefill through the installed Microsoft Edge; you still review and submit every
form). Builds stay unsigned (owner runs the app only on their own PC). This is a personal pilot,
not a finished product.

## Layout

```
Centurion\
  Start Centurion.cmd   Update Centurion.cmd   Roll back Centurion.cmd   README.txt
  current.txt           previous.txt            (12-character build ids)
  versions\<id>\release.json          OVERWATCH-RELEASE-1: id, full commit, manifest SHA-256
  versions\<id>\app\                  PrivacyGuardian.exe payload, PG-PACKAGE-1 manifest-covered
  versions\<id>\tools\overwatch.ps1   launcher, updater, rollback (deploy/windows/onefolder)
```

Vault data stays in a separate data directory. The script never reads or changes it. Installing, and where
data lives after it, is in [install.md](install.md). The `.cmd` files run the active build's script with Windows
PowerShell and `-ExecutionPolicy Bypass` for that process only.

## Icon

The exe, window, taskbar and tray use `privacy_guardian/data/centurion.ico`, drawn by `scripts/build_icon.py`
(run it again after changing the shapes). A `.cmd` file cannot carry an icon, so Start also keeps a `Centurion`
shortcut to `Start Centurion.cmd` with that icon in the folder and, created once, on the Desktop.

## What each action checks

- **Start / Check**: release record matches its folder; manifest digest matches the record; every
  payload file matches the manifest (no extra, missing, changed or linked files); no app-local
  `vcruntime140*.dll`. Then the System32 `vcruntime140.dll` and `vcruntime140_1.dll` must exist, be
  version 14.52.37029.0 or newer and carry a valid Microsoft Corporation Authenticode signature.
  If not, Start asks before downloading `https://aka.ms/vc14/vc_redist.x64.exe`, refuses it unless
  it is validly Microsoft-signed, runs it with one administrator prompt (`/install /passive
  /norestart`) and checks again.
- **Update** (also **Update** at the top of every page and Maintenance > Check for updates, which open the same script in its own window):
  reads `releases/latest` of this repository; accepts only a stable `build-<12 hex>` tag with exactly
  one `Centurion-Windows-x64.zip` at the expected GitHub download address and a GitHub SHA-256
  digest; asks before downloading; checks size and digest; rejects unsafe, duplicate or unexpected
  ZIP entries; verifies the release record and every file; checks the runtime; runs
  `--smoke-test`, `--dpapi-smoke-test` and `--owner-ui-checks` (fictional data, network and browser
  refused) and, for the browser edition, `--browser-smoke-test` on the new build; only then moves it into `versions\`, refreshes the root `.cmd` files and
  switches `current.txt`, keeping the previous build. Only the previous rollback target is eligible for cleanup.
- **Roll back**: verifies the previous build the same way and swaps `current.txt`/`previous.txt`.
- **Schedule / Unschedule -Job AutoSend** (opt-in; typed `REGISTER` by hand, or `-Confirmed` after agreeing in the app for AutoSend): registers or removes the
  daily `PrivacyGuardian-AutoSend` task (limited rights, interactive user only). The task reads
  `current.txt` each time and runs that build's `overwatch.ps1 -Action Task`, which re-checks the
  payload and runtime (never installs) before running `--auto-send-once`. See docs/auto-send.md.

Limits: releases are not publisher-signed, so trust rests on this GitHub repository, GitHub's
digest and HTTPS. A compromised GitHub account could publish a malicious build that passes these
checks. The runtime check accepts any newer Microsoft-signed version (that is what lets Windows
Update patch it); only 14.52.37029.0 was measured in CI. The owner-local exact-pin qualification
(prepare-owner-system-crt.ps1) is unchanged.

## Folder depth

Windows PowerShell cannot handle files whose full path passes 260 characters. Until January 2, 2027 the package held names
up to 150 characters and the updater unpacked them in a long-named folder, so an update stopped with a path error when
Centurion was in a folder path of about 58 characters or more, such as `Downloads\Centurion-Windows-x64\Centurion`. Now the
build drops Playwright's unused developer templates and refuses a packaged path over 105 characters, which also lets older
updaters finish, and the updater unpacks under a short name. A folder that is still too deep is refused before anything
changes, with advice to move it. The release test runs from a folder 80 characters deep.

## Jobs on battery

Windows skips scheduled jobs on battery power unless told otherwise. Jobs are now registered to run on battery too. Each Start
also corrects this folder's own jobs registered earlier, without changing their time or anything else.

## Release workflow

`windows-release.yml` runs after each successful push-triggered `Optional Windows browser build` on main (or
by dispatch). It downloads that run's browser edition artifact inside GitHub, checks GitHub's digest and the
manifest, runs `prepare-owner-system-crt.ps1` (removes app-local CRT, proves the System32 copy is
loaded, reruns GUI/DPAPI smoke, regenerates inventory and manifest), writes `release.json`, zips the
layout, then on a fresh extract tests Check, a full local Update pipeline, wrong-digest refusal,
rollback refusals and tamper refusal for Check and Start. Only then does a separate job with
`contents: write` publish `build-<id>` with the ZIP, its `.sha256` and `release.json`. Dispatch from a
branch packages and tests but never publishes.

## Owner first install

Download `Centurion-Windows-x64.zip` from the latest release on the repository's Releases page,
extract it (for example to the Desktop) and double-click `Start Centurion.cmd`. Later updates:
click the green **Update now** on Home, or **Update** at the top of any page. Builds from before December 24, 2026 have it only under More pages > Maintenance >
Check for updates. Double-clicking `Update Centurion.cmd` works with every build: right-click the Desktop shortcut and choose
Open file location to find it.

## Rollback status and cleanup

Check and Update display rollback availability after inspecting the previous launcher and validating the previous payload. An unavailable rollback does not invalidate a good active build. After a successful switch, cleanup considers only the version previously recorded in previous.txt. It keeps both current pointers, unrelated directories and repair copies. Linked entries, unexpected files, failed payload checks or changed pointers stop cleanup. Inspect skipped folders before reclaiming space.

## Repair and rollback

Close the app before updating. Update verifies the installed payload even when the latest ID matches. Accept the repair prompt to stage the release again and run its offline checks. If replacement fails during the move the updater attempts to restore the original directory. Replaced copies remain under versions with a .replaced- prefix for manual recovery. They can consume disk space. A reinstall of the same ID preserves the last different rollback target.

Update and rollback take an exclusive local file lock. The lock file can remain after exit. Windows releases its handle on process termination. Switching builds uses Windows file replacement to save the former current pointer as previous in the same operation. For a missing launcher or power loss during directory replacement, extract a verified release to a clean folder as described above. Never copy a damaged executable into a fresh installation.

## Remember desktop unlock on Windows

On first interactive unlock of the default vault, Yes is the default choice in a separate confirmation. No keeps manual entry across launches. Change this anytime under Home > More tools > Show my details using **Remember on this PC** or **Forget saved unlock**. Forgetting removes the saved key for future operations. Close active sessions to clear existing views.

Windows current-user DPAPI protects the vault key in %LOCALAPPDATA%/Centurion/desktop-unlock.bin outside the installation and backups. The passphrase is never saved by this feature. Stable paths allow access across upgrades and rollbacks to builds that support it. Anyone using the unlocked account or software running as that account may gain access, including to saved mail credentials. Use only on a trusted personal account. A copied credential may still work under the same account. Rotate the vault key if you suspect compromise.

Keep the passphrase for backups, key changes and recovery. Failed validation falls back to manual entry. A passphrase change from the app refreshes the saved unlock. Custom roots, migration and recovery inspections cannot use it. This does not enroll unattended jobs or give permission to send requests.
