# Find my accounts

**Privacy services > Account cleanup > Find my accounts** runs Sherlock, Maigret and SpiderFoot (with the WhatsMyName site list) and shows the
accounts they find. It fills in the usernames saved in your profile and also searches by your first and last name.

1. Check or add usernames, then approve the search. The window lists exactly what will be searched.
2. Wait a few minutes. **Stop** ends the search.
3. Open each account page, tick only your own accounts and click **Add ticked**.
4. Select an account and click **Open deletion page**. Sign in there and delete the account yourself.

## How the list is ordered

The likeliest accounts come first. Nothing is hidden.

1. **Your name**: the page shows your first and last name, or one of your saved other names.
2. **3 tools agree**, **2 tools agree**, then **One tool only**.
3. **Guess from your name**: found only by the name search.
4. **Shows another name**: the page shows a full name with nothing in common with yours. It can still be yours if you used a nickname there.

**Name on the page** is what the site itself shows. Maigret reads it from the page it already opened, and Centurion compares it with your
profile on this PC. Your other names are never sent. Many sites show no name, so most rows have none.

## What it cannot do

- **It does not delete accounts.** Every site asks you to sign in first, and Centurion never handles your passwords.
- **It does not search data brokers.** These tools find accounts, not broker listings. Use [Search for me](self-search.md) for brokers.
- **The name search is a guess.** SpiderFoot turns a name into two usernames, such as janedoe and jane.doe, and checks those. Results marked
  **Name search** often belong to strangers.
- SpiderFoot's other name modules are left out. They need paid search keys or Tor, or look up network owners and leaked company files.

## What leaves the PC

Each website checked sees the username and your internet address. The name is sent only as those two guessed usernames. Your email, address,
phone and birth date are not sent. Pause external actions blocks the search. It runs only when you click, for at most eight usernames.

## The Linux environment

The tools run in a separate WSL 2 environment called `Centurion-Tools`, in `%USERPROFILE%\CenturionTools`. It does not touch any other Linux
environment. Windows drives and Windows programs are switched off inside it. WSL also shares the Windows clipboard, windows and sound with every
Linux environment, so `run.sh` hides those for each search and then runs the tools without administrator rights. They still have normal internet
access. An environment set up before December 22, 2026 lacks this, so Centurion asks you to run the setup below once more. Usernames and the
name go in over standard input, so they are not in a Windows command line or file. Work files stay in memory and are removed after each
tool. Only the names of unreliable sites are kept, for three days.

Set up or refresh it with these two lines in PowerShell, using the path of your copy of the repository:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
& "$env:USERPROFILE\Documents\GitHub\Centurion\deploy\account-tools\setup.ps1"
```

`wsl --unregister Centurion-Tools` deletes it. Sherlock, Maigret and their packages are pinned with hashes. SpiderFoot and the WhatsMyName list
are pinned to one commit and checked. Nothing is bundled with the Centurion app. WhatsMyName closed on November 9, 2026, so its list will slowly go out of date.

## Checks that are removed

`prepare.py` removes site checks that use a sign-up, sign-in, name-availability or password-reset address, need a borrowed session or cover adult
sites. That is the same reason Holehe is not used. Every SpiderFoot module except Account Finder is deleted, so it cannot scan hosts or domains.
Search-result pages, archives, breach lookups and tracker sites are removed too, because they are not accounts.
Before trusting results, Sherlock and Maigret also run with random names written like yours, and SpiderFoot does its own version. Sites that claim to know that name are ignored, which currently
includes Reddit, Spotify and Wikipedia in Maigret or Sherlock.

## Deletion links

`privacy_guardian/data/account_deletion_links.json` holds about 3,000 links from JustDeleteMe (MIT). Only HTTPS links on the same website are kept.
They were not checked one by one, so the full address is shown before it opens. `CHECKED` in `privacy_guardian/account_links.py` adds about 40 more
sites, such as YouTube, Telegram, Steam, Untappd and Calendly, whose links were confirmed on the company's own website on December 23, 2026. Rebuild the file with `scripts/build_deletion_links.py`.

Tested on December 22 and 23, 2026 with GitHub's public mascot username and made-up names. No real profile was used and no account was deleted.
