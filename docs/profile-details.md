# Local profile details

In Identity Vault, choose Identify profiles, approve temporary display, unlock, select your own profile and click Select profile. Choose View / Edit Profile and authenticate again. Each saved attribute is masked by default; Show/Hide applies to one field. Blank indicates no saved value. Scroll within long entries if necessary. Close the dialog before screen sharing.

The detailed viewer is limited to active self profiles. The legal name, contact information, birth date, employers, education and websites are read-only; search aliases, saved addresses and usernames can be edited using semicolon-separated values. Save applies changed search fields atomically, preserves the profile UUID, other attributes, local metadata and authorization, and rejects stale, revoked or unauthorized changes. Close discards changes. No network calls, plaintext files, or app-driven clipboard export. Screen capture, manual copying and memory exposure are still possible; no secure memory-erasure guarantee.

Existing encrypted vault format and key are unchanged. Synthetic unit tests cover persistence, isolation, ciphertext, atomic validation and stale/revoked edits. Native GUI validation remains required. Full contact/identity editing is deferred until linked workflows and consent consequences are assessed.
