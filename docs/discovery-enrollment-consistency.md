# Local discovery enrollment consistency

Bulk enrollment now uses a shared scoped preview classification based on both broker ID and domain. A changed domain under the same broker ID, an alternate ID for the same domain, or ambiguous duplicates require manual resolution. Existing records are never silently reassigned or deleted. The coverage report uses the same classification so conflicting routes cannot appear as eligible unenrolled domains.

A failed refresh disables selection until a complete new preview succeeds. Batch persistence and preview refresh are separate outcomes: a committed enrollment is reported as saved even if refreshing fails. If persistence cannot be confirmed, refresh and inspect before retrying. Batch storage remains transactional and revalidates selection at commit time. The preview is advisory and not a cross-store atomic snapshot.

Tests cover changed domains, profile isolation, revocation and reporting. No external actions, broker submissions or live data collection are added. CI pending at implementation. Microsoft CRT promotion remains separate; no default runtime package change is made.
