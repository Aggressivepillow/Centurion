# Installing and where data lives

**Install on this PC** on Home or Maintenance (release folder only; runs `overwatch.ps1 -Action Install -Confirmed`, so the yes in the app is not asked again, and opens the installed copy afterwards) installs for the
current Windows account, with no administrator prompt beyond the Microsoft runtime if that is missing:

- copies the active build to `%LOCALAPPDATA%\Programs\Centurion` (same one-folder layout, so Update and Roll back
  work there; rollback returns after the next update);
- adds Start menu and Desktop shortcuts and an **Installed apps** entry;
- has the app copy the data folder to `Documents\Centurion Data`;
- points existing `PrivacyGuardian-*` scheduled jobs at the installed copy, even ones set up from another
  Centurion folder, keeping their times. A job that cannot be changed is named on screen and the rest continues.

If Centurion is already installed, Install keeps the installed build. Use Check for updates there for a newer one.

Another person installs the same way in their own Windows account and gets their own data.

## The data move

`PrivacyGuardian.exe --move-data` (`privacy_guardian/data_location.py`) copies the whole folder, compares every
file, and only then records the new path in `%LOCALAPPDATA%\Centurion\data-location.txt`. Windows-protected
credentials (local review key, scheduled discovery, remembered unlock) are tied to the folder path and are wrapped
again; any that cannot be is left out and named on screen. The old `%USERPROFILE%\.privacy-guardian` is kept, with
a `MIGRATION_RETIRED` marker so an older build cannot send from it. Delete it yourself after checking the new one.

Nothing is moved when Documents is inside OneDrive (the vault and saved sign-ins would be uploaded), when
`Centurion Data` already exists, or when the copy does not match. If the recorded folder later goes missing,
Centurion stops and names it instead of opening the stale copy.

Other sync or backup tools that watch Documents are not detected. Check them yourself.

## Uninstall

Settings > Apps > Installed apps > Centurion. It removes the program folder, its shortcuts and the jobs that run
from it. Data folders and `data-location.txt` stay, so installing again finds the same data.
