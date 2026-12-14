# v0.20.1 dependency remediation

GitHub Actions audit run 49194605028 reported 18 advisory entries affecting two resolved packages. The detailed logs repeat advisory IDs; there are nine distinct IDs in the reported list. Source: https://github.com/Aggressivepillow/privacy-guardian/actions/runs/49194605028 .

- cryptography 48.0.1: PYSEC-2026-3552, PYSEC-2026-3553, PYSEC-2026-3554. Highest reported patched minimum: 50.0.0.
- pip 25.0.1: PYSEC-2026-1795, PYSEC-2026-1796, PYSEC-2026-2875, PYSEC-2026-2876, PYSEC-2026-196, PYSEC-2026-3721. Highest reported patched minimum: 26.2.

The requirements constrain cryptography to >=50,<51; pip is upgraded to >=26.2,<27 in test/build/audit workflows, source launch scripts and Dockerfile before project dependencies are installed. The audit now records pip itself using freeze --all. No advisory exclusions or failure suppression. These minimums reflect reported fixes, not independently demonstrated compatibility or exploitability. Successful rerun required before declaring the findings remediated. Older artifacts and existing environments are not updated by this commit. Never use earlier pilot binaries for real personal data. Dependency audit coverage remains limited; the OS, browsers and bundled native libraries require separate validation.
