# W04 — Complete User Application (implementation increment)
Date: 2026-12-10. Branch: main. Local single-user preview only. No public deployment, paid service, external AI provider or automatic applications.

## What is implemented
- Shared responsive shell: desktop navigation rail, mobile horizontal navigation, skip link, keyboard focus, reduced-motion rule, local CSS tokens and accessible semantic forms.
- Overview: saved/applied/interview/offer counts, recent records, profile completion indicator, source health and manual job entry/listing.
- Discovery: title/company/category search, geography, employment type, salary minimum filter (only comparable disclosed monthly ranges), sort by relevance or recency, saved searches and source credit.
- Saved jobs: unified saved records from manual imports and Himalayas live references. Compare two or three saved opportunities side by side.
- Application tracker: list and four-column Kanban views, explicit statuses, applied date, follow-up date, recruiter contact, offered salary/currency, private notes and status history.
- Application safety: opening the employer/source page does not change status. A user must confirm actual submission before moving to Applied or a later state.
- Profile and W03 matching remain integrated. Live listing cards show match evidence and unknowns; categories are never treated as mandatory requirements.
- Application assistant: local template-based cover letter, recruiter message and follow-up drafts from confirmed profile facts and user-entered achievements/motivation. Editable and downloadable as text.
- In-app follow-up reminders are opt-in. Settings store country, work mode, employment type preferences, time zone, reminder setting, quiet hours and daily/weekly summary preference.
- Workspace CSV export includes user-owned labels and tracker data; provider titles, descriptions and URLs are excluded.
- W02 legacy live tracker rows and manually imported jobs migrate additively into the W04 workspace tables. Existing source data and the old tracker are not deleted.

## Data boundaries
Tables added: saved_opportunities, applications, application_events, document_drafts, saved_searches, workspace_settings. Existing jobs, profile, profile_details, discovery_jobs, discovery_tracker remain in place. This is a local SQLite additive migration; no Neon/PostgreSQL migration and no production multi-tenant schema. Live opportunity records store only a SHA-256 provider reference and user-authored label in the W04 workspace. Active listing fields are resolved from the existing policy-controlled W02 cache. After expiry/revocation, the provider fields and apply link are not available in the W04 record; the user's label and application notes remain.

## Honest limitations / incomplete W04 acceptance
- The writing helper is deterministic and local, not an LLM-powered AI assistant. It uses only confirmed skills, roles, experience and user-entered text; it does not generate interview packs, ATS résumé rewrites or job-specific qualification analysis beyond W03.
- Notifications are local follow-up reminders only. No email/Telegram sending, saved-search alerts, daily/weekly digest scheduler, notification deduplication or immediate high-match alerts.
- Quiet hours, time zone and digest frequency are stored preferences for future delivery; they do not currently schedule, localize or suppress notifications.
- Country/work-mode/employment preferences are stored. The current Himalayas adapter is still Philippines-scoped; preferences are not yet a cross-source filtering engine.
- No multiple résumé versions, attachments, duplicate application detection, analytics suite, account login, tenant isolation or cloud sync.
- The current provider returns title/company/categories and structured fields, not full job descriptions. No missing description or requirement is invented.
- Existing legacy W02 tracker controls remain visible temporarily for backwards compatibility; the unified W04 tracker is the primary workspace.
- Real browser visual checks, responsive screenshots, keyboard/screen-reader audit, measured color contrast, and end-to-end tests in Chrome/Edge have not been performed. Route-level FastAPI tests and responsive stylesheet checks are not a substitute.
- SQLite schema is additive and local. Production PostgreSQL migration, authentication, encrypted storage, parser isolation, CSRF/session hardening, backups and data-subject workflows remain W05.
- No real CV should be uploaded until W05 privacy/security gates pass.

## Verification
W04 tests are in tests/test_workspace.py. Verified on commit 4d59d2c949880b13aeaacd90b8de53d4d61a9e08: GitHub Actions run 48552253793 completed successfully with 61 passed, 1 Starlette/httpx TestClient deprecation warning, 0 failures, in 1.89 seconds. The CI workflow now uses Node 24-compatible checkout v5 and setup-python v6; no Node 20 action warning appeared in this run. The existing W02/W03 tests remain in the suite. No live network request is made by W04 tests; Himalayas is represented by deterministic fixture transport. This verifies application routes and logic, not real-browser rendering or accessibility.

## Local run
From PowerShell in the repository:
1. Create the virtual environment: python -m venv .venv
2. Install dependencies: .\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
3. Run tests: .\.venv\Scripts\python.exe -m pytest -q
4. Start local server: .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
Open http://127.0.0.1:8000. Existing local database is additive; back it up before experimenting. Keep the server bound to 127.0.0.1. Use synthetic CVs and approved local provider configuration only.

## W04 acceptance hardening
- Added durable removal markers so legacy imports cannot recreate deleted workspace records; explicit re-save is supported without deleting original imports.
- Routed legacy status controls through the unified application tracker, preserving notes and requiring confirmation for submitted statuses. Legacy records are updated as compatibility mirrors.
- Escaped formula-like CSV cells. Follow-up date comparisons use the configured time zone.
- Added layout overflow safeguards, keyboard focus styling, and a browser test job with synthetic data, loopback-only requests, Chromium at four viewport widths, and screenshot artifacts. Browser results must be checked before claiming success. Full manual visual and screen-reader inspection remain separate gates.
- No external AI, email, Telegram, production services or real personal data enabled.
