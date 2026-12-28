# Tracking a removal

**Do today's work** counts each request once. An email accepted for delivery, a reply, a company's claim and a page you saw disappear mean different things. One request with several saved pages counts as seen gone only when all of them have been marked gone. An upcoming check can move a request back to Needs you.

## Mail

Gmail includes sent messages in All Mail. Before matching replies, Centurion skips copies found in Sent by Gmail message ID, including follow-ups sent from aliases. It also skips messages from the enrolled address when the Sent folder or ID is unavailable. The Gmail IDs stay in memory for that scan. A different message in the same thread can still be a reply or delivery failure. Previous review flags stay available for manual review.

When automatic inbox processing is enabled, Centurion opens Gmail read-only. It looks at up to 250 recent headers in Sent and 250 in All Mail, in batches of 50. It uses Inbox when All Mail is unavailable. A match in Sent requires the enrolled sender, expected recipient and stored Message-ID digest. It records a request key and check time. A sent copy can still bounce.

Only a matching reference and sender domain with Gmail authentication can advance a request automatically. An unmatched support sender referencing one request, or a sender on a single known domain without references, can put an item in the review queue. This does not establish who sent it. The ten-message processing limit, link rules and pause checks still apply. Older messages, Trash, Spam and unrecognized third-party senders may need manual review. Use Sort a reply after checking the original. A bounce requires another route. Opt-outs, no matches and deletion claims have separate labels.

## Original pages

Use **Check back → Find page** to approve a name search on Google for the selected site. Inspect the original result. Never save a search, help, account, consent or opt-out link as a listing. Repeat **Track page** for each listing.

**Verify URL** requires Monthly re-checks, a corroborated identity and explicit approval for that page. For an unverified page you can match a fresh excerpt from the listing against your saved name, email and phone locally. Centurion discards the excerpt. Approve checks only if the site allows them. Each opted-in page uses one HTTPS GET for the status only. It sends no cookies and follows no redirects. A 404 or 410 triggers a second check after at least a day. Two consecutive missing results show **Missing twice**. That verifies repeated unavailability of the exact URL, never database deletion. A different result breaks the sequence. A 2xx response warrants inspection, and 401, 403 or 429 stops further checks for the site. Use **Stop URL checks** to withdraw the extra permission. Normal status checks on previously eligible sites are separate.

In Check back, select a request and click **Track page**. Use a specific original HTTPS listing on the mapped site. The address is encrypted locally. Pasting a URL does not verify identity or send anything. Record what you actually see on the exact page. Choose **Could not tell** if the site blocks access. Never mark a search miss or a company reply as a disappearance.

For a bulk email without a directly linked page, monthly rechecks can include corroborated listings on the same reviewed route and active self profile. The normal limits and refusal rules apply. A 404 or 410 is only a hint. Manually imported email history does not authorize automated visits. Sites without public listings may only provide written evidence.

A scheduled review depends on the Windows-protected enrollment remaining valid. Renew it in Centurion before expiration. A locked review alone cannot inspect encrypted listings.

## Indirect mail

Automatic inbox handling checks delivery reports against a recent Sent reference and failed recipient. It also queues responses to alternate contacts and recognizes authenticated privacy portal and erasure notices for Circana and Persistent.id. A generic Zendesk receipt can be labeled probable when two other receipts from the same help desk match separate requests within a minute and there is one remaining verified send for that profile. Its sender can be authenticated without proving the broker. These review-only routes never alter request status or open links. Check the original message before acting. Recent activity retains the category after review.
