# Check back

Added December 23, 2026. Code: `privacy_guardian/check_back.py`; tests: `tests/test_check_back.py`. Open it from Home, Removal plan
or Jump to (Ctrl+K).

One row for each page you asked a company to remove, and one for each request without a saved page. What needs you is first.

| Column | What it says |
|---|---|
| Your page | Not looked yet, Still up, Gone, Back again or Could not tell. This is what you saw, not proof. |
| The company | Waiting, Working on it, No answer in time, Says it is done, Needs something from you or Unclear if sent |
| When | Now, or the date to come back |
| What to do | One next step |

**When each page is due**
- 14 days after the request, if they have not answered.
- After a reply that they are working on it, at least the full response time from the day you asked: 45 days, or the time in the state
  law you chose for letters.
- Straight away when the company says it is done.
- 30 days after you saw it gone, and 7 days after you could not tell.

**Looking at a page.** **Open page** opens your saved page in your own browser. Centurion does not fetch it. Then click **It is gone**,
**Still there** or **Could not tell**. A sign-in page, robot check or error is Could not tell. A page seen again after it was gone
shows as Back again.

**Follow-up emails.** When a company on the [automatic sending](auto-send.md) list is late and the page is still up, or you saved no
page there, **Read follow-up** shows the exact email. It asks for the status of your request. Check your mailbox first, then
approve it. The daily run or Send all now sends it, within the same limits as other emails. **Cancel follow-up** takes it back before it is sent.
Each request gets one follow-up. The approval is dropped if anything about the request changes, a reply is waiting in Inbox queue,
or you record every page there as gone.

With [automatic follow-ups](hands-off.md#automatic-follow-ups) on, the daily run sends this email itself and the row needs nothing from you for 7 days.

**Ask again** opens the opt-out page Centurion already knows, for forms, returned pages and companies that ignored the follow-up. Send it
yourself, then click **I asked again** to start a new wait.

**Clear from Google** lists the pages you saw as gone and opens Google's tool to drop them from its results. See
[Clear from Google](google-cleanup.md).

**File a complaint** writes up a request a company ignored, refused or only claimed to finish, for you to file yourself. See
[File a complaint](complaints.md).

**Screenshots** keeps a before and an after picture of the selected page. See [Before and after screenshots](page-screenshots.md).

**Limits.** Reviewed forms share one status with Removal tracker, which does not separate profiles. Follow-ups to companies outside the
automatic list stay one at a time on Email requests. Home counts due requests from the trackers, so it can still count one whose page
you recorded as gone.

If you sent a company's form because it does not take the request by email, or because its reply asked for the form, only the form is
listed here. The earlier email stays on Email requests.

**What is stored.** A confirmed match goes in the encrypted listing record. For a page that is not a confirmed match,
`listing_looks` in `delivery.db` holds the listing id, time and result. No address, name or page text.

Tests use fictional people and a fake mail server. No real follow-up has been sent.
