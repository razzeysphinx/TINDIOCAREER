# W01 — source compatibility and integration gates
Reviewed 2026-12-10. Source rights are project policy, not a legal opinion. Public documentation does not convey unlimited reuse rights. No live collection activated in W01. Default for unknown fields is unknown, not free/unlimited. All numeric limits must be rechecked at activation.

P = permitted with conditions; R = permission required; X = restricted direct automation absent explicit permission; U = unverified. The personal/commercial column refers to this intended automated discovery product, not ordinary human browsing. A documented employer API is not itself permission to aggregate unrelated employers. All source adapters are off until an approved policy record exists.

| Source | Method / auth | Personal / commercial | Cost / limits | Data & coverage | Storage/display obligations, next action | Evidence |
|---|---|---|---|---|---|---|
| Himalayas | public JSON GET; optional free bearer key | P/P | free; keyed 60/min, 10k/day; lower unkeyed limits unspecified | remote jobs; country/worldwide, role, timezone; guid, updated/expiry, apply link; 20 browse records/page | cache; visible source link; exact applicationLink; remove expired; only own sites/apps, no syndication or third-party feeds; verify live schema and AI transfer rights before use | https://himalayas.app/api ; https://himalayas.app/terms |
| Greenhouse | public Job Board GET; employer token | R/R | rate limited; exact quotas/cost unknown | employer-specific titles, locations, IDs, updated time, links, optional description | employer authorization for reuse/retention; do not call submit endpoint | https://docs.greenhouse.io/job-board.html |
| Lever | public Postings API; employer site slug | R/R | unknown | employer-specific posts, categories, apply links | confirm employer and provider rights; no application endpoint | https://github.com/lever/postings-api |
| Ashby | public Job Postings API; board slug | R/R | unknown | employer-specific posting, location, type, links | rights and retention approval | https://developers.ashbyhq.com/docs/public-job-posting-api |
| SmartRecruiters | Posting API; public postings | R/R | unknown | employer-specific postings | verify employer authorization and applicable API terms | https://developers.smartrecruiters.com/docs/posting-api |
| Recruitee | Careers Site API/feeds; employer subdomain | R/R | unknown | employer job offers | intended custom careers site; get authorization for aggregation | https://docs.recruitee.com/reference/intro-to-careers-site-api |
| Workable | account API, documented public published-jobs endpoints | R/R | unknown | employer published jobs | get employer rights; distinguish public vs authenticated scope | https://help.workable.com/hc/en-us/articles/115012771647-Using-the-Workable-API-to-create-a-careers-page |
| Teamtailor | candidate ATS | U/U | unknown | unknown | verify official docs and rights | https://www.teamtailor.com/ |
| Workday | candidate ATS | U/U | unknown | unknown | no undocumented internal endpoints | https://www.workday.com/ |
| BambooHR | candidate ATS | U/U | unknown | unknown | review employer permission | https://www.bamboohr.com/ |
| JazzHR | candidate ATS | U/U | unknown | unknown | verify feeds and terms | https://www.jazzhr.com/ |
| Breezy HR | candidate ATS | U/U | unknown | unknown | verify docs and rights | https://breezy.hr/ |
| Pinpoint | candidate ATS | U/U | unknown | unknown | verify docs and rights | https://www.pinpointhq.com/ |
| Personio | candidate ATS | U/U | unknown | unknown | verify docs and rights | https://www.personio.com/ |
| iCIMS | candidate ATS | U/U | unknown | unknown | verify docs and rights | https://www.icims.com/ |
| Oracle Recruiting | candidate ATS | U/U | unknown | unknown | verify docs and rights | https://www.oracle.com/human-capital-management/recruiting/ |
| LinkedIn | authorized partner or user link | X/X | partner unknown | broad global roles | no scraping or extraction extension; source links only with user initiation and permitted use | https://www.linkedin.com/legal/user-agreement |
| Indeed | express permission or partner integration | X/X | unknown | global/PH | no unauthorized scraping; robots conditional grant is not redistribution permission | https://www.indeed.com/legal |
| JobStreet | permission/SEEK API | X/X | unknown | PH/APAC | no direct automated collection; obtain documented permissions | https://ph.jobstreet.com/terms |
| OnlineJobs.ph | user link | U/U | unknown | Filipino online work | official jobseeker FAQ reviewed, automation rights not verified | https://tp.onlinejobs.ph/how/jobseeker |
| Glassdoor | human link, licensed partnership if available | U/U | unknown | reviews, jobs, salaries | no copying; obtain permission | https://www.glassdoor.com/ |
| Kalibrr | human link | U/U | unknown | regional jobs not verified in session | homepage inaccessible, no automation | https://www.kalibrr.com/ |
| Upwork | human link; API candidate | U/U | unknown | freelance contracts | verify approved scope, terms, API availability | https://www.upwork.com/ |
| Wellfound | human link | U/U | unknown | startup jobs | verify source rights | https://wellfound.com/ |
| FlexJobs | human link | U/U | unknown | flexible jobs | never access restricted membership content without authorization | https://www.flexjobs.com/ |
| ZipRecruiter | partner candidate | U/U | unknown | US focus | terms, region and partner rights required | https://www.ziprecruiter.com/ |
| Remote OK | JSON feed link | U/U | unknown | remote categories | verify feed terms/attribution before use | https://remoteok.com/ |
| We Work Remotely | public site; feed candidate | U/U | unknown | remote roles | verify feed terms and retention | https://weworkremotely.com/ |
| Remotive | public API/RSS | P/R | public feed delayed 24h; paid API quote | remote listings | link to Remotive and identify source; no third-party board syndication; cannot use listings to solicit signups/email to reveal them; seek paid/explicit rights for account-gated product | https://remotive.com/remote-jobs/api |
| Adzuna | registered API key | P/R | free evaluation tier, account limits; commercial agreement | region-dependent search | personal search listed; commercial trial only 14 days for evaluation, revenue product license; attribution | https://developer.adzuna.com/docs/terms_of_service |
| Jooble | REST API key per region | R/R | account limits/cost unknown | region-specific search | confirm PH key, rights, attribution, quotas and caching | https://help.jooble.org/en/support/solutions/articles/60001448238 |
| USAJOBS | API key / RSS, scope-specific | R/R | unknown | US federal, hiring paths | read service terms, citizenship/eligibility; defer | https://developer.usajobs.gov/ |
| PhilJobNet | government portal candidate | U/U | unknown | PH jobs; portal unavailable in session | seek authorized feed, no scraping | https://www.philjobnet.gov.ph/ |
| Brave Search | licensed search API | R/R | provider advertises free calls up to $20/mo; plan rights and unit rate must verify | indexed links, not full jobs feed | verify storage, AI processing and display rights; no automated visits to restricted results | https://brave.com/search/api/ |
| Google Jobs | structured data guidance, not feed | U/U | unknown | indexed jobs | use employer-permitted markup or licensed search links, no scraping search results | https://developers.google.com/search/docs/appearance/structured-data/job-posting |
| Employer-owned pages | signed/recorded permission; JSON-LD/RSS/XML | R/R | agreed quotas | employer geography and metadata | honor robots and terms; authorized host allowlist | employer-specific agreement |
| Job alert email | manually forwarded/pasted alert; scoped OAuth later | R/R | email provider quota unknown | user-specific alerts | user consent AND source/platform terms; private user-only data; no sharing, no auto-follow links; verify Gmail provider limited-use rules | source-specific terms and provider policy pending |
| Manual bookmarks | user-entered link and own notes | P/P | local $0 incremental | user-specific, all regions | no automated extraction; user must have rights to any imported text; private notes; HTTPS only | project policy |
| Licensed data vendor | contractual | R/R | quote | contract-defined | obtain provenance and explicit storage/processing/display rights; no claim based on vendor marketing | agreement required |

## First connector contract
Himalayas is the recommended first remote integration. Implement fixture tests and policy enforcement first. Before live GET, review current terms and document accepted policy, exact attribution and original applicationLink. Set a conservative local budget: at most 1 request/5 seconds and 12 requests/day without a key initially, stop on 401/403, honor 429 Retry-After, no bypass; configurable lower limit based on provider guidance. Cache at least one hour; poll small targeted search once or twice daily for initial personal use. Bounded pagination; incomplete results explicitly marked. Preserve guid, last updated timestamp (not original posting), expiry, exact apply link, source link, geography evidence. Delete expired source payloads, preserve private user-created tracker notes only when allowed. Never distribute jobs through an external feed or third-party aggregator. Do not send descriptions to external AI providers until onward-processing rights and privacy review are confirmed. Use local matching initially.

All source policies must record scope (personal/commercial, user/tenant/global), allowed fields, retention/expiry, attribution, link policy, AI processing, rate/quotas, review/expiry date, evidence URL and approver. Unknown means deny. Stop collection if permission expires, terms change or an access restriction occurs. Source health logs exclude secrets and resume data. No automatic applications. Source quality, price, exact quotas, freshness SLAs, coverage and commercial data licenses not verified for most entries; do not activate those sources.
