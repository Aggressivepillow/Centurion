# Before and after screenshots

Added January 1, 2027. Code: `privacy_guardian/page_screenshots.py`; tests: `tests/test_page_screenshots.py`. Open it from
[Check back](check-back.md) (**Screenshots**) or Jump to (Ctrl+K).

Keeps one picture of a listing from before it was removed and one from after, as your own record that it came down.

1. Pick the listing and click **Open page**. It opens in your normal browser.
2. Press Windows+Shift+S and drag over the part that matters, with the address bar if you can.
3. Come back and click **Paste before** or **Paste after**. **Choose file** takes a saved PNG instead.

Listings you marked gone that still need an after picture are first. **Save a copy** writes one web page with both pictures, the address
and the times, to print or send. That copy is not encrypted.

## What it does not do
- Centurion does not take the picture, visit the page or read what the picture shows. You choose what is in it.
- A picture does not mark a page as gone. Say so in Check back.
- It shows what the page looked like. It cannot prove that the company deleted its data. The time is when you saved it here.

## How pictures are stored
- In `screenshots.vault`, a separate file in the data folder, encrypted with a key derived from your vault key. Without the key, only the listing's
  random id, before or after, and the sizes can be read. Each picture is tied to its listing and its place, so a swapped or changed one is refused.
- Hidden PNG details are dropped. A picture can be up to 12 MB and all of them together 200 MB. Saving a new one over an old one asks first.
- Encrypted backups, the passphrase change and [data-key rotation](data-key-rotation.md) include the file. Each backup holds its own copy, so many
  pictures make every backup larger. A build from before this feature refuses to verify a backup that has pictures in it, so restore with
  this build or a newer one.
- After a paste is saved, the clipboard is emptied if it still holds that picture. **Windows can keep its own unencrypted copy** in
  Pictures\Screenshots and in clipboard history (Windows+V). Delete those yourself.

Tests use generated pictures and fictional people. The Windows clipboard is checked only on a GitHub Windows runner, with a generated picture.
