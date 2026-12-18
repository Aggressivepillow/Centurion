# v0.44 — optional release-version check

Maintenance / Check release version or python -m privacy_guardian.release_check checks the fixed public repository's latest stable GitHub release. No API token, profile data, artifact retrieval, file changes or automatic installation. A 404 means no public release was found, not that the installed version is current. Compare strict numeric version tuples and ignore arbitrary returned URLs/assets; open only the fixed repository's validated release tag page after separate approval. Reject invalid, draft and prerelease metadata. TLS, no redirects or environment proxy. GitHub sees request network metadata. The pause and recovery controls block the check.

This is update discovery, not a signed updater. No automatic download/install or release publishing; a trusted publisher signature, release approval pipeline, validated upgrade/migration and rollback policy are prerequisites. Package inventories detect corruption but are not signatures. Use only validated workflow artifacts and verify provenance. No live update installation tested.

Since 2026-12-18, published releases are one-folder builds tagged `build-<12 hex>`; the check reports them as `one_folder_build_published` without comparing version numbers. In the one-folder layout the Maintenance button opens the updater instead; see one-folder-updates.md.
