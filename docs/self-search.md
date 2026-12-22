# Search for me

**Search for me** checks which sites seem to have a page about you, so requests go only where there is something to
remove. It is on Home, Exposure review and Jump to (Ctrl+K).

1. Paste your own Brave Search API key. It is used for this window only and is not saved.
2. Agree to what is sent and click **Start search**. Each site takes about two to three seconds. **Stop** ends the run
   after the current site, and **Start search** then continues with the sites not checked yet.
3. Select a result, open the page and look at it. **Add as listing** opens [Add a listing](first-listing.md) with the address
   filled in. You enter what the page shows and confirm that it is about you.

**Search without a key** opens the free [guided review](guided-review.md), which uses Google or Bing in your browser.

## Results

| Result | Meaning |
|---|---|
| Likely you | The preview shows your name with your email or phone, or your name with your city and no other contact details |
| Possible | A page turned up, but the preview does not show enough to tell |
| Nothing found | Brave returned no page. The site may still list you |
| Couldn't check | The search failed, was stopped or reached the monthly limit |

A result is a lead, not proof. **Removal route** says whether Centurion has a request route for that site.

## Which sites

People-search and professional directories with a removal route or current research, likeliest first. Marketing and risk
companies publish no pages about people, so there is nothing to search. Use their opt-out requests instead.

Court and arrest sites that cover one state are checked only for states in your profile's complete addresses. Without a complete
address all of them are included, last. If the monthly limit is reached first, the rest show as Couldn't check.

## Limits and privacy

- Broker sites are never contacted by the search. Only the documented Brave endpoint is used, one query per site, with no
  retries and no further result pages.
- Brave receives your name and the site address. Your city and state are added only if you tick that box. Email, phone, street
  address and birth date are compared on this PC and never sent.
- Results and previews stay in memory and are gone when the window closes, because Brave's terms restrict storing them.
  Only a listing you add yourself is saved.
- The limit of 100 searches per UTC month is shared with the other Brave searches. Inside one run the gap between searches is
  2 seconds instead of 60. Brave documents 50 requests per second.
- The local limit is not a billing limit. Set a spending limit in the Brave account.
- Nothing runs on its own. Pause external actions blocks a search and stops a running one.
- The run stops if Brave refuses the key or fails three times in a row.

Pricing, terms, search operators and the request reference were reviewed December 21, 2026: $5 per 1,000 searches with $5 of free
credit each month.
- https://api-dashboard.search.brave.com/documentation/pricing
- https://api-dashboard.search.brave.com/terms-of-service
- https://api-dashboard.search.brave.com/api-reference/web/search/post

Tests use fictional people and fake answers. No live search has been made, so real result quality is unknown.
