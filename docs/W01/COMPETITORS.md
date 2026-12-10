# W01 — Competitor and ecosystem scan
Research date: 2026-12-10. Desk research of public pages, not authenticated product testing. No competitor internals or claimed coverage independently verified. Price unknown unless stated. The following 28 targets include three access-limited entries and ATS/government alternatives. Observed public marketing or documentation is evidence of advertised capabilities, not a test result.

| Product | Public evidence and business focus | Design/engineering takeaway | Source |
|---|---|---|---|
| LinkedIn | Professional network, jobs; unauthorized scraping prohibited | Link-only/authorized alerts, no crawler | https://www.linkedin.com/legal/user-agreement |
| Indeed | Broad jobs marketplace and employer integrations | Job alert/import workflow, no direct crawler | https://www.indeed.com/legal |
| JobStreet | SEEK regional marketplace; platform terms restrict automated collection | PH-first preferences; link-only | https://ph.jobstreet.com/terms |
| OnlineJobs.ph | Filipino online employment marketplace, worker FAQ | PH eligibility and work schedule, do not assume API | https://tp.onlinejobs.ph/how/jobseeker |
| Glassdoor | Reviews, pay and recommendation features | Display salary evidence and reasons, not copied review data | https://www.glassdoor.com/ |
| Kalibrr | Regional recruitment target; homepage unavailable in research tool | Verify before making feature/price claims | https://www.kalibrr.com/ |
| Upwork | Freelance marketplace target; homepage unavailable | Separate contracts from permanent jobs; no automation pending verification | https://www.upwork.com/ |
| Remote OK | Remote roles, categories, benefits, JSON feed link | Remote region + benefits labels; rights review | https://remoteok.com/ |
| We Work Remotely | Role categories and employment type; resume review/AI search advertised | Category and contract filters | https://weworkremotely.com/ |
| Wellfound | Startup recruiting, candidate-to-founder applications | Stage/industry as optional preference | https://wellfound.com/ |
| FlexJobs | Flexible work and screened-job positioning, subscription-oriented | Quality signals with evidence; no unsupported scam guarantees | https://www.flexjobs.com/ |
| Google Jobs | JobPosting structured-data guidelines for publishers | Normalize fields and expiration; not a jobs download API | https://developers.google.com/search/docs/appearance/structured-data/job-posting |
| ZipRecruiter | US-focused search and employer communication positioning | Application notes and follow-up | https://www.ziprecruiter.com/ |
| Adzuna | Job search/advert publishing API with licensing conditions | Source attribution and licensing control | https://developer.adzuna.com/docs/terms_of_service |
| Jooble | International search API; regional keys | Search scope per country; request licensing | https://help.jooble.org/en/support/solutions/articles/60000922689-how-to-connect-to-the-jooble-rest-api |
| Remotive | Remote job API and public RSS, delayed public feed | Freshness labels and opt-in gated license | https://remotive.com/remote-jobs/api |
| Himalayas | Remote listings/search API, career tools; permitted integrations under conditions | First recommended adapter; location/timezone filtering | https://himalayas.app/api |
| Jobright | Advertised matching, tailoring and autofill | Explain matches; manual application only | https://jobright.ai/tools/ai-job-apply |
| Simplify | Job matches, save/hide/apply, assisted forms | One-click save, show rationale, user control | https://help.simplify.jobs/articles/2166608-use-your-job-matches |
| Teal | Resume builder and tracking tools | Resume versions tied to applications | https://help.tealhq.com/en/collections/9568982-getting-started |
| Huntr | Tracker, resume and application packets; help page lists $40/mo Pro | Bundle relevant documents, explicit status | https://help.huntr.co/en/articles/10714568-plan-types-and-pricing |
| LoopCV | Automated job discovery/application and developer API advertised | Discovery only; reject automatic submission; data rights independently verify | https://www.loopcv.pro/developers/ |
| Sonara | Named competitor target; homepage unavailable, current service not verified | Do not assume active product | https://sonara.ai/ |
| Careerflow | Resume builder, job tracking, profile optimization | Unified workspace and explicit consent | https://www.careerflow.ai/ |
| USAJOBS | Official developer portal, search/RSS/export | Eligibility fields, US federal scope; not PH-first | https://developer.usajobs.gov/ |
| Greenhouse | Employer careers Job Board API | Stable source IDs, employer permission gate | https://docs.greenhouse.io/job-board.html |
| Lever | Public postings documentation | Employer-specific feeds, source-level boundaries | https://github.com/lever/postings-api |
| Ashby | Public postings API | Normalize provider metadata and apply link | https://developers.ashbyhq.com/docs/public-job-posting-api |

## Design and open-source references
- Reactive Resume: https://github.com/reactive-resume/reactive-resume — README describes resume editing, export, reviewable AI changes and application tracker; repository advertises MIT. Study workflow and privacy architecture; audit pinned revision, license notices, dependencies and security before copying anything.
- Lever official postings examples: https://github.com/lever/postings-api — documentation and request shape, not a grant to republish employer data.
- Himalayas official examples: https://github.com/Himalayas-App/remote-jobs-api — linked by provider API docs; check license and pinned revision before reuse.
- pgvector: https://github.com/pgvector/pgvector — vector search inside Postgres; evaluate exact vs approximate search, dimension, migration and indexing costs.
- FastAPI: https://github.com/fastapi/fastapi — retain existing Python web framework; no unnecessary rewrite.
- Four design references inspected at public repository level: https://github.com/nextlevelbuilder/ui-ux-pro-max-skill (design guidance), https://github.com/VoltAgent/awesome-design-md (documented design systems), https://github.com/pbakaus/impeccable (critique/audit), https://github.com/Leonxlnx/taste-skill (art direction and browser review). Use as research only; no assets copied; license and security audit before installing/importing any skill.

## Product opportunity
Lead with PH-eligible remote opportunities, visible source/freshness and salary provenance, a reviewable profile, explicit hard-requirement conflicts, and a manual application pipeline. Do not claim superiority, completeness, or hiring probability without benchmarks. Competitor coverage, pricing, authenticated UX, user complaints, internal aggregation strategies, and deeper code/dependency/security audits are incomplete. Obtain consent for further product trials where needed; never bypass paywalls. This is a directional scan, not the completed full competitor audit in the master specification.
