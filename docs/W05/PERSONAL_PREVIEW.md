# W05 local personal preview — operational path
Use the existing protected local SQLite application, NOT the PostgreSQL test harness. This is a deliberate interim single-owner preview while production identity, migration and storage are pending. No new infrastructure, no dual writes, no changes to existing database on GitHub. Synthetic profiles only until storage and parser safety gates pass. Local password protection is not at-rest encryption; use an encrypted private disk, do not use shared PCs, tunnels or network binds.

## Windows PowerShell
From the existing TINDIOCAREER folder, stop any running application/worker. Preserve the existing database and make an encrypted backup plus isolated recovery as documented in SECURITY_AND_RECOVERY.md before upgrading. Then:
git pull --ff-only
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
Review https://himalayas.app/terms clause 113 and https://himalayas.app/api. If you accept the terms for your own personal use:
.\.venv\Scripts\python.exe -m app.discovery_cli enable-live --accept-terms
.\.venv\Scripts\python.exe -m scripts.local_protected
Enter a private password at prompts (20+ characters), username owner in browser. Open http://127.0.0.1:8000/profile/advanced, confirm a synthetic profile, then /discover/live and click Refresh verified jobs. No API key needed for quick test; source recommends free key for extended use. Key must remain private server-side. Do not paste any key into chat. Stop server with Ctrl+C. Disable policy if no longer wanted via python -m app.discovery_cli disable-live. Use same CAREER_DB path for every command. No automated startup, scheduling or external sending.

## Implemented safeguards
Refresh is authenticated protected-local POST + CSRF, default deny by policy. Generic Philippines search (one page, cache reused) and up to three ranked detail checks; skip known conflicts, never transmit résumé or personal queries. No unattended daemon. Shared 12-request UTC daily cap, five-second gap, retry/cooldown/suspension. Detail checks use correct live mode/lease; original application URL and attribution preserved, 15-minute detail freshness in protected mode. Old development/test mode still renders synthetic search results for compatibility; never use development mode with live real data. Revocation/re-acceptance fences pending requests, preserves quotas. Existing legacy data is preserved. Cached results may disappear quickly; do not continually click refresh or run both SQLite and PostgreSQL source loops. User must manually re-open original provider link and submit. No guaranteed qualification or availability.
PostgreSQL partial test profile bug: enforce complete confirmed profile schema on save, update old fixture tests to use confirm_profile. Prior CI 48572314658 had 28 pass + 1 failure in PostgreSQL; do not count that run as green. Latest regression verification required. Live API probe 48570748661 succeeded; no additional provider calls in this change. No real database migration, genuine AI, external notifications, or public deployment. This is not a full personal sensitive-data release. Real operator encrypted recovery and storage protection remain necessary. Full production parser sandbox, OIDC and Neon integration remain open.
