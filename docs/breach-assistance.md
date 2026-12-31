# v0.41 — free breach assistance

[Records and breaches](records-check.md) offers the same email check and alerts next to court, property and other lookups.

Privacy Services offers fixed browser handoffs to Have I Been Pwned's free email search and verified email-notification enrollment. The provider, not Centurion, receives/stores the email address entered on its site; read its privacy policy and verify the enrollment link. Email notification monitoring is performed by HIBP, not this application. Nothing is looked up automatically. No paid API, scraping, mailbox auto-processing or leak database downloads. Existing encrypted breach-review cases remain operator-attested and are separate from password lookup.

Optional single-password lookup uses the free HIBP Pwned Passwords SHA-1 range API. Official documentation: https://haveibeenpwned.com/API/v3 and https://haveibeenpwned.com/scalar/v1 ; notifications: https://haveibeenpwned.com/NotifyMe (reviewed 2026-12-13). The client computes the hash locally only after explicit approval, sends five uppercase hex characters with Add-Padding: true to a fixed TLS endpoint, compares suffixes locally, rejects malformed, oversized or duplicate rows and ignores zero-count padding. No proxy, redirect, retries, or incremental lookup while typing. No password, hash, account identity or result is persisted. Python memory is not securely erased and the provider observes a hash prefix and network metadata. Use on a trusted machine; do not enter vault passphrases or other people's passwords. A positive result means the password was seen in the corpus, not that a specific account was breached; change reused passwords and enable MFA. No match is not proof of safety. CLI python -m privacy_guardian.breach_cli password uses hidden input; email_check and notifications open fixed guides. Never pass a password as an argument or send one in chat. Tests use synthetic passwords and mock transports; no live network request tested in development. No mandatory subscription.

## Email breach check inside Centurion

Open **Records and breaches**, select **Email in known data breaches** and click **Check inside Centurion**. It is also under **Extra checks**
on Privacy services and in Jump to (Ctrl+K).

- **Off by default.** The Check button stays disabled until you tick the box that allows it. Untick it to turn it off again.
- **It sends your full email address** to XposedOrNot (`api.xposedornot.com`), an outside service, over TLS. That service also sees your
  internet address. Nothing else from your profile is sent. This differs from the password check, which sends only part of a hash.
- One click checks one address. There are no automatic checks, retries, redirects or proxies, and Pause external actions blocks it.
- The address and results are not saved or logged. Only the on/off choice is saved, in `email-breach.json`.
- Results show the site, year and kinds of data leaked, with leaked passwords first. **Track steps for this site** saves only that website in
  Breach remediation, when you click it.
- "Not found" covers only breaches XposedOrNot knows and shows. It is not proof that an address was never leaked.
- An answer in an unknown format is reported as an error, never as "not found".

Terms reviewed December 31, 2026: free without a key for personal and free tools, with credit to XposedOrNot, up to 2 checks a second, 25 an hour
and 100 a day ([API](https://github.com/XposedOrNot/XposedOrNot-API), [terms](https://xposedornot.com/terms)). Its
[privacy policy](https://xposedornot.com/privacy) says checked emails are processed in memory and never logged in identifiable form. Centurion
cannot verify that. Tests use fictional addresses and made-up answers.
