# W01 — budget, risk and acceptance
Date: 2026-12-10. USD amounts are planning estimates, not provider quotes. PHP conversion uses an explicit illustrative planning rate of PHP 60/USD, not a live exchange rate. No paid service or deployment has been authorized or provisioned.

## Current vendor anchors
- Neon https://neon.com/pricing — free plan $0, 100 CU-hours and 1 GB storage per project, 5 GB egress at review; Launch usage-based, typical $15/mo, $0.106/CU-hour and $0.35/GB-month. Check at activation.
- Railway https://railway.com/pricing — free tier advertised, Hobby $5 minimum and Pro $20 minimum usage. CPU, RAM, egress and runtime drive actual bill; always-on workers may exceed credits. No automatic upgrades.
- Himalayas https://himalayas.app/api — free public API and free optional key; rates as source matrix.
- Brave https://brave.com/search/api/ — free calls up to $20/month advertised; optional search not in base cost, licensing not verified.
- OpenAI embedding model reference https://developers.openai.com/api/docs/models/text-embedding-3-small and guide https://developers.openai.com/api/docs/guides/embeddings — candidate only; text-embedding-3-small lists $0.02 per million input tokens (verified on 2026-12-10); generation model rates, data terms and provider comparisons remain pending. Generation rates below are planning assumptions.
- Vercel https://vercel.com/pricing — optional future frontend; validate commercial limits/prices before selection.

## Scenario model
Shared authorized catalog: assume 500/1000/2000/5000/10000 new or changed records daily, 30-day retained working set, 5 KB normalized metadata per record before indexing, 20 records per request idealized (pagination, rechecks and coverage add calls); source availability not guaranteed. One upload/user/month, 1 MB original if retained (default discarded). Optional AI 4 calls/user/month, 2,000 input + 500 output tokens/call; planning rates $0.50/$2 per million input/output, not vendor quote. 500 tokens/new job embeddings, $0.02 per million at the documented reference rate; local matching default. One weekly email/user if opted in; no production provider chosen. Egress assumptions 0.02 GB/user/mo plus 0.15/0.3/0.6/1.5/3 GB feed overhead. Model 30 days/month.
| Active users | New/changed per day | Ideal fetch/day | Catalog raw GB | Optional AI requests/mo | Embedding + AI estimate/mo | Infra/storage/email planning range/mo | Total planning USD/mo | PHP/mo at 60 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 local | 500 | 25 | 0.075 | 4 | 0.158 | $0–0 | $0 local default | 0 |
| 10 | 1000 | 50 | 0.15 | 40 | 0.38 | $0–15 | $0–16 | 0–960 |
| 100 | 2000 | 100 | 0.30 | 400 | 1.40 | $5–35 | $6–37 | 360–2220 |
| 1000 | 5000 | 250 | 0.75 | 4000 | 9.50 | $25–130 | $34–140 | 2040–8400 |
| 10000 | 10000 | 500 | 1.50 | 40000 | 83.00 | $150–900 | $233–983 | 13980–58980 |

Calculation: 30 * changed jobs * 500 / 1e6 * .02 + users*4*(2000*.50+500*2)/1e6. Raw catalog GB excludes indexes, versions, backups, vectors, users, logs; measure actual. Infra ranges are scenario allowances, not measured bills; include web, worker, DB, optional objects, delivery and bandwidth. License fees, taxes, engineering, domain, legal review, support and payment processing excluded. Search/AI optional and off; no claim feed will yield these volumes or actual provider prices. Initial personal use restrict to smaller targeted source sync, not mass fetch. Set zero-paid default and hard budget checks; confirm current plan and quotas, benchmark CPU/DB/egress before staging. Local development cost excludes device/electricity/internet.

## MVP and five workstreams
| Workstream | Scope / acceptance |
|---|---|
| W01 | Research inventory, architecture/ERD/API, budget model, design addendum, risks, test criteria. Outstanding: deep competitor testing, pricing/rights gaps and stack benchmarks; source gate can separately approve Himalayas fixture-first implementation. |
| W02 | Source policy registry default deny; adapter contracts, Himalayas fixture normalization and exact link/attribution; bounded queue, expiry, dedup, private scope, health; test 401/403 suspension, 429 Retry-After, malformed response, timeouts, partial sync, pagination; no live sync until policy verified. |
| W03 | Confirmed profile evidence, PDF/DOCX synthetic fixtures, evaluation corpus >=50 pairs, hard-conflict tests, explainable rank, optional semantic provider with budget/consent. |
| W04 | Responsive dashboard with real accessible controls, search filters, saved jobs, application event history, export/delete and notifications with opt-in; browser tests desktop/mobile, keyboard, empty/error/loading states. |
| W05 | Auth and data isolation, threat model, dependency review, parser sandbox, cost cap, verified backup/restore and migrations, staging smoke/E2E, permission and commercial launch review. No paid/public deployment until approved. |

## Risk register
| Risk | Severity | Mitigation / gate |
|---|---|---|
| Data rights or terms change | High | source policy expiry, re-review, kill switch, no unauthorized syndication |
| PH eligibility false positives | High | three-state eligibility, evidence, hard conflicts separate |
| Resume leak | High | synthetic-only preview; isolated parsing, auth, encryption, no raw logs, deletion |
| Malicious job content / SSRF | High | fixed hosts, validated HTTPS URLs, sanitized display, untrusted prompt data |
| Stale or missing listings | Medium | source expiry, timestamps, partial-sync distinction, no coverage guarantee |
| Unexpected bills | High | local default, budget cap, no paid plan, quotas and request metrics |
| Duplicate jobs / tracker loss | Medium | provenance, stable IDs, conservative merging, migration/restore tests |
| Lexical scoring misses context | Medium | reviewed profiles, semantic evaluation, evidence and uncertainty |
| API unavailable | Medium | source isolation, circuit breaker, manual fallback |
| Unverified competitor or open-source claims | Medium | pinned source review, license/security audits before reuse, no copied assets |
| Public preview exposure | High | loopback only, no public deployment before W05 |

## Status / handoff
W01 documentation baseline is delivered, but the full master-spec research gate is not closed: authenticated competitor UI, current subscription prices, complaints, all source rights/costs, legal opinion, dependency/license audit and provider benchmark remain incomplete. Do not claim W01 entirely passed. W02 fixture-first design/implementation is safe in parallel; enable live source only after source-specific acceptance gate and rechecked terms. No spend or deployment. Maintain existing CI and all functionality.
