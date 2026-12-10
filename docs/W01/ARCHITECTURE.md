# W01 — technical architecture decision draft
Date: 2026-12-10. Preserve current local FastAPI preview. No Neon, cloud service, authentication provider, AI provider or production migrations provisioned. Proposal subject to benchmark and implementation gates.

## Stack decisions
- Retain Python 3.12/FastAPI, pypdf and python-docx. Existing code and CI justify continuity. Isolate parsers in bounded subprocess before real CV use; verify licenses and dependencies. Use server-rendered HTML and progressive enhancement for personal MVP; evaluate Next.js/TypeScript + Tailwind/shadcn only after UI complexity demands separate frontend. Alternative Django integrates admin/auth but rewrite cost outweighs initial need.
- Local SQLite only for existing preview, then SQLAlchemy/Alembic + PostgreSQL (Neon candidate) as sole production source of truth. Test migrations on local Postgres; never dual-write SQLite and Neon. pgvector only after evaluation; no separate vector DB. PostgreSQL full-text search first. Postgres-backed durable task queue, dedicated worker when needed; no Redis initially.
- Provider-neutral embedding interface: local TF-IDF baseline; compare sentence-transformers CPU model, OpenAI embeddings, Claude/Gemini generation for optional explanations only. Check licenses and data processing terms before downloading or transmitting data. Model choice and actual latency/accuracy not yet benchmarked. No paid calls by default.
- Local development, then private Railway staging if cost/security gates met. Vercel optional for future separate Next.js frontend; verify commercial eligibility. GitHub Actions CI. Auth via proven OIDC or server session library after review; no homemade password storage. Private object storage only if user explicitly chooses to retain files; default ephemeral parse and discard.

```mermaid
flowchart TD
  U[User] --> UI[Same-origin dashboard]
  UI --> API[FastAPI modular monolith]
  API --> P[Profile and consent]
  P --> PARSE[Bounded parser]
  API --> T[Manual application tracker]
  API --> M[Matching and eligibility]
  W[Scheduled worker] --> G[Source policy gate]
  G --> A[Approved adapters]
  A --> N[Normalize and deduplicate]
  N --> DB[(Single PostgreSQL database)]
  P --> DB
  T --> DB
  M --> DB
  M --> UI
  UI --> L[Original permitted apply link]
```

## Proposed logical ERD
```mermaid
erDiagram
 USERS ||--o{ RESUMES : owns
 USERS ||--o{ PROFILES : owns
 RESUMES ||--o{ PROFILES : informs
 USERS ||--o{ PREFERENCES : sets
 SOURCES ||--o{ POLICIES : governs
 SOURCES ||--o{ JOB_RECORDS : publishes
 COMPANIES ||--o{ JOBS : lists
 JOBS ||--o{ JOB_RECORDS : maps
 JOB_RECORDS ||--o{ JOB_VERSIONS : changes
 JOBS ||--o{ MATCHES : ranks
 PROFILES ||--o{ MATCHES : receives
 USERS ||--o{ APPLICATIONS : tracks
 JOBS ||--o{ APPLICATIONS : relates
 APPLICATIONS ||--o{ APPLICATION_EVENTS : records
 USERS ||--o{ NOTIFICATIONS : receives
 SOURCES ||--o{ SYNC_RUNS : records
 USERS ||--o{ AUDIT_EVENTS : owns
```

Tables and constraints (UUIDs unless noted):
users(id, auth_subject unique, created_at, deleted_at); resumes(id, user_id, version, optional private_object_key, expires_at, sha256); profiles(id, user_id, resume_id, version, confirmed_at, skill_evidence_json, experience_json); preferences(id, user_id, countries, work_modes, salary_currency, salary_min, schedule, excluded_terms, version).
sources(id, slug unique, enabled default false, health); policies(id, source_id, scope, allowed_fields, retention, expires_at, rate_limit, attribution, link_policy, ai_allowed default false, evidence_url, reviewed_at, approver); companies(id, normalized_name, verified_domain nullable); jobs(id, company_id, title, normalized_location, work_mode, eligibility_state, first_seen, last_seen); job_records(id, job_id, source_id, external_id, scope, owner_user_id nullable, exact_apply_url, source_url, source_updated_at, expires_at, last_verified_at, status, policy_id, content_hash, unique source+external_id+scope key with NULL-safe uniqueness); job_versions(id, record_id, hash, allowed_payload, fetched_at, expires_at); skills(id, normalized_name); job_skills(job_id, skill_id, evidence, mandatory nullable); profile_skills(profile_id, skill_id, evidence, confirmed); matches(profile_id, job_id, model_version, score nullable, reasons, gaps, eligibility, confidence, unique profile+job+model+preference version); saved_jobs(user_id, job_id, unique pair); applications(id, user_id, job_id nullable, private title snapshot if permitted, status, notes, created_at); application_events(id, application_id, user_id, status, occurred_at); notifications(id, user_id, event_key unique per user, delivery_state); sync_runs(id, source_id, status, counts, cursor, next_attempt, lease_until); usage_events(id, scope, provider, units, cost_estimate, timestamp); audit_events(id, actor, action, entity, timestamp, safe_metadata); search_history and subscriptions deferred but logical entities planned. Foreign keys, unique constraints, tenant-scoped queries, server-enforced ownership and row-level policies defense in depth. Source data isolation: private email/manual records never visible across users; a global record may only contain fields from explicitly reusable sources. Dedup clusters do not propagate restricted source text or links. Delete expired source payloads and vectors; keep user-authored application notes separately subject to policy.

