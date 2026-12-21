# Desktop security and failure review

December 21, 2026. Baseline 233233219353 and the phase review branches. Static inspection and synthetic tests only. No mailbox connection, personal records, live removal, penetration test or server deployment.

## Findings and tests

- Scheduled email approvals could be revoked during credential refresh while an earlier in-memory copy still authorized delivery. The saved-send guard now rereads authenticated approval state before refresh and during the existing approval, reservation and transport checks. Reconciliation starts from the latest approvals. The fake OAuth refresh test revokes permission and checks that no reservation or send occurs.
- Scheduled inbox handling previously checked enrollment at startup only. Recheck before connection, between messages, after fetching and before opening a reviewed link or recording a reply. The synthetic mailbox test disables enrollment during fetch.
- Windows desktop unlock and service enrollment use different locations and protection contexts. Interactive access cannot enroll unattended jobs. Windows account access remains sensitive. See [Microsoft DPAPI](https://learn.microsoft.com/en-us/windows/win32/api/dpapi/nf-dpapi-cryptprotectdata). Preserve recovery passphrases offline.
- Discovery, monthly rechecks and backup retention have separate proposed guards. Validate those PRs together before release. Optional operational backup metadata requires encrypted storage. Monthly exports disclose activity counts. Tray messages can appear on a shared display.
- Local filesystem checks and consent reads cannot provide a global transaction across programs. Concurrent writes can race. An operation already handed to a provider cannot be recalled. Keep a single scheduled instance and verify uncertain delivery manually. Compromised Windows accounts, unsigned release provenance and upstream changes remain outside this audit.

Compare the [OWASP authorization guidance](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html). Rerun the full offline suite plus release, dependency, public-route and isolated container gates when relevant. No gate exemptions or claims of production readiness.
