# W02 — Job discovery implementation, fixture gate

Status: implementation increment; no live collection or production deployment. W01 research remains open as recorded in docs/W01.

## Delivered
- Local SQLite catalog in the existing database, isolated from manually managed jobs, schema created idempotently. Stable provider GUID, exact apply URL, source identity, expiry, update date (not posting date), salary and period, country/timezone evidence, categories (not mandatory skills).
- Default-deny policy: only Himalayas synthetic fixture mode is admitted. No live path from UI, CLI or sync policy. Other job sources disabled. No third-party data sharing or external AI.
- Search page budget (1–3), empty-page stop (not short page or totalCount), source/GUID dedup, expiry deletion, early closure recheck (404/410), safe partial sync, one-hour query cache, 12 requests/UTC day and five-second interval in engine, persistent lease, suspension on 401/403, Retry-After handling on 429, bounded cooldown on errors. No automatic retry. Local fixture health and run records.
- Fixed-host HTTPS GET candidate with restricted endpoint shape, encoded params, redirects/proxy discovery off, timeout and response cap. Not wired into live sync. Mock test only.
- Read-only /discover screen, explicit synthetic labels, PH geography filter, no real Apply links for fixtures. Existing manual tracker unchanged.
- CLI: `python -m app.discovery_cli demo` (synthetic; one page by default), `python -m app.discovery_cli status`. `--query python --pages 2` optional; fixture cooldown/cache shared across CLI runs. No secrets needed.

## Evidence rechecked 2026-12-10
https://himalayas.app/api and https://himalayas.app/docs/openapi.json — search endpoint, 1-based pages, short pages may not be final, provider GUID URL, country names and timezone offsets, salary period, expiry and per-job closure endpoint. API docs allow own-app integrations with visible source credit, unchanged applicationLink, no syndication to other boards and expired job removal. No real API request was made. Terms: https://himalayas.app/terms (general terms also apply; exact API license review/acceptance must be recorded before activation).

## Remaining activation gates
1. Record a reviewed and accepted source-specific policy (personal vs commercial, owner, evidence, review expiry, attribution, fields, retention, exact links, AI restrictions, quotas, change/kill switch). Current hard-deny live policy is intentional; no operator action can activate it in this release.
2. Review transport total wall-clock timeout, egress restrictions and URL handling in staging; verify live response schema using a small authorized smoke test. Do not turn fixtures into real vacancies.
3. Implement live-only catalog namespace and enforce permission checks before every read, fetch and storage operation, visible source attribution link and exact provider application link. Recheck open jobs before live display where practical and remove expired/closed data; set strict refresh/hide policy for unknown or stale records. Handle duplicate external links conservatively. Current dedup is provider GUID only, not cross-platform canonical dedup.
4. Add scheduled durable sync, actual policy registry (source approvals, expiration, tenant scopes, kill switch), per-source adapters, job versioning, integration with saved jobs and application tracking that survives catalog expiry without retaining prohibited content, and production Postgres migration. Current engine is explicitly invoked, not a background scheduler.
5. Keep fixture and real data separate; no real CVs until W05 security gates; benchmark matching and include unknown eligibility separately. PH compatibility is only source geography/timezone evidence. No paid deployment or automated application submission.

## QA
Tests cover policy denial, payload validation, exact links, PH geography, paging/caching, manual row preservation, expiry, quota, rate limit, access denial, timeout, invalid schema, lease, early closure, fixed-host request and discovery screen. Tests must pass on GitHub before marking this increment validated. No browser/device audit or real API smoke test claimed. W02 is not fully complete until live approval and remaining gates are met.
