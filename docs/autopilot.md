# Autopilot on Windows

Open **Home → More tools → Autopilot** or use **Setup checklist → Autopilot** after saving your own profile. With more than one self profile, select yours in Show my details first. The overview is for that person. The inbox, mode, approved mail queue, health and Windows jobs cover this vault.

## Choose a mode

| Mode | Scheduled search, inbox and page checks | Scheduled mail | Confirmation links |
| --- | --- | --- | --- |
| Automatic | Only services you enabled | Only exact approved messages, including approved follow-ups | Only supported, authenticated, reviewed links |
| Assisted | Only services you enabled | Held for Send approved | Review yourself |
| Manual | Held | Held | Review yourself |

Until you choose, Custom preserves the separate settings an existing installation already has. An unconfigured installation has no external jobs enabled. Mode is encrypted in your vault. It never enrolls a service, buys a plan or approves a message. A change applies to all self profiles. A step in progress may finish. Pause overrides the mode. Local reminders and encrypted backups keep their own settings. Returning to Automatic can release still-valid approvals. Revoke unwanted messages first. Older builds do not understand mode restrictions. Pause external actions before rolling back.

## First visit

1. **Mode & setup** connects Gmail or starts the guided checklist. First connection needs your own desktop OAuth file and Google sign-in or a dedicated mailbox app password. Reconnect reuses saved configuration where possible. Set up Windows access only on a trusted PC. Renew before it expires.
2. **Find listings** starts the free supervised search or imports a file. Inspect each original before saving. Local comparisons help spot conflicts. Keep unverified matches for review. A name alone cannot authorize action. For optional automatic discovery, select up to 25 reviewed domains at a time, then opt in to daily search with your own Brave key and provider spending limit. Searches share the existing budget and rotate through due sites in Assisted and Automatic. The provider receives your name and domain. Search results are transient. Counts prompt you to review, never to submit.
3. **Overview** shows missing coverage. Review requests after saving pages. Use **Forms** for guided prefill or review and submit where supported. Personally complete challenges, account sign-in, required choices and identity checks. Use Next steps for unsupported routes.
4. **Send approved** can send one approved email before a first success, then uses the existing confirmed batch flow. This is an explicit action in any mode. For scheduled sending, enable the separate Windows job. Enable Inbox and Page checks separately.
5. **Check back** prepares one eligible follow-up when late. Read it, check the mailbox and approve the exact message. A bounce offers a reviewed privacy page. Never automatically resend an uncertain delivery or trust alternate addresses from mail.
6. **Find listings → Enable URL checks** walks through up to ten matched originals at a time, with permission per page. Blocked sites stay manual. A broker outcome, a page you saw disappear, repeated missing HTTP responses and database deletion are different facts. A successful job with zero checks proves nothing about a listing.

## Ongoing care

**Health & recovery** shows failed or stale runs, opens schedule repair with a confirmation, and links to access renewal, reconnect, encrypted backups, verification and comparison. Repair can replace custom times. Verify a copy before using recovery tools. No automatic replacement of a live vault.

**Check daily** optionally remembers release checks for Assisted or Automatic after desktop vault access. GitHub receives connection metadata. Broker changes arrive through tested app releases. Use **Update app & routes** to install. Manual clears that preference. The separate Maintenance toggle is session-only.

Enable Windows pop-ups in Notifications. With authorized local review, a change in the number of due requests or affected jobs triggers a count-only alert. Normal mail, listing, discovery and failure messages still apply. If Windows cannot run jobs, open the app to check health.

**Family** keeps separate local reports for explicitly consenting adults. Permission lasts up to 90 days and can be revoked. No representative submissions, inbox access or searches. Legacy forms lack a profile identifier so adding another profile limits their automatic checks. For independent automatic work use separate Windows accounts.

Tests use fictional data and fake services. No claim of a real removal or provider availability.

**Only new** compares page addresses with earlier searches. A new name-only file result remains Possible even if the file calls it likely. A corroborated result can show Likely you. Neither label records a verified observation.

## Recurring public listing reviews

Find listings includes the exact primary domains of current reviewed email procedures, including those outside the original discovery list. Selecting a domain does not include related state sites. Older research-only watches remain manual. Adding a reviewed watch does not enroll a search provider.

A free external public-index review can record a dated outcome with DiscoveryWatch.record_public after a due search. The app checks the active profile, mode, pause, exact site, current route and watch snapshot. The next review follows the site interval after no matching result. A blocked search or possible match needs earlier review. No page, raw name, snippet or removal is inferred from a search outcome. The discovery history identifies public index reviews.

## Standalone review

**Daily search setup** accepts a Tavily Search API key or a Brave key. Tavily's free account includes 1,000 monthly credits without a payment card. Use the free plan and paste the key into the masked app field. Centurion shares your legal name and the reviewed broker domain with your selected provider. It uses Tavily Basic Search with generated answers and raw content disabled. Scheduled checks stop the batch on a provider quota or access refusal. Per-day caps, the shared 100-attempt monthly cap, and the 30-day renewal apply to both providers. Public browser search remains available.

**Recover original listings** is available under Find listings and Check back. It shows reviewed routes for cases without a confirmed page. Open a supported broker lookup, perform the lookup in the browser and copy the displayed results. Centurion reads only the copied broker page and suggests links with a matching name. For private data or pages behind access checks, use the case follow-up.

Gmail recovery looks at recent authenticated replies linked to an actual request. It reads at most 50 candidate replies and shows at most 25 clean links. Inspect candidates in the browser before using the normal identity checks to save a page. Review choices and copied content stay in memory. Scheduled URL verification still uses per-page permission. The **Needs you only** filter in Check back shows cases with a current action.

Check back flags pending inbox reviews alongside their cases and shows when Gmail Sent contains a message whose delivery needs review. Review replies opens the inbox queue. For a page with URL verification enabled, a new completion claim makes the page due for a check at the next eligible run. A missing page still needs a second check at least 24 hours later. Activity shows when an inbox backlog remains or mail was unreadable.

Choose **Find listings → Check due for free** for up to five eligible watches per session in Assisted, Automatic or Custom. Review the search terms before opening DuckDuckGo. Select all and copy each results page. Centurion recognizes the expected search, compares fields locally and offers to record the outcomes. Unanswered and skipped sites stay due. Reopen the queue to continue. No external assistant or API key is needed. Free searches require your participation. A private database may have no indexed page.

Open possible matches yourself and save only your own original pages. Initial email review and mapped browser-assisted forms also offer to save an original before proceeding. Cancel stops that action. For private databases you can continue without a confirmed page. A saved page is separate from permission to check it automatically. Prior approvals are unchanged.

Use **Setup checklist** for [dedicated Gmail setup](auto-email-setup.md). Under **Review replies**, **Catch up now** reads one batch and refreshes your review queue without opening links. Enabled scheduled inbox runs resume automatically. Gmail checks recent Sent receipts and processes All Mail (Inbox if unavailable) oldest first, up to 250 headers and ten new replies per pass. Spam and Trash are outside All Mail. Older Sent receipts beyond the recent 250 may be unavailable for matching.

The local inbox-progress.json file stores a UID with a keyed tag bound to the mailbox, folder and UIDVALIDITY. A folder reset or invalid checkpoint starts recovery again. Previously handled message hashes prevent duplicate findings. Incomplete fetches stop progress for retry. Oversized replies go to review and skipped headers are flagged. Check Gmail directly for messages Centurion cannot read. No subject, mailbox address or raw message is written to the checkpoint.

 Optional Brave API runs still need separate enrollment and respect the same per-run and monthly limits.
