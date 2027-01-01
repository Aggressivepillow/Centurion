# Local account cleanup workbench

Privacy Services / Account cleanup uses existing encrypted account service cases. It does not discover accounts automatically, search a mailbox, export saved credentials, visit provider pages or perform account changes. Review your own saved logins, registration messages and account settings outside the application. New intake accepts a public DNS hostname only; a hostname syntax check does not prove provider identity or public reachability. Never enter credentials, account identifiers, recovery URLs or message content. A new planned case is provider-host scoped, not proof of a particular account. Existing exact-host account cases are reused; multiple existing cases are displayed with overlap counts and never merged. Different accounts on the same provider cannot be independently added from this simplified host-only intake; use the existing manual tracker with nonsecret distinct public targets where appropriate.

Before intake and each outcome, confirm ownership, relevant subscriptions, exports, recovery/SSO/MFA dependencies, reversibility and retention implications. The workbench records only explicit operator-attested events, checks current self-profile and selected case snapshots, and preserves existing due intervals. Account closure claims remain claims, not confirmed data deletion. No provider guide or link is launched. The selected-profile report adds aggregate tracked, due, submitted/provider-claimed and closure-claimed counts; local-only representative reports are unchanged. No new database or backup format. Existing service-case enrollment now rechecks the active self profile inside the write transaction. Cross-store checks are not globally atomic. Synthetic tests cover paused local intake, same-host reuse, multiple cases, cross-profile/stale refusal, reporting, encrypted storage, revocation and input validation. CI pending. No costs or live actions.

## Bulk local provider inventory

Account cleanup / Add several accepts 1–50 comma-separated hostnames (no URLs, usernames, password-manager exports or identifiers). Input validation rejects the whole invalid batch; exact case-insensitive hostname duplicates collapse. Preview lists new, existing and ambiguous same-host cases with no case writes, and uses a keyed preview binding to selected profile and exact existing case membership. Explicit ownership/consequence review required. Atomic transaction creates planned encrypted cases only for new hostnames, preserving existing records, and rolls back on errors or detected stale authorization. No automatic visit, account detection, closure, credential storage or backend deletion. This is host-level inventory, not a count of distinct accounts. Cross-database authorization checks are not a global transaction; hostile same-account races remain outside the guarantee. CI pending. At 91c74bc, app 49553634261 had 609/611 pass, two catalog-count tests expected 20 instead of 21 after DROP addition; Windows and browser and Docker smoke passed. Update count assertions and assert new scope, retain other tests.

## Import list

**Import list** reads a CSV made by Sherlock, Maigret or SpiderFoot, or exported from WhatsMyName, which list websites where a
username exists. [Find my accounts](account-tools.md) runs them for you, so you only need this for a file you made yourself. WhatsMyName works in the browser without installing anything and is linked
from [Records and breaches](records-check.md).

Open each account page, tick only your own accounts and click **Add ticked**, up to 50 at a time. Only the website name is saved, not
the username or page address, and no account is closed. **Open deletion page** shows where to delete an account, when a link is known. Rows without a found account are ignored, and unusable addresses are counted.
Websites that Account cleanup already tracks are marked **Tracked**. These tools are often wrong, so a listed account may belong to someone else.

The column names were checked against the Sherlock, Maigret and SpiderFoot source on December 22, 2026. The WhatsMyName columns follow
the table on its website, and no real export has been tried.
