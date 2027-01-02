# Restore a backup

Added January 2, 2027. Code: `privacy_guardian/restore_backup.py`, `privacy_guardian/restore_ui.py`; tests: `tests/test_restore_backup.py`.

Before this, a backup could only be checked or opened for inspection, so losing the PC meant starting over. Restore puts a
backup back into use. Find it in three places:

- Maintenance > More tools > **Restore a backup**
- the Setup checklist on a new PC, before a passphrase is chosen
- the message shown at start when a records file is damaged

Choose the backup folder, or the folder your scheduled backups are in (the newest is used), and type the passphrase the backup
was made with.

## What happens

1. The backup is checked in full: signature, every file and every encrypted record. An old unsigned backup is refused.
2. Everything in the data folder is copied beside it to `<folder>-before-restore-<time>` and compared. Centurion never deletes that copy.
   It is marked so that it can never send.
3. The files are swapped by renaming. If one is in use, all of them are put back and nothing changes.
4. Centurion closes. It opens again paused.

**Resume** then asks which emails were sent after the backup. The list holds every first email and follow-up that could go out
twice, with the ones the replaced data had on record already ticked. Look in the Sent folder of the opt-out Gmail, tick the
rest, and save. Each is recorded as sent, so the existing duplicate check refuses it from then on. Until this is saved,
external actions cannot be resumed, in the app or by a daily run.

## Not restored

The Gmail sign-in, the daily access key, approved but unsent emails, standing permissions, schedules and the saved search key are
not in a backup. Set them up again in the Setup checklist. Forms sent after the backup are not asked about: record
them on Removal tracker. Automatic form sending stays off until it is allowed again.

A backup made without request history restores the details and listings, and keeps the history already on the PC when it can be
read. On a new PC that history is empty, so the list to tick is long. Choose **Yes** to request history when making a backup.

If the PC loses power during step 3, Centurion stays blocked. Restore again from the same backup.

`backup_cli recover` still makes an inspection copy that can never be resumed.

Tests use fictional people and temporary folders. No restore has been done on a real PC.
