# Microsoft runtime promotion decision — 2026-12-15

## Technical qualification complete for the measured candidate

Source commit d4b1ba29ef9a54311a28e4892bdc3dae0f89bc6d; application run 49478298761 and candidate run 49478298648, job 152315215569, passed. Downloaded diagnostic artifact 16851870596; independently computed ZIP SHA256 356ef8c7b5e3b071f619b922d3515ba6954dff6467ac93502d34f83441bddf4a, matches GitHub. Its regression-result.json records 556 tests, 0 failures, 0 errors, 0 skips. Measured native DLLs before and after regression in the isolated interpreter. Runtime pair is version 14.52.37029.0; restricted SQLite 3.55.0. Exact hashes:

| DLL | SHA256 |
|---|---|
| vcruntime140.dll | eb1ee979bf02324712346e5bdbfc59c785388bc50d18cc2688aae4b0734915a0 |
| vcruntime140_1.dll | a14b4a42a2c6df04d6d53a8340816023d953406f7f3d94996c7cab30c414ff63 |
| restricted sqlite3.dll (this diagnostic build only) | 15dc111120550c067cbfecd77e3b166f9eea0eac317145e86856d60f3fd18837 |

Both Microsoft leaf online chain checks passed with no status flags at 2026-12-15T06:22:25Z. Point-in-time evidence only. Diagnostic archive contains evidence, not redistributable executables. Qualification is not universal advisory clearance, proof of future runner identity or approval for live data.

## Redistribution disposition

Microsoft's official Visual Studio 2026 REDIST list (https://learn.microsoft.com/en-us/visualstudio/releases/2026/redistribution, reviewed 2026-12-15) permits unmodified files under the VC/redist directory with the developer's program subject to the license terms of a validly licensed copy of Visual Studio. The reviewed candidate comes from VC/Redist/MSVC/14.52.37025/x64/Microsoft.VC145.CRT, not a debug_nonredist directory. This establishes file-category eligibility, not the maintainer's entitlement. GitHub-hosted Visual Studio availability does not independently establish that entitlement. No claim of license ownership, no automatic distribution of the candidate.

For a private individual developer, Microsoft's free Visual Studio Community edition is a potential no-cost route: https://visualstudio.microsoft.com/vs/community/ and https://visualstudio.microsoft.com/license-terms/ . Maintainer should review and accept applicable terms and document a valid license before bundling the new DLLs; do not purchase a subscription solely on the basis of this review. Alternatively assess Microsoft's supported end-user redistributable installation separately (https://aka.ms/vc14/vc_redist.x64.exe). Installing the system redist alone does not prove the frozen application uses it while its older app-local DLLs remain present. Do not delete or manually overwrite installed DLLs as a workaround. No installer action performed.

## Ordered promotion plan

1. Confirm applicable redistribution authorization and source edition; no assumption from runner access. Record a nonsecret disposition; never commit license keys or account credentials. Until confirmed, standard builds retain their current runtime and no candidate executable is distributed.
2. Use the reviewed signed pair only, exact version, file hashes, signer and chain from the qualification. Reject unexpected binaries rather than selecting newest blindly. Verify online chain without unresolved errors for promotion.
3. Apply the pair to a fresh isolated staging payload, after restricted SQLite packaging and before executable tests, native inventory, SBOM/manifest and installer creation. Preserve the baseline; no modification to any user's installation.
4. Measure loaded DLL paths and SHA256 for each desktop/browser candidate. Run GUI/DPAPI, encrypted fixture upgrade/rollback, scheduled review, installer lifecycle and performance gates. Rebuild the manifest and evidence with actual selected source commit and DLL identities. Any mismatch fails qualification.
5. Independently verify the new artifacts, update the owner synthetic acceptance reference and run local disposable-account tests. Only after review of remaining native advisories and explicit owner authorization consider a single real-data manual route. Keep browser/network/provider automation and server containers separate.

The new runtime is technically qualified in the tested environment, but not integrated into the default Windows builds. No production approval, package signature, or external activity is implied.

## Owner licensing decision and no-cost alternatives

Reviewed December 15, 2026: Microsoft Visual Studio 2026 REDIST list (https://learn.microsoft.com/en-us/visualstudio/releases/2026/redistribution) expressly covers Community as well as other eligible editions, requires a validly licensed copy and applicable terms, excludes preview and debug_nonredist components, and allows eligible unmodified VC/redist files with the program. Official Community download https://visualstudio.microsoft.com/downloads/ identifies Community 2026 as free for individual developers; exact license terms are linked from https://visualstudio.microsoft.com/license-terms/. The owner must review the actual terms, establish eligibility and valid licensing, and confirm intended use/redistribution, including any applicable downstream terms and notices. No paid subscription required merely to pursue this route. Do not treat a generic project approval, GitHub-hosted Enterprise installation, or this document as acceptance of a Microsoft agreement or proof of the owner's entitlement. Record only a nonsecret owner-confirmed license edition, scope and review date, not credentials or keys. Current status: UNCONFIRMED; no app-local CRT promotion.

Alternative: Microsoft's deployment guidance https://learn.microsoft.com/en-us/cpp/windows/deployment-in-visual-cpp and https://learn.microsoft.com/en-us/cpp/windows/determining-which-dlls-to-redistribute recommends centrally serviced runtime libraries. A separately installed official x64 runtime from https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist/ may be appropriate for a future separately qualified build that omits app-local copies, subject to applicable terms. Do not redistribute the installer itself without entitlement; recipient obtains it directly from Microsoft. This would change the existing no-admin installation prerequisites and require actual loaded-path, architecture, minimum supported version, fresh machine missing-runtime refusal, install/rollback and compatibility tests. No system-runtime dependency or automatic download introduced now. Do not remove DLLs from current verified payloads or assume installing the redistributable changes their loader resolution. Centrally serviced deployment does not by itself resolve all statically linked or third-party redistributed runtime terms.

Application run 49596729244, desktop 49596729492 and optional browser 49596729354 all passed at dcf53ca, including named native compression inspection. This does not change legal or real-data approval. No runtime files or build behavior changed in this documentation update.
