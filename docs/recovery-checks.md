# Backup recovery and release checks

In Maintenance choose Find recovery backup. Enter the backup passphrase to authenticate up to three recent scheduled sets, newest first. A successful check identifies a candidate for offline recovery. It does not restore or activate files; [Restore a backup](restore-backup.md) does. Retention rechecks the new manifest before pruning.

Toggle daily update checks opts this session into one background GitHub version query every 24 hours. Only the last attempt time and status are logged locally, so reopening the desktop does not repeat the check. Pause stops new requests. A different commit is not necessarily newer. Check for updates opens the existing verified updater with confirmation before switching.
