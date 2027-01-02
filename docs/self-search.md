# Search for me

**Search for me** collects pages that seem to be about you, so requests go only where there is something to remove. It is on
Home, Exposure review and Jump to (Ctrl+K). With a free Brave account it [searches by itself](#search-by-itself). Without one you copy the
results pages, which needs no account.

1. Click **Search all sites**. With a saved Brave key it searches every site by itself and you can skip to step 2. Otherwise it opens one results page at a time in your own browser, each covering up to 16 sites. On each
   page click an empty part of the results, not the search box, then press Ctrl+A and Ctrl+C. A small **Centurion search** window
   stays above the browser. It says what happened to each copy and has **Open it again**, **Skip this page** and **End search**. Centurion reads what you copied and opens the next page. A page shows only the first few
   results, so Centurion asks again for the sites it left out, and comes back to the front when it is finished. An uncommon name
   takes the fewest pages.
   If the search engine asks you to prove you are human, do that yourself first, or click **Skip this page**.
   This always uses DuckDuckGo, whatever engine is chosen for single searches. See [Which search engine](#which-search-engine).
2. Select a result, click **Open page** and look at it.
3. **Tick as mine** each page that is about you, then **Save ticked**. You confirm once that you looked at all of them.
   **Add a listing** opens [the usual window](first-listing.md) for pages where the preview does not show your name.
4. Click **Next steps** to ask those sites to remove you. See [Next steps](next-steps.md).

Sites on a page you skipped, or that a repeat search still could not settle, stay **Not checked**. Click
**Search … more sites** to try those again, or select one and click
**Open site** to look by hand. **Search selected site** and **Search whole web** open a single search without reading it back.
**Open results file** loads findings made outside Centurion, for example by an assistant you asked to search.

Why you copy the pages: search engines and people-search sites do not let programs search them automatically. Centurion only prepares the
search address. On January 1, 2027 DuckDuckGo showed results to a normal browser and an error to an openly automated one on the same address.
Hiding the automation would break the project's rules, so a version that read its pages by itself was dropped. Do not build it again.

Saving uses the same [matching rules](first-listing.md) as Add a listing. A page with too few matching details shows **Saved,
held**. Select it to see what it still needs.

- **Add details** opens Add a listing with what is already known filled in. Add what else the page shows.
- **Opt-out form** goes to that site's own form in Removal tracker, for sites that have a reviewed one. Use it when a page shows
  only your name, as some MyLife and IDCrawl pages do. You open and fill in the form yourself. The held page stays held.
- **A name not in your profile** is offered as a search alias before saving, when it resembles your own name.

## Searching again each month

Home says **Monthly search due** 30 days after your last search. Run **Search all sites** again. A page your earlier searches of that
site did not show is marked **New** and listed first, for 30 days or until you save it. Tick **Only new** to see just those.

The first search of a site is its starting point, so nothing is marked then. **New** does not prove the page is new on the site,
because a results page shows only a few pages. No search starts by itself: it happens only when you click Search all sites.

`delivery.db` holds `search_sites` (site and search dates) and `search_seen` (a keyed hash of each result address and when it first
appeared). No address, title or name.

## Results

| Result | Meaning |
|---|---|
| Likely you | The search or the file says the page matches you |
| Possible | A page turned up, but there is not enough to tell, or it is a list of many people with your name |
| Nothing found | The search showed no page. The site may still list you. Used only when the results page itself says nothing was found |
| Couldn't check | The site or the search blocked the check |
| Not checked | No result yet |

A result is a lead, not proof. **Route** says whether Centurion has a request route for that site.

## Results file

A `.json`, `.csv` or `.txt` file, up to 1 MB and 1,000 rows. A `.txt` file has one page address per line. JSON is
`{"results": [...]}` or a plain list, and CSV has a header row. The fields are the same:

| Field | Content |
|---|---|
| `url` | Full `https://` address of the page. Required for likely and possible |
| `site` | Domain, for a site without a page, such as `spokeo.com` |
| `result` | `likely`, `possible`, `nothing found` or `blocked` |
| `title` | Short page title, optional |
| `name`, `phone`, `email`, `address`, `birth_date` | What the page shows, optional. Separate several with `;` or use a JSON list. A page needs `name` to be ticked |

```json
{"results": [
  {"url": "https://www.spokeo.com/fictional", "result": "likely", "name": "Fictional Person", "phone": "555-555-0100"},
  {"site": "radaris.com", "result": "nothing found"},
  {"site": "nuwber.com", "result": "blocked"}
]}
```

The file is untrusted. Rows with an unknown site, a home page or an unsafe address are skipped and counted. Its labels are
hints, and nothing is saved without your tick and confirmation. Opening it contacts no site and works while external actions
are paused. The file holds personal details: keep it on your PC, name it `centurion-results*` so Git ignores it, and delete it
when you are done.

## Which search engine

Checked by hand on December 22, 2026, signed out, with "John Smith", a made-up name and a fictional phone number:

| Engine | Several sites in one search | One site | Page addresses |
|---|---|---|---|
| DuckDuckGo | Kept to the list | Worked | Readable |
| Google | Ignored the list and showed encyclopedia pages | Worked | Hidden, so a copied page cannot be read |
| Bing | Ignored the list | Ignored the site | Readable, behind its own link |

So **Search all sites** uses DuckDuckGo. If an engine ignores the list, the search stops and nothing on that page is used. Google
asked for a human check after a few searches, so it was not tested further. DuckDuckGo refuses very long searches, so each one stays
within 400 characters.

## Which sites

People-search and professional directories with a removal route or current research, likeliest first, starting with the [do-first sites](opt-out-checklist.md#do-first). Marketing and risk
companies publish no pages about people, so there is nothing to search. Use their opt-out requests instead. A results file may
name any site in the Broker directory.

Court and arrest sites that cover one state are listed only for states in your profile's complete addresses. Without a complete
address all of them are included, last.

## Privacy

- Centurion does not contact broker sites from this window. You open pages yourself.
- A ready-made search sends the chosen name, phone, email or address to the search engine and may stay in your browser history.
  Centurion shows exactly what will be sent and asks once per search and engine. Searches are blocked while paused.
- Copied pages are read only while a search you started is running. Centurion checks whether something new was copied, then uses
  it only if it is the results page it opened. Anything else is not used or kept, and the small window says so. Some browsers leave the
  page address out of a copy or shorten it to the site. Firefox 162 always does, by its source code on December 31, 2026. Such a copy is used only
  if it links to DuckDuckGo and shows results from the sites that were asked for, or says nothing was found and names those sites. Text, files and pictures are never read.
  Pausing external actions also ends the search. The copied pages show your name, and Windows clipboard history (Win+V) may keep them: clear it there when you finish.
- Results stay in memory and are gone when the window closes. Only pages you save are kept, plus the
  hashes described under [Searching again each month](#searching-again-each-month).

## Search by itself

The owner chose this on January 1, 2027. **Search by itself** shows the setup:

1. **Open Brave**, create an account and pick the Search plan, prepaid, with the prepaid amount at $0 and auto-reload off. Brave's
   [help page](https://api-dashboard.search.brave.com/documentation/resources/help-feedback) says $5 of searches a month are free (about 1,000), that
   the service then pauses instead of charging, and that the card check is a refunded hold of $0 or $1. A postpaid plan can cost money.
2. Create an API key there, paste it, tick the agreement and click **Start search**.

Once Brave accepts the key it is kept, unless you untick that. From then on **Search all sites** asks once and searches every site, one search
per site, about 7 minutes for all of them. With a middle name in the legal name, a site that shows nothing is asked once more with first and last name only, because most
sites leave the middle name out. That can double the time and the searches used. Results, ticking and saving work as above. **Copy pages myself** is still there, and **Forget my key** removes it.

- Each search sends your legal name and one site, plus your city and state only if ticked. Brave keeps searches for
  [up to 90 days](https://api-dashboard.search.brave.com/privacy-policy).
- Centurion stops at 400 searches per UTC month, shared with the other Brave searches: two full passes. That is its own count, not a billing limit. With a middle name one pass can use up to two searches per site.
- It waits 2 seconds between sites, and stops when Brave refuses the key or fails three times in a row. Stop, closing the window and Pause external
  actions end it, and a search that was still being prepared is not sent.
- The key is in `search-key.vault` in the data folder, sealed with a key derived from the vault key. It opens only while Centurion is unlocked, is not in
  backups, and has to be pasted again after the vault key changes.
- **Search due sites** in Autopilot still uses copied pages.

Brave's [pricing](https://api-dashboard.search.brave.com/documentation/pricing), [terms](https://api-dashboard.search.brave.com/terms-of-service)
and [request reference](https://api-dashboard.search.brave.com/api-reference/web/search/post) were reviewed December 21, 2026, and its help, privacy and terms pages again on January 1, 2027. No real Brave search has been made yet.

Tests use fictional people, made-up files and fake answers. The DuckDuckGo test page follows the layout seen on December 22, 2026.
On that day one real results page for a common name, copied from Edge, was also read correctly by hand.
On December 23, 2026 Chrome's own Select all and Copy were run on two DuckDuckGo pages saved as simplified text and links, and Centurion
read both copies correctly. On December 31, 2026 the owner's first live run
opened its pages, but copying them did nothing visible. In Firefox every copy was ignored for the reason above, but which browser was used is not known. The search window was hidden behind the browser,
so its messages could not be seen. A full run on live pages that reads the copies has not been done yet.
