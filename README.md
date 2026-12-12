# TINDIOCAREER

Your private career workspace for résumé review, job discovery, manual applications, application tracking and document preparation.

**Release status:** tested private personal-use release candidate. The Windows quick start runs the protected local SQLite preview; the configured PostgreSQL workspace is a separate staging candidate with additional features. Neon, hosting, Google sign-in and external integrations have not been activated.

## Contents

- [Install on Windows](#install-on-windows)
- [Start the application](#start-the-application)
- [How to use TINDIOCAREER](#how-to-use-tindiocareer)
- [Optional live job discovery](#optional-live-job-discovery)
- [Daily use and updates](#daily-use-and-updates)
- [Troubleshooting](#troubleshooting)
- [Technical documentation](#technical-documentation)

## Install on Windows

Use synthetic résumés and test information only until real-data security and recovery acceptance is complete. Keep the application on your own computer; do not expose it through a public link, tunnel or LAN. You do not need a paid service, Google OAuth client, Neon database or API key to follow this quick start.

### 1. Install prerequisites

Install [Git for Windows](https://git-scm.com/download/win) and [Python 3.12](https://www.python.org/downloads/windows/) if needed. Include the Python launcher when available. Open a new regular Windows PowerShell window (administrator rights are not required). Check:

```powershell
git --version
py -3.12 --version
```

Both should print version numbers. If you only have the python command, verify that it runs Python 3.12 before substituting it for py -3.12.

### 2. Download the repository

Sign in with the GitHub account that has access to the private repository. Use a new folder so you do not overwrite an existing project or database:

```powershell
Set-Location $HOME
git clone https://github.com/razzeysphinx/TINDIOCAREER.git TINDIOCAREER-local-test
Set-Location TINDIOCAREER-local-test
```

If Git prompts for sign-in, complete the official GitHub authentication flow. If the test folder already exists, stop and inspect it or choose a different new folder name. Do not delete it. Alternatively, download the source ZIP from the repository's Code menu, extract it to a new folder, and open PowerShell in the extracted project root (the folder containing README.md and requirements-dev.txt). Use only one of these methods.

### 3. Create the Python environment and install dependencies

Run each command from the project root. There is no need to activate the virtual environment or change PowerShell's execution policy.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

### 4. Run local tests

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Check that there are no failures. PostgreSQL-specific tests may be skipped when the isolated test database is not configured; do not set a real database DSN to run these tests. Full release CI results are linked from the [release candidate documentation](docs/RELEASE_CANDIDATE.md). Stop and investigate installation or test failures before continuing.

### 5. Prepare a separate synthetic test database

In the same PowerShell session:

```powershell
$env:CAREER_DB = Join-Path (Get-Location) "career.test.sqlite3"
$env:CAREER_ENABLE_OPENAI = "no"
$env:CAREER_ENABLE_NOTIFICATIONS = "no"
$env:CAREER_ENABLE_CONFIGURED_SOURCE = "no"
$env:CAREER_ENABLE_AUTHORIZED_ATS = "no"
.\.venv\Scripts\python.exe -m app.discovery_cli disable-live
.\.venv\Scripts\python.exe -m app.discovery_cli demo
```

Use a different unused test filename if career.test.sqlite3 already holds important information. The disable-live command removes cached live listings for the selected database; run it only against the intended synthetic test database. Demo creates synthetic listings and makes no provider requests. Keep all optional integrations off for the initial test.

## Start the application

Run the protected launcher (not the unprotected development server):

```powershell
.\.venv\Scripts\python.exe -m scripts.local_protected
```

Enter a unique private password of 20–256 characters, then confirm it. PowerShell does not display characters while you type a password; this is normal. Do not share the password.

When the server starts, leave the PowerShell window open and visit [http://127.0.0.1:8000](http://127.0.0.1:8000) in your browser. Sign in as:

- Username: **owner**
- Password: the password you just entered

The browser may cache these local HTTP Basic credentials. Close the browser when finished. The local preview has no multi-user login or TLS and does not encrypt its database at rest.

## How to use TINDIOCAREER

### 1. Create a test résumé

Use Notepad to create a file named sample-resume.txt containing fictional information, for example:

```text
Sample Test User
Data Analyst
Python, SQL, Excel, reporting
3 years of experience
Target role: Data Analyst
```

Open [Professional profile](http://127.0.0.1:8000/profile/advanced). Upload the synthetic file (PDF, DOCX or TXT, up to 5 MiB). Review suggested skills, roles and experience, edit any incorrect details and confirm the profile. Scanned documents requiring OCR are not supported. Confirmed structured profiles are saved; original résumé files are not permanently retained.

### 2. Explore jobs and match your profile

Open [Synthetic discovery](http://127.0.0.1:8000/discover) to view demo listings. These are fictional examples, not real vacancies. Use [Match requirements](http://127.0.0.1:8000/match) to review a synthetic job description, confirm its requirements and estimate relevance. Matching scores are not hiring probabilities or proof of eligibility.

To practice saving a job, open the [Dashboard](http://127.0.0.1:8000/) and use the manual job form. Example:

| Field | Test value |
| --- | --- |
| Job title | Data Analyst |
| Company | Synthetic Example |
| Location | Remote |
| Original HTTPS job link | https://example.test/data-analyst |
| Skills | Python, SQL, Excel |

The example.test address is a fictional placeholder, not a real employer website. Click Save manual job. Add another distinct synthetic job link if you want to test comparisons.

### 3. Manage opportunities and applications

- [Saved opportunities](http://127.0.0.1:8000/saved): review records and compare two or three selected jobs.
- [Application tracker](http://127.0.0.1:8000/applications): switch between list and board views, open a record, edit notes, set a follow-up date and save changes. Use synthetic statuses while testing. In real use, mark Applied only after you have actually submitted the application yourself.
- [Application assistant](http://127.0.0.1:8000/assistant): enter fictional role/company details and generate editable local drafts. Review, save and download them. No external AI key is needed for local templates. TINDIOCAREER does not send applications.
- [Settings](http://127.0.0.1:8000/settings): set preferences, enable in-app reminders and export workspace CSV.
- [Notifications](http://127.0.0.1:8000/notifications): review due follow-ups. Email and Telegram delivery are not needed for the local test.
- [Profile versions](http://127.0.0.1:8000/profile/versions): save named confirmed-profile snapshots and restore a version only after reviewing the confirmation.

### 4. Check persistence

Stop the server with Ctrl+C in PowerShell, then start it again using the same database path and protected launcher. Confirm your synthetic profile, saved jobs and application notes are still present. Do not delete the database to restart.

## Optional live job discovery

Skip this until the offline test passes and you explicitly approve personal live access. Review the [Himalayas API documentation](https://himalayas.app/api) and [terms](https://himalayas.app/terms). Use the same private test database and keep your résumé synthetic. Stop the server before changing the policy.

If you accept the applicable terms for your own personal use:

```powershell
.\.venv\Scripts\python.exe -m app.discovery_cli enable-live --accept-terms
.\.venv\Scripts\python.exe -m scripts.local_protected
```

Open [Live discovery](http://127.0.0.1:8000/discover/live) and select Refresh verified jobs. The protected preview performs a generic Philippines search and up to three individual vacancy checks, subject to conservative request limits. Résumé content is not sent to Himalayas. Results can be empty and detail confirmation becomes stale after 15 minutes. Do not repeatedly refresh to bypass quotas. Use the original application link and apply manually; check current eligibility and availability independently.

To turn live access off, stop the server and run:

```powershell
.\.venv\Scripts\python.exe -m app.discovery_cli disable-live
```

This clears cached provider data for the selected database. See the [personal preview runbook](docs/W05/PERSONAL_PREVIEW.md) for details. Additional configured PostgreSQL employer-board connectors require their own documented permissions and separate setup.

## Daily use and updates

To restart later, open PowerShell in your project root, set the same CAREER_DB environment variable used previously and run the protected launcher. For the test clone:

```powershell
Set-Location "$HOME\TINDIOCAREER-local-test"
$env:CAREER_DB = Join-Path (Get-Location) "career.test.sqlite3"
.\.venv\Scripts\python.exe -m scripts.local_protected
```

Stop with Ctrl+C. Before updating an existing database, follow the [encrypted backup and isolated recovery guide](docs/W05/SECURITY_AND_RECOVERY.md). Preserve the original database. After verified recovery, stop all processes, review local changes with git status, and for a Git clone use git pull --ff-only, reinstall dependencies and rerun tests. Do not force-reset local changes. ZIP installations should be updated in a separate folder after backup. Do not commit .env files, passwords, API keys, résumés or databases to GitHub.

## Troubleshooting

| Problem | What to do |
| --- | --- |
| Git is not recognized | Install Git for Windows and reopen PowerShell. |
| Python 3.12 is not found | Install Python 3.12 and check py -3.12 --version again. |
| Script execution is disabled | Use the explicit .venv\Scripts\python.exe commands above; activation is not required. |
| Module not found | Check you are in the correct project root and reinstall requirements using the virtual-environment Python. |
| Password input seems blank | Type the password normally; the terminal intentionally hides it. |
| Cannot access private repo | Check your GitHub sign-in and repository permissions. Never paste access tokens into chat. |
| Port 8000 already in use | Stop the previous local server. Do not terminate an unknown process blindly. |
| Browser cannot connect | Confirm the protected server is still running and use http://127.0.0.1:8000. |
| 401 or 429 on sign-in | Verify username owner and password; wait for the local rate limit to clear after repeated failures. |
| Demo discovery has no listings | Check the selected database path and run the demo command with that same path while the server is stopped. |
| Live discovery has no results | Check accepted policy, filters, detail freshness and source cooldown. Do not bypass access restrictions. |

## Technical documentation

For future configured staging, migration, security and launch, use the [consolidated release candidate guide](docs/RELEASE_CANDIDATE.md) and [developer handover](docs/W05/DEVELOPER_HANDOVER.md). Do not launch the synthetic PostgreSQL authentication harness publicly. The local preview is not the complete PostgreSQL staging interface, and actual hosting, authentication, data recovery, source permissions and final acceptance remain separate operator tasks.

The development history and technical links below are retained for maintainers. Older checkpoints describe their own historical scope; use the protected quick start above for current local installation.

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
