# v0.22 — optional Brave Search API candidate discovery

Optional one-request self-search through the documented Brave Web Search POST endpoint, authenticated by X-Subscription-Token. Only the active self-profile name and selected public broker domain are sent as a search query. No DOB, email, phone, address, identity documents or location coordinates. No third-party profile search, API key persistence, browser scraping or automatic listing requests. The application is usable without an API account via existing manual search assistance.

Official documentation reviewed 2026-12-13:
- https://api-dashboard.search.brave.com/documentation/services/web-search
- https://api-dashboard.search.brave.com/terms-of-service
- https://api-dashboard.search.brave.com/documentation/resources/help-feedback
- https://brave.com/search/api/

Brave Search API offers monthly free credits as of the review date, but requires an account and may require payment details. Verify current terms, credits, applicable permitted use and billing controls before enabling. Do not enable if you cannot configure a provider-side limit that prevents charges. Local cap (100 attempts per UTC month, one per minute across this data directory) is NOT a provider billing cap: other applications, keys, different data directories, price changes and account settings are outside the application's control. Failed attempts count, no retries or pagination. No mandatory subscription added.

Desktop Exposure Review: choose a self profile and broker, click Optional Brave API search, confirm disclosure and billing configuration, enter your own API key. CLI: python -m privacy_guardian.search_cli PROFILE_ID BROKER_ID. The terminal displays temporary results; avoid redirecting output or terminal history retention. Provider attribution is shown. API responses are transient and neither titles nor snippets are persisted or passed to AI. The provider terms restrict storing results; do not build a results database or copy search output into persistent evidence. Independently visit and inspect the actual broker listing through permitted means before separately recording an observation. Only HTTPS same-broker listing-shaped URLs are returned; this is not an identity match or verified exposure. Absence from the search result does not prove absence from the broker. No actual API calls tested. No recurring API service installed. Local budget stores only aggregate attempt count, UTC month and last request time. User must independently authorize each search. Tests use fake transport and fictional profiles.
