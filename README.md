# Tindio Career

Private development repository for AI-powered job discovery and career intelligence. Local single-user preview; not production-ready. See `docs/MASTER_SPEC.md` and `docs/FOUNDATION.md` for the specification and remaining gates.

## Local setup (Windows PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000. Use synthetic resumes and permitted manual job links only. Do not expose this preview publicly: no multi-user authentication or encrypted storage. Live sources, AI providers and paid services are disabled.

## W02 discovery preview

Run `.\.venv\Scripts\python.exe -m app.discovery_cli demo` and visit `http://127.0.0.1:8000/discover`. Synthetic listings only. See [W02 implementation and remaining gates](docs/W02/IMPLEMENTATION.md). Live collection remains disabled.

## Local live discovery (opt-in)
See [W02 live integration](docs/W02/LIVE.md) for provider terms, enable/sync commands and remaining gates. No live activation by default.

## W03 local résumé intelligence
Visit `/profile/advanced` to review synthetic résumé extraction and confirm your profile, `/match` for a manually supplied job description, and `/discover/live` for locally ranked authorized job listings. No external AI. See [W03 implementation](docs/W03/IMPLEMENTATION.md). Run `python -m scripts.w03_evaluate` for the synthetic benchmark.

## W04 complete user application — local increment
See docs/W04/IMPLEMENTATION.md. The local preview now includes a responsive workspace shell, job filters and saved searches, saved opportunities, comparison, list/Kanban application tracking, application history, a local template writing assistant, in-app follow-up reminders, preferences and CSV export. This is not yet a complete production or AI-enabled release. Use synthetic CVs only and keep the server loopback-only.

W04 application implementation: 4d59d2c949880b13aeaacd90b8de53d4d61a9e08. Final CI: 61 passed, 1 dependency warning; see docs/W04/IMPLEMENTATION.md for the workflow link, verified scope and remaining limitations.

## W05 local safeguards
See [security and recovery runbook](docs/W05/SECURITY_AND_RECOVERY.md). For protected synthetic preview use `python -m scripts.local_protected`. Backup/restore tooling uses `python -m scripts.backup_local`. No public hosting, real CVs or PostgreSQL migration authorized yet.

W05 isolated PostgreSQL experiment: [schema, tenant tests and transition gates](docs/W05/POSTGRES_FOUNDATION.md). The running application still uses local SQLite; no production database has been provisioned.

W05 synthetic migration rehearsal: [scope and reconciliation](docs/W05/MIGRATION_REHEARSAL.md). Existing local app remains on SQLite; no actual data migration or deployment.

W05 isolated authentication foundation: [scope and remaining gates](docs/W05/AUTH_FOUNDATION.md). The synthetic harness is not a deployment entry point; existing local app unchanged.

W05 [PostgreSQL workspace integration](docs/W05/POSTGRES_WORKSPACE.md): authenticated synthetic JSON routes; existing HTML app remains local SQLite. No live cutover.

W05 [PostgreSQL visual workspace](docs/W05/POSTGRES_VISUAL.md) in isolated synthetic auth harness; no actual production cutover.

W05 [PostgreSQL discovery fixture](docs/W05/POSTGRES_DISCOVERY.md): fixture-only source catalog, policy checks, matching and save flow; no live collection or cloud deployment.

W05 PostgreSQL test workspace now supports résumé upload and explicit review/confirmation; no raw-file retention or real CV use until production security gates pass.

W05 [detail-verified Himalayas adapter](docs/W05/POSTGRES_LIVE_CANDIDATE.md): gated local PostgreSQL source candidate and bounded API verification; live disabled by default.

## Start the protected personal preview
See [W05 local personal preview runbook](docs/W05/PERSONAL_PREVIEW.md). The existing SQLite workspace now has a bounded opt-in verified-job refresh button in protected mode. Use synthetic profiles, never expose publicly, and verify encrypted recovery before upgrading. No PostgreSQL cutover or real user data authorized.

Optional external AI drafting and private summary notifications: [configuration and remaining gates](docs/W05/OPTIONAL_INTEGRATIONS.md). Disabled by default; no keys, billing or external sends in CI.

Configured Google sign-in candidate: [architecture and activation gates](docs/W05/CONFIGURED_AUTH.md). No provider credentials or hosting activated; separate staging factory, not a public production app.

## Consolidated handover
See [developer handover and deferred human-action checklist](docs/W05/DEVELOPER_HANDOVER.md). Schema preparation and configured personal source worker are explicit operator commands; no deployment or real data migration has occurred. `.env.example` lists configuration names only.

Configured PostgreSQL personal-owner optional AI and notification adapters plus explicit recovered-copy migration CLI are implemented. All external effects are disabled by default. See consolidated handover before any real data transfer.

Release security tools: [configured sandbox, encrypted PostgreSQL recovery and optional worker](docs/W05/RELEASE_SECURITY.md). All configured effects remain gated; no actual deployment.

Workspace enhancement details: [authorized imports, milestone reminders, match alerts and analytics](docs/W05/WORKSPACE_COMPLETION.md). Additional ATS formats are offline and permission-gated, not automated scraping.

Operational tools: `scripts.staging_preflight`, `scripts.provision_account`, `scripts.reconcile_source_state`, and `scripts.postgres_backup`. All setup, approvals, secrets and live acceptance remain deferred. No public release or hosted migration performed.

[Advanced discovery](docs/W05/ADVANCED_DISCOVERY.md): approved employer-board connectors and experimental local semantic matching. Off by default; no unauthorized collection.

Run `python -m scripts.w05_match_eval` for the authored learned/rule comparison and local timing. Not independent validation or production capacity proof.

## Final private release candidate
[Release instructions, audit scope, deferred setup and rollback](docs/RELEASE_CANDIDATE.md). GitHub Actions produces a private tracked-source package, runtime dependency snapshot and audit reports; verify both package and regression runs for the exact commit. Deploy examples are inert. No live services enabled. Do not deploy the synthetic auth harness.
