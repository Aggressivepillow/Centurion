# Mailbox enrollment diagnostics

Enrollment checks token exchange, renewable authorization, TLS mailbox connectivity, read-only inbox access and encrypted storage. Fixed PG-MAIL-01, 02, 03, 04, 05 (app password rejected) and 06 error codes identify the failing stage without displaying raw provider errors, credentials, or traceback text. No scope, TLS or authorization checks relaxed. A failed enrollment is not automatically retried. Tests use injected synthetic failures. Live enrollment remains to be confirmed.
