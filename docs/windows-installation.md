# v0.60 — per-user Windows installation bundle

The Windows build workflow assembles PrivacyGuardian-Windows-x64-install-bundle with manage-install.ps1 and the complete payload folder. This is a script-based installation bundle, not an MSI or standalone setup.exe. Download only from the trusted repository's Actions run for the expected commit, extract the whole artifact, review the script and open PowerShell in that directory. The package is unsigned; file hashes alone are not publisher authentication. Do not weaken your execution policy or bypass organizational restrictions. Run:

    .\manage-install.ps1 -Action Install -Confirmed -ExpectedCommit FULL_SOURCE_COMMIT_SHA

The installer verifies the manifest, validates file inventory and SHA-256 hashes, rejects linked entries, copies to a staging directory, verifies the copy, and installs a separate version in the current user's LocalApplicationData\PrivacyGuardian-Programs with a version-specific Start menu shortcut. It refuses an existing version/shortcut. It does not migrate or touch ~/.privacy-guardian, install a service, schedule tasks or require admin privileges. Older versions remain until separately removed. Close the program before uninstalling. From the original matching bundle:

    .\manage-install.ps1 -Action Uninstall -Confirmed -ExpectedCommit FULL_SOURCE_COMMIT_SHA

The uninstaller requires an intact matching installed inventory, removes only that version and its corresponding shortcut, and preserves existing data and scheduled tasks. If files have changed or are locked, stop and reconcile manually. A failed shortcut creation may leave a valid program installation without its shortcut; no global transactional guarantee. The script assumes a trusted current-user filesystem and is not resilient to malicious same-account races or manifest replacement. CI exercises installation, installed executable smoke, duplicate refusal and data sentinel preservation; check workflow results before using. No signing, automatic update, native MSI registration or public release yet.

The assisted email-only form dialog also permits choosing among saved profile email addresses before exact disclosure approval. Existing three form adapters only; no new live broker procedure is enabled.

## v0.61 browser edition

The optional browser workflow also publishes PrivacyGuardian-Windows-x64-browser-install-bundle. It includes a manifest-covered browser edition marker and installs with a -browser suffix, separate from the standard edition of the same commit. The installed browser and DPAPI smoke tests run before uninstall and preservation checks. The standard workflow also tests that a different manifest cannot uninstall a valid installed package. Both editions require the original matching manifest for uninstallation, including its exact bytes. The existing shared local data directory is unchanged; close other running editions before opening one. Artifacts remain available for 14 days under Actions; no public release or code signature is implied. No automatic installer execution or updates.