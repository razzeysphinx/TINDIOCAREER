# W05 PostgreSQL foundation — isolated experiment
Prior security/recovery commit 51f5b86 verified: 79 tests and browser job successful, run https://github.com/razzeysphinx/TINDIOCAREER/actions/runs/48558764312.

## Implementation
Versioned SQL 001_tenant_foundation.sql creates the career schema with 11 tenant-owned tables, explicit composite ownership keys and foreign keys, forced RLS, a transaction-local tenant context, and a separate identity mapping table inaccessible to the application role. Application role has no superuser, BYPASSRLS, schema creation, account provisioning or identity mapping permissions in CI. Application events allow insert/select only; delete via parent cascade. No live source caches, sync scheduling or commercial licensing enabled. The only provider reference is the opaque hash and user-authored label. All test data and credentials are synthetic; no hosted DB or new paid services.

Psycopg repository experiment implements profile read/save, manual import and dedup, saved/application creation, explicit confirmation for submitted status, status events, documents, deletion, and transaction-scoped tenant context. No web route is connected to this repository. SQL migration is a first versioned SQL file; Alembic integration and migration history/checksums, safe downgrade and repeatable deployment runner are pending. This is deliberately not an entire production schema. CI uses a fresh PostgreSQL 17 service and tests a real non-owner role. Local SQLite tests and browser checks remain unchanged.

## Identity and trust boundary
The custom GUC career.user_id is set by trusted application code after a future verified identity lookup, NOT by request body/query/header. RLS protects against missing tenant predicates and accidental cross-tenant access, not arbitrary SQL execution using a compromised application credential. Superusers and BYPASSRLS roles bypass RLS; never use these credentials for runtime. A separate trusted provisioning service must validate OIDC signature, issuer, audience, expiration, nonce/state and map (issuer,subject) to an internal UUID; never trust email or a client-supplied UUID. No identity provider chosen or connected; no production login/session code implemented. Require secure cookie sessions, CSRF, session rotation/revocation, TLS, rate limits, account deletion and endpoint-level IDOR tests before connecting to the web app. No database access from browser.

## Data migration mapping (design only, no actual import)
Local profile + profile_details -> profiles JSON (confirmed fields + version); profile_snapshots -> snapshots. jobs -> manual_jobs (scoped unique URL); saved_opportunities -> manual FK or opaque provider ref; applications -> applications with scoped FK; application_events and document_drafts -> child tables; saved_searches, workspace_settings and removal markers -> scoped tables. Legacy discovery_tracker rows must reconcile with unified saved records, never resurrect tombstones; preserve user labels and notes. Keep live policy disabled. discovery_jobs/cache must not be transferred; discovery_state/run quota/suspension state requires separate source admin schema and transfer policy before enabling connectors. Source licensing review required. Use deterministic legacy-to-UUID mapping scoped to a specific verified owner; preserve dates, compare counts and hashes, validate foreign keys, fail on any unsupported row or duplicate. Existing SQLite and recovered copy untouched, no dual write. Actual migration importer and dry-run reconciliation are next work, not claimed complete.

## Test and acceptance
Tests cover no tenant context, role privileges, profile isolation, transaction commit/rollback context reset, per-tenant dedup, cross-tenant reads/updates/deletes, foreign-key rejection, provider reference format, and cascade behavior. Check actual CI outcome before claiming success. Remaining gates: production PostgreSQL repository coverage of all routes, auth, source permissions, backup/recovery on target and actual operator DB, dependency audit, storage encryption, parser sandbox, load testing, external AI/notifications opt-in, manual accessibility audit, costs and approval. Public hosting remains blocked. No actual Neon connection.

References: https://www.postgresql.org/docs/17/ddl-rowsecurity.html ; https://www.postgresql.org/docs/17/functions-admin.html ; https://www.psycopg.org/psycopg3/docs/basic/transactions.html

## Synthetic migration implementation
See [MIGRATION_REHEARSAL.md](MIGRATION_REHEARSAL.md). The recovered-copy importer and CI-only reconciliation tests are added; production migration remains blocked. No real data or cloud target is supported.

## Authentication foundation
See [AUTH_FOUNDATION.md](AUTH_FOUNDATION.md). Synthetic signed identity verification, session and endpoint authorization harness added. No real OIDC provider or production login flow; app.main unchanged.

## Workspace repository extension
See [POSTGRES_WORKSPACE.md](POSTGRES_WORKSPACE.md) for expanded workspace operations and authenticated synthetic route coverage. Existing HTML app and source engine are still SQLite; no production cutover.
