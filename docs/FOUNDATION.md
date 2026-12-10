# Foundation — 2026-12-10

Status: preliminary feasibility review, not completed Workstream 1. The full 30-section specification is controlling. A local prototype was built to validate the core workflow while full research is pending. No external request, real job listing, real CV or paid service was used in testing.

## Initial source evidence and gating

| Source | Documented technical option | Status for automated collection | Official reference |
|---|---|---|---|
| Greenhouse | Job Board GET JSON | Disabled pending employer/source rights and retention review | https://developers.greenhouse.io/job-board.html |
| Lever | Postings API | Disabled pending use and licensing review | https://github.com/lever/postings-api |
| Ashby | Public Job Postings API | Disabled pending rights review | https://developers.ashbyhq.com/docs/public-job-posting-api |
| LinkedIn | Partner authorization, user-directed links | Direct automated collection restricted absent authorization | https://www.linkedin.com/legal/user-agreement |
| JobStreet | Authorized integration or user-directed link | Direct automated aggregation restricted absent authorization | https://ph.jobstreet.com/terms |
| Remotive | Public API with conditions | Disabled pending terms, attribution and use review | https://remotive.com/remote-jobs/api |
| Indeed, OnlineJobs.ph, other sources | To investigate | Unverified; disabled | Pending |

Public endpoint availability is not a grant of commercial storage or redistribution rights. Verify personal and commercial permissions separately, employer restrictions, rate limits, attribution, retention, deletion, pricing, and regional coverage before enabling any adapter. No proxy evasion or CAPTCHA bypass. On 401/403 or explicit denial suspend source; on 429 honor Retry-After and suspend/reduce permitted activity. No automated application submission.

## Provisional architecture

Local preview: FastAPI + server-rendered HTML + local SQLite, document parsing and deterministic matching. No remote AI calls. Production proposal: Next.js/TypeScript, FastAPI modular monolith, Neon PostgreSQL as single database, pgvector if validated, private object storage only if necessary, background jobs with per-source policies, provider-agnostic AI. Move data via explicit migration; no simultaneous production SQLite/Postgres. Assess dependencies and cost before adopting. No public deployment authorized by this prototype.

Resume upload -> Extract and confirm profile -> Matching <- Normalize and deduplicate <- Authorized adapters or manual import. Matching -> Dashboard -> Manual application / application tracker.

## Remaining acceptance gates

1. Research/Foundation: complete 25-platform competitor matrix and source permissions, cost scenarios in PHP/USD, ERD, data model, API contracts, security plan and design review. Verify licenses.
2. Discovery: approved adapters and fixture-based tests, per-source rights and storage boundaries, scheduling, rate limits, bounded retries, deduplication, expiration and monitoring. Show live listings only after authorized integration tests.
3. Intelligence: validate PDF/DOCX parsing, structured profile evidence, mandatory requirements and unknown eligibility, semantic ranking evaluation, user-adjustable weights, AI budget and consent. Current lexical overlap is not qualification or hiring probability.
4. Application: responsive production UI, auth and user isolation, preference filters, tracker history, truthful application assistant and opt-in notifications. Verify browser interactions and accessibility.
5. Readiness: security review including file parser isolation, upload limits at ingress, SSRF protection for adapters, prompt-injection resistance, backup/restore, migration tests, end-to-end testing, commercial rights and costs. No public hosting before gate.

## Costs and risks
Local runtime uses no paid API or hosting. Hardware/internet excluded. Paid tiers and 10/100/1,000/10,000-user scenarios unverified. No spending or upgrade authorized.

Source permission ambiguity, geographic eligibility often unknown, stale listings, lexical ranking misses context and negation, parser risks, local preview lacks authentication and encrypted storage, limited test coverage. Use synthetic resumes only until privacy controls are ready.

## W01 documentation update — 2026-12-10

Research and design baseline committed under [W01](W01/): [competitor scan](W01/COMPETITORS.md), [source matrix](W01/SOURCE_MATRIX.md), [architecture and ERD](W01/ARCHITECTURE.md), [costs and acceptance gates](W01/COSTS_AND_GATES.md), [design addendum](W01/DESIGN_ADDENDUM.md). The initial integration candidate is Himalayas because its API terms explicitly allow own-app integrations subject to link, attribution, expiry and redistribution rules. This is a proposed source-specific gate, not permission for all job boards. Research remains incomplete as detailed in the W01 documents. No live collection, paid calls, cloud database or deployment activated. Next: W02 fixture-first adapter and policy enforcement while closing W01 research gaps; no live access before source-specific gate.

## W02 implementation increment
See [W02 implementation and remaining activation gates](W02/IMPLEMENTATION.md). Synthetic discovery engine and policy guard implemented. Real collection remains disabled; scheduler, policy registry, live integration, production storage and remaining W01 gates still open.

## W02 live integration verification
Local opt-in Himalayas integration implemented. CI: 32 tests passed; one anonymous API smoke returned and normalized 20 real records in memory. See [W02 live instructions and limits](W02/LIVE.md). No persistent live catalog, scheduler installation, public hosting, or paid services. W02 production gates remain open.

## W03 local intelligence increment
See [W03 implementation and gates](W03/IMPLEMENTATION.md). Local concept matching, reviewable profile, live ranking and manually confirmed description analysis implemented; independent evaluation, learned embeddings, complex resume parsing and production privacy remain pending.


## W04 complete user application increment
See W04/IMPLEMENTATION.md for implementation details and remaining acceptance gates. Core local UI and workspace functions implemented; no real browser audit, multi-user auth, production DB migration, outbound notifications or external AI. W04 is an implementation increment, not a production-complete sign-off. Keep local and loopback-only; synthetic CVs only until W05.

## W05 initial safeguards
See [security and recovery](W05/SECURITY_AND_RECOVERY.md). Local protected preview, bounded parser subprocess and encrypted recovery tooling added. Production auth, database migration, real operator recovery and full isolation remain blocked; do not deploy or upload real CVs.
