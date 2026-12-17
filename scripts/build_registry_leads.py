"""Build privacy_guardian/data/research_candidates_registries.json from a pinned f*ck_data_brokers checkout.

Offline and reproducible. Reads only the upstream brokers.json as data (never imports or runs upstream code).
Keeps name, normalized website host and a provenance category. Drops every email, opt-out URL, rights URL and
claim, because those are unreviewed contact data. Rows whose host is already in the primary research directory
are left out, so the bundle only adds new domains.

Usage (run with -I so nothing is imported from the upstream checkout):
    python -I scripts/build_registry_leads.py UPSTREAM_CHECKOUT COMMIT_SHA RETRIEVED_ON
"""
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
PRIMARY = ROOT / 'privacy_guardian' / 'data' / 'research_candidates.json'
OUT = ROOT / 'privacy_guardian' / 'data' / 'research_candidates_registries.json'
DOMAIN = re.compile(r'[a-z0-9-]+(?:\.[a-z0-9-]+)+')
# Hosts that belong to a platform rather than to the broker itself; a broker "website" there is not its own domain.
SHARED_HOSTS = {'linkedin.com', 'facebook.com', 'github.com', 'github.io', 'google.com', 'sites.google.com', 'wixsite.com',
                'squarespace.com', 'wordpress.com', 'medium.com', 'x.com', 'twitter.com', 'instagram.com', 'youtube.com', 'bit.ly'}
CATEGORIES = {'california registry': 'Registered data broker (California)', 'oregon registry': 'Registered data broker (Oregon)',
              'texas registry': 'Registered data broker (Texas)', 'reported': 'Reported broker', 'platform': 'Platform'}
REGIONS = {'eu': 'EU', 'uk': 'UK'}

MIT_NOTICE = """MIT License

Copyright (c) 2026 The fuck_data_brokers contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""


def host(url):
    if not isinstance(url, str) or not url.strip():
        return ''
    url = url.strip()
    if '://' not in url:
        url = 'https://' + url
    try:
        name = (urlsplit(url).hostname or '').rstrip('.').lower()
    except ValueError:
        return ''
    name = name[4:] if name.startswith('www.') else name
    return name if DOMAIN.fullmatch(name) and len(name) <= 253 else ''


def parent(domain):
    """Every parent domain with at least two labels: a.b.example.com -> {b.example.com, example.com}."""
    labels = domain.split('.')
    return {'.'.join(labels[i:]) for i in range(1, len(labels) - 1)}


def category(entry):
    origin = str(entry.get('source', '')).split(',')[0].strip()
    label = CATEGORIES.get(origin)
    if not label:
        return ''
    only = entry.get('only') or []
    if origin == 'reported' and isinstance(only, list) and only and set(only) <= set(REGIONS):
        label += ' (' + '/'.join(REGIONS[x] for x in sorted(only)) + ')'
    return label


def main(upstream, commit, retrieved_on):
    if not re.fullmatch(r'[0-9a-f]{40}', commit) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', retrieved_on):
        raise SystemExit('Need a full commit SHA and an ISO date')
    source = Path(upstream) / 'src' / 'fuck_data_brokers' / 'data' / 'brokers.json'
    data = json.loads(source.read_text(encoding='utf-8'))
    brokers = data.get('brokers')
    if not isinstance(brokers, dict) or not 100 <= len(brokers) <= 20000:
        raise SystemExit('Unexpected upstream shape')
    known = {row[1].removeprefix('www.') for row in json.loads(PRIMARY.read_text(encoding='utf-8'))['rows']}
    rows, skipped, seen = [], {'no_usable_host': 0, 'shared_host': 0, 'already_in_primary': 0, 'duplicate_host': 0, 'unknown_origin': 0}, set()
    def add(domain, name, label):
        if domain in SHARED_HOSTS or any(domain.endswith('.' + s) for s in SHARED_HOSTS):
            skipped['shared_host'] += 1
        elif not label:
            skipped['unknown_origin'] += 1
        elif domain in known or parent(domain) & known:
            skipped['already_in_primary'] += 1
        elif domain in seen or parent(domain) & seen:
            skipped['duplicate_host'] += 1
        else:
            seen.add(domain)
            rows.append([name, domain, label])

    for key in sorted(brokers):
        entry = brokers[key]
        if not isinstance(entry, dict):
            skipped['no_usable_host'] += 1
            continue
        name = ' '.join(str(entry.get('name', '')).split())[:200]
        label = category(entry)
        # Some registry rows list several sites in one field ("a.com; www.b.com, c.com"); each is its own lead.
        website = str(entry.get('website') or '')
        parts = [x.strip() for x in re.split(r'[;,]', website)]
        if len(website) >= 300 and len(parts) > 1:
            parts = parts[:-1]  # upstream cuts this field at 300 characters, so the last site may be truncated
        domains = [h for h in (host(part) for part in parts[:25] if ' ' not in part) if h]
        if not domains or not name:
            skipped['no_usable_host'] += 1
            continue
        for domain in dict.fromkeys(domains):
            add(domain, name, label)

    rows.sort(key=lambda r: (r[2], r[1]))
    out = {
        'source': 'f*ck_data_brokers broker list (California, Oregon and Texas data broker registries, reviewed reports and platforms)',
        'source_url': f'https://github.com/gary23w/f-ck_data_brokers/blob/{commit}/src/fuck_data_brokers/data/brokers.json',
        'license': 'MIT',
        'license_url': f'https://github.com/gary23w/f-ck_data_brokers/blob/{commit}/LICENSE',
        'license_text': MIT_NOTICE,
        'source_commit': commit,
        'imported_on': retrieved_on,
        'source_rows': len(brokers),
        'skipped_rows': skipped,
        'columns': ['name', 'domain', 'category'],
        'changes': 'Selected name, normalized website hostname and a provenance category (registry state, reported, platform); '
                   'excluded rows whose host is already in the primary research directory, duplicate hosts and shared platform hosts; '
                   'dropped every email address, opt-out or rights URL and note. No contact data or claims of verification retained.',
        'rows': rows,
    }
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
    print(json.dumps({'rows': len(rows), 'skipped': skipped}))


if __name__ == '__main__':
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    main(*sys.argv[1:])
