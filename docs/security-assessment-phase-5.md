# Security assessment phase 5 — supply chain (initial remediation)

All six workflows now pin checkout, setup-python and artifact upload to the exact commit SHAs observed in successful Windows browser build run 49415629456. Checkout no longer persists the repository token in Git configuration. Existing contents:read permission is retained. These pins reproduce previously used action revisions, not an assertion that these are the latest patched versions; maintainers must review updates, including the runner's Node 20 deprecation warning.

Both Windows builds now generate a CycloneDX 1.6 resolved Python environment inventory before calculating the package integrity manifest. The vulnerability audit preserves the same inventory alongside resolved versions and vulnerability results. SBOM generation is offline and fails for invalid or duplicate distribution metadata. It is an environment inventory, not a binary composition scan, and does not cover bundled browser/system libraries, runner tools or container OS packages. No signature or authenticity claim is made.

Remaining: dependency hash locking across platforms, current advisory review (audit workflow triggered by this change), container image digest pinning, newer reviewed action revisions, provenance/signing, independent artifact verification. Existing broad version ranges are unchanged. CI and audit validation pending.
