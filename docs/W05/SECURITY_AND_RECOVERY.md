# W05 — security and recovery increment (2026-12-10)
Baseline W04 564086f: 70 passing tests, 64 Chromium checks, https://github.com/razzeysphinx/TINDIOCAREER/actions/runs/48555850592.

## Current release decision
DENY public deployment and real sensitive résumé use. This is still a local single-owner preview. No production infrastructure or paid services created. Development mode remains the default for existing tests and synthetic data. Protected-local mode adds HTTP Basic owner authentication for the loopback launcher only; this is not a SaaS auth system. No TLS on loopback, no user signup, no sessions or per-user authorization. Do not expose behind a proxy, tunnel, or LAN bind. Production mode intentionally returns 503. No password in Git or command args; launcher prompts interactively. Basic credentials are cached by browsers; close the browser to end use; no logout implementation. In-process failure limiter is not distributed.

## Implemented controls
- Local host validation, same-origin/Fetch Metadata guard alongside existing form token, 6 MiB actual-body cap before multipart parse, 15-second body deadline, security headers including errors and downloads.
- Parsing moved to a separate child process with a 10-second wall timeout, restricted inherited environment, existing document size/ZIP/PDF limits, Linux CPU/address-space limits. This is NOT a sandbox: filesystem/network isolation, Windows resource quotas, malware scanning, distributed/process-wide request capacity controls, parser fuzzing remain required. Starlette may spool incoming multipart to temporary storage; no permanent original file retention is intended.
- SQLite online backup to memory, 64 MiB cap, Scrypt (N=131072,r=8,p=1), AES-256-GCM with random salt/nonce and authenticated version header; exclusive new file output. Source database not modified. Backup removes provider jobs/cache, vacuums removed bytes, disables live policy and clears leases while preserving quota/suspension state. Recovery authenticates before writing and checks SQLite integrity/foreign keys; rejects existing output and wrong/tampered passwords. No plaintext temporary backup file deliberately created; OS memory/swap protection is outside this implementation. Restored file is plaintext, store on an encrypted, access-controlled volume. Windows ACLs are not configured by POSIX mode bits. Never restore directly over the original. Backups contain private user-owned text; retention, offsite copies, deletion and actual recovery on operator device remain open.
- Only synthetic fixtures in CI; tests must pass before claiming verification.

## Local operator instructions (PowerShell)
1. Pull latest main and use Python 3.12 virtual environment; install requirements-dev.txt.
2. Stop the local app and sync worker before the operator recovery drill. Make a private directory outside any synced/shared folder, preferably on encrypted disk.
3. Run python -m scripts.backup_local create career.local.sqlite3 backups/career.tcbackup (create backups directory beforehand). Enter a unique strong passphrase at prompt, store separately in password manager.
4. Run python -m scripts.backup_local restore backups/career.tcbackup recovery/career-recovered.sqlite3 (create recovery directory first). Use a new output filename. Do not put original and recovered DBs into the same active application. Confirm user-owned counts, profile versions, applications, documents and provider disabled state in isolated recovery. Never manually enable the provider in recovery.
5. For local protected synthetic preview, python -m scripts.local_protected; open http://127.0.0.1:8000, username owner and prompted password. Do not use on a public or shared network. Existing direct uvicorn development mode is synthetic-only.
6. Retain original untouched; securely manage recovered plaintext and backup key. Actual user recovery has not been performed from this chat.

## PostgreSQL transition and deployment gates
Retain FastAPI modular monolith. W01 proposal: SQLAlchemy + Alembic + PostgreSQL (Neon candidate), one authoritative production database, no dual writes. Current direct SQLite SQL, PRAGMA, INSERT OR IGNORE, transaction and migration logic require explicit repository refactor. Do not merely change DATABASE_URL. Plan: inventory tables and ownership, map local data to one explicitly created owner UUID, develop migrations and tenant-scoped repositories, test on isolated PostgreSQL service with constraints and RLS as defense-in-depth using non-owner app role, verify tenant IDOR and transaction pool context, then rehearse read-only export/import and counts/checksums, source data excluded, provider disabled. Abort on mismatch. No provisioned Neon or migration has occurred.
Production auth: proven OIDC/session provider, server-generated opaque sessions and per-session CSRF, secure cookies, TLS, revocation, rate limits, account deletion/export, audit and retention. Select provider and verify terms before implementation; no homegrown multi-user password system.
Before deployment: real encrypted backup and isolated restore on target infrastructure, parser sandbox with no egress, dependency/security scans, tenant isolation, production secret management, source licensing review (local personal terms not automatically transferable), retention/deletion and Philippine privacy review, costs and explicit approval, browser/accessibility review, AI/notification consent and quotas. W01–W04 outstanding gates remain. No real CV until all privacy gates pass.

## References
OWASP File Upload and CSRF Prevention Cheat Sheets: https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html and https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html
Python 3.12 SQLite backup/serialize: https://docs.python.org/3.12/library/sqlite3.html
Cryptography AESGCM: https://cryptography.io/en/stable/hazmat/primitives/aead/

## Verification and regression correction
Initial commit 55ab159: 76 tests passed, including encrypted synthetic restore; Chromium failed on same-origin POST. The previous no-referrer policy caused a browser form Origin mismatch. Use same-origin referrer policy (no external referrer), continue rejecting null/cross-origin origins, and enforce loopback peer checks. Added parser process concurrency limit (two per app process), authentication throttling test and WAL backup recovery test. Check the new CI run before sign-off. The browser failure must not be counted as passed.

Previous correction verified on 51f5b86: 79 tests and Chromium job successful, run 48558764312. See POSTGRES_FOUNDATION.md for the isolated PostgreSQL foundation; no actual migration, auth provider or production deployment.
