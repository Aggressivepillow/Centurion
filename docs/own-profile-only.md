# Your own profile only

The owner is the only person using Centurion, for their own information (owner decision, December 22, 2026).

- Home > Show my details no longer has **Consent overview**, **Adult consent / status** or **Adult subject cases**. The last one could
  not work without the consent record.
- **Add profile** asks one question, whether the profile is about you. Answering No adds nothing. The app cannot check
  the answer.
- Your own profiles, saved approvals, requests and history are unchanged. They never used these consent records.
- An older profile saved for another adult still opens. Its stored records stay encrypted and are not deleted. Any reminder for it
  says to use **Revoke** or **Delete** under Home > Show my details, which also ends the reminders.

The stored record format is still read, so old vaults, backups and backup comparisons keep working. The command-line
`profiles_cli --family` option and its typed consent check are unchanged.