## API contracts (proposed, not implemented)
POST /api/v1/resumes (multipart, 5 MiB, ephemeral) -> extraction draft; POST /profiles/{id}/confirm -> confirmed version; GET/PATCH /preferences; GET /jobs?query=&country=&work_mode=&cursor= -> permitted records, source links, uncertainty; GET /jobs/{id} -> provenance and allowed description; GET /matches?profile_id=&cursor= -> evidence and model version; POST /saved-jobs; DELETE /saved-jobs/{id}; POST /applications -> explicit user action; PATCH /applications/{id}/status -> append event; GET /sources/status -> safe summary; POST /admin/sources/{id}/sync -> authorized queue, no user URL fetch; PATCH /admin/sources/{id}/policy -> audited, default deny; GET /me/export; DELETE /me. For all: validation, same-origin CSRF where cookies used, bounded paging, tenant authorization, typed errors, no raw sensitive logging. Idempotency keys for mutations and sync tasks. No submit-to-employer endpoint.

## Discovery and matching design
1. Source policy check before network and again before storing/displaying. Fixed HTTPS host, bounded response and timeouts, validate schema, sanitized text, external IDs, expiry, exact apply URL and provenance. No arbitrary user-provided URLs fetched by server.
2. Exact dedup by source+external ID; cross-source cluster only by verified canonical employer requisition or high-confidence title/company/location fingerprint. Keep ambiguous listings separate. Partial sync never marks unseen jobs expired.
3. Filter user exclusions, verified geographic and mandatory requirements. Eligibility = confirmed eligible / known conflict / unknown. Missing values are unknown, never positive by default. Keep exploratory results separate.
4. Candidate retrieval from PostgreSQL FTS and structured fields; evaluate local semantic similarity; deduplicate and shortlist. Provisional score weighted 35% skills, 25% role/semantic similarity, 15% seniority/experience, 15% preferences, 10% domain. Use only supported evidence; report coverage and unknowns separately. Known mandatory conflict cannot rank as strong match. Never imply hiring probability. Record matching version and profile version; user-adjustable weights later.
5. Optional LLM on consented minimized evidence, only if policy permits. No external content instructions executed, no fabricated credentials. Test against labeled synthetic CV/job pairs, report precision@10 and hard-conflict false positives, compare to lexical baseline. Suggested initial gate: zero known hard-conflict strong recommendations on fixture set and improved precision@10, target sample >=50 pairs; no claims of real-world accuracy yet.

## User journey
Onboard -> upload synthetic CV -> review extracted profile -> set PH/remote preferences -> discover -> inspect why/unknowns -> save -> open exact source-authorized link -> manually confirm applied -> track interviews/notes. Never mark applied on link click. Empty/no-source/offline states show next action. Optional drafting, reminders and notifications after core workflow.
## Target folders (incremental)
app/{api,domain,services,sources,storage,security,templates,static}; migrations/; tests/{unit,integration,fixtures,e2e}; docs/W01/; .github/workflows/. Move existing modules only with tested compatibility. No big-bang refactor.
## Security and privacy
Review Philippine DPA https://privacy.gov.ph/DATA-PRIVACY-ACT/ and rights https://privacy.gov.ph/data-subject-rights/. Identify controller/processor, purpose, lawful basis, notice, retention, access/correction/deletion, incident handling, cross-border processor terms. Legal review before commercial launch. Real resume gate: parser isolation (no external network, CPU/memory/time/size limits, ZIP/PDF checks), TLS, encryption at rest, least-privilege DB roles, scoped auth, tenant isolation tests, secure sessions, CSRF, XSS protection, outbound allowlists/SSRF defenses, no secrets in git/logs, rate limiting, dependency scanning, backup/restore with tested deletion policy. Treat all fetched HTML/LLM input as untrusted. No automatic job applications. Existing preview stays loopback only with synthetic data.
