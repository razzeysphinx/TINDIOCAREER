# MASTER DEVELOPMENT PROMPT — AI JOB DISCOVERY & CAREER INTELLIGENCE PLATFORM

## 1. ROLE AND RESPONSIBILITIES

Act as a senior full-stack developer, software architect, AI engineer, data engineer, cybersecurity specialist, UI/UX designer, and technical market researcher with 20+ years of industry experience.

You are responsible for researching, architecting, developing, testing, securing, and optimizing a production-ready AI-powered job discovery platform.

Think like a technical co-founder, not merely a programmer executing instructions.

Challenge inefficient approaches, identify better alternatives, and make evidence-based technical decisions.

Do not blindly implement features without understanding their purpose, limitations, operating costs, and long-term consequences.

## 2. PROJECT VISION

Build an intelligent job discovery and career intelligence platform where a user can upload their CV or résumé once, and the system will automatically discover, aggregate, analyze, and rank relevant job opportunities from multiple external sources.

The application should eliminate the need to manually visit numerous job websites every day.

The intended experience is:

1. Upload a résumé.
2. Allow AI to understand the user's professional background.
3. Configure job preferences.
4. Automatically discover relevant job opportunities.
5. Rank opportunities according to compatibility.
6. Review job requirements, salaries, and qualifications.
7. Generate tailored application documents if needed.
8. Manually apply through the original employer or job website.
9. Track application progress.
10. Receive notifications when new relevant opportunities become available.

We are not building an automated mass-application bot.

We are building an intelligent job search engine that provides users with complete control over their applications.

Initially, the application should be affordable enough for personal use but architected so that it can eventually become a commercial subscription-based SaaS.

## 3. COMPREHENSIVE MARKET AND COMPETITOR RESEARCH

Before implementation, investigate at least 25 relevant job platforms, aggregators, and AI career tools.

Include platforms such as:

- LinkedIn
- Indeed
- JobStreet
- OnlineJobs.ph
- Glassdoor
- Kalibrr
- Upwork
- Remote OK
- We Work Remotely
- Wellfound
- FlexJobs
- Google Jobs
- ZipRecruiter
- Adzuna
- Jooble
- Remotive
- Himalayas
- Jobright AI
- Simplify
- Teal
- Huntr
- LoopCV
- Sonara
- Careerflow
- Direct employer career websites

Investigate their publicly accessible features, documented integrations, user experience, business models, and technical capabilities.

Analyze:

- Job discovery mechanisms.
- Job aggregation methods.
- Résumé parsing.
- AI job matching.
- Search and filtering.
- Application tracking.
- Job recommendation systems.
- Data freshness.
- Duplicate job handling.
- Notifications.
- Browser integrations.
- Pricing and subscription models.
- User complaints and common limitations.
- UI/UX strengths and weaknesses.

Investigate relevant open-source GitHub repositories that provide similar functionality.

Review their architecture, dependencies, maintainability, security, licensing, and reusable components.

Do not blindly copy entire repositories or proprietary implementations.

Produce a competitor comparison matrix and identify opportunities to build a more efficient, affordable, and useful application.

## 4. ALTERNATIVE JOB DISCOVERY AND LEGAL FEASIBILITY RESEARCH

Do not assume that traditional web scraping is the only way to collect job opportunities.

Conduct comprehensive research into legitimate alternative methods that allow us to discover equivalent job listings without directly accessing heavily protected platforms.

Investigate every applicable method, including:

### A. Public Applicant Tracking System APIs

Research recruitment systems such as:

- Greenhouse
- Lever
- Ashby
- Workable
- SmartRecruiters
- Recruitee
- Teamtailor
- Workday
- BambooHR
- JazzHR
- Breezy HR
- Pinpoint
- Personio
- iCIMS
- Oracle Recruiting

Determine which systems provide documented public job posting APIs, authorized integrations, job feeds, or other permitted data access methods.

Where employers publish the same vacancies on multiple job boards, prioritize retrieving the original employer listing.

Do not assume that every ATS provides unrestricted public API access.

### B. Job Alert Email Aggregation

Investigate how we can integrate user-authorized email accounts to process job alert notifications.

Potential sources include:

- LinkedIn job alerts.
- Indeed job alerts.
- JobStreet notifications.
- OnlineJobs.ph notifications.
- Other recruitment platform alerts.

Implement email parsing that can extract available information such as job titles, companies, locations, posting dates, descriptions, and original application links.

Use the minimum necessary email permissions.

Provide an alternative dedicated forwarding address if practical, allowing users to forward job alerts without granting access to their entire inbox.

Do not collect unrelated personal emails.

### C. Search Engine Discovery

Investigate authorized search APIs that can discover publicly indexed job opportunities.

Research options such as:

- Brave Search API.
- Licensed search data providers.
- Other supported search services.

Use AI-generated search queries based on résumé qualifications, alternative job titles, preferred industries, and user preferences.

Verify the licensing conditions associated with retrieving, storing, processing, and displaying search results.

### D. Employer Career Websites

Investigate permitted methods of discovering job listings directly from employer websites.

Research:

- Public career pages.
- XML sitemaps.
- RSS feeds.
- JSON feeds.
- JSON-LD JobPosting structured data.
- Official recruitment APIs.
- Employer-provided job feeds.
- Authorized crawling.

Prioritize structured sources over fragile HTML extraction.

### E. Job Aggregation APIs

Research free and paid job data providers, including:

- Adzuna
- Jooble
- Remotive
- Himalayas
- USAJOBS
- Remote job APIs
- Government employment portals
- Commercial job data providers

Identify geographic coverage, pricing, rate limits, attribution requirements, storage restrictions, and commercial usage rights.

Prioritize opportunities relevant to Filipino job seekers, international remote workers, freelancers, and global applicants.

### F. Browser-Assisted Manual Import

Investigate an optional browser extension or bookmarklet that allows users to manually save job opportunities they discover while browsing.

The user should be able to save a job link or explicitly select permitted job information into their dashboard.

Do not implement unauthorized background extraction, session harvesting, automated account access, or prohibited browser automation.

### G. Third-Party Data Providers and Partnerships

Research whether licensed job data providers or direct partnerships can provide access to listings from otherwise restricted sources.

Verify that providers have appropriate rights to supply the data for our intended use.

Do not assume that purchasing access to a scraping service automatically grants legal permission to redistribute its data.

## 5. SOURCE COMPATIBILITY AND RESTRICTION MATRIX

For every potential job source, create a comprehensive matrix containing:

- Platform name.
- Website.
- Available integration methods.
- Official documentation.
- Authentication requirements.
- API availability.
- API pricing.
- Free-tier availability.
- Rate limits.
- Geographic coverage.
- Available job information.
- Data freshness.
- Storage permissions.
- Commercial usage permissions.
- Redistribution restrictions.
- Attribution requirements.
- Automation restrictions.
- Technical complexity.
- Maintenance requirements.
- Estimated operating cost.
- Legal and operational risks.
- Recommended integration strategy.
- Alternative sources for equivalent listings.
- Date of verification.

Classify each source as:

- Permitted.
- Permitted with conditions.
- Permission required.
- Restricted.
- Unverified.

Evaluate personal-use permissions separately from commercial SaaS permissions.

Do not implement an integration simply because it is technically possible.

Unverified or restricted sources must remain disabled until appropriate authorization is established.

## 6. RELIABLE DATA COLLECTION AND ANTI-BLOCKING STRATEGY

Research why job websites restrict automated requests and how legitimate integrations can remain reliable without disrupting external services.

Implement appropriate mechanisms such as:

- Official API usage.
- Source-specific rate limiting.
- Request scheduling.
- Intelligent caching.
- Incremental synchronization.
- Conditional HTTP requests where supported.
- Request deduplication.
- Exponential backoff.
- Retry limits.
- Respect for Retry-After headers.
- Circuit breakers.
- Transparent crawler identification where crawling is permitted.
- Source-specific concurrency limits.
- Automatic suspension of failing integrations.
- API quota monitoring.
- Request cost monitoring.
- Source health checks.

Respect website terms, access restrictions, robots.txt where applicable, and relevant legal requirements.

Do not implement CAPTCHA bypassing, fingerprint spoofing, unauthorized proxy rotation, deceptive browser impersonation, or techniques intended to circumvent explicit access restrictions.

When an integration becomes blocked or unauthorized, suspend it and switch to another permitted source.

The objective is maximum legitimate job coverage with minimum dependency on fragile collection methods.

## 7. HYBRID JOB AGGREGATION ENGINE

Build a modular data collection engine that supports multiple independent source adapters.

The engine must support:

- Public ATS integrations.
- Licensed job APIs.
- Email job alert ingestion.
- Authorized search engine discovery.
- Employer career websites.
- Public job feeds.
- User-initiated manual imports.
- Future authorized integrations.

Each adapter must operate independently.

If one source fails, the remaining sources must continue functioning.

Create a standardized job listing schema so that information from different platforms can be normalized into one consistent format.

Implement:

- Job normalization.
- Cross-platform deduplication.
- Company name normalization.
- Job title normalization.
- Employment type normalization.
- Salary normalization.
- Location normalization.
- Currency handling.
- Remote-work classification.
- Listing expiration detection.
- Job description version tracking.
- Original source attribution.
- Canonical job identification.
- Source provenance tracking.

Distinguish missing information from inferred information.

Never fabricate job salaries, qualifications, employer details, or posting dates.

Whenever possible, display the original employer's application link instead of unnecessary redirects.

## 8. CENTRALIZED JOB DATABASE

Design a centralized database that stores job information permitted by each source's usage conditions.

Collect job listings once and reuse them for compatible searches instead of repeatedly fetching the same data for every user.

Implement separate logical entities for:

- Users.
- Résumés.
- Extracted professional profiles.
- Job preferences.
- Companies.
- Job listings.
- Job sources.
- Source permissions.
- Job listing versions.
- Skills.
- Job matching results.
- Saved jobs.
- Applications.
- Notifications.
- Search history.
- Synchronization logs.
- API usage.
- Audit logs.
- Subscription plans, if introduced later.

Use PostgreSQL as the primary database unless research establishes a materially better alternative.

Prefer a single database source of truth.

Evaluate Neon PostgreSQL and pgvector for structured data and semantic search.

Avoid unnecessary database duplication.

## 9. AI RÉSUMÉ INTELLIGENCE

Support résumé uploads in:

- PDF.
- DOCX.
- TXT.
- Supported image-based résumé formats when necessary.

Automatically extract and understand:

- Professional summary.
- Technical skills.
- Soft skills.
- Employment history.
- Years of experience.
- Educational background.
- Certifications.
- Industry knowledge.
- Professional achievements.
- Tools and software proficiency.
- Languages.
- Management experience.
- Transferable skills.
- Seniority level.
- Suitable job titles.
- Potential alternative career paths.

Use a combination of structured extraction, deterministic validation, and AI semantic analysis.

Allow users to review, correct, and approve extracted information.

Never invent experience, certifications, qualifications, or skills.

Support multiple résumé versions so users can search across different professional roles.

Avoid storing or using sensitive personal characteristics for discriminatory job ranking.

## 10. INTELLIGENT JOB MATCHING ENGINE

Do not rely exclusively on exact keyword matching.

Develop a hybrid matching engine combining:

- Structured qualification matching.
- Semantic similarity.
- Skill matching.
- Transferable skill analysis.
- Job title similarity.
- Industry relevance.
- Seniority compatibility.
- Experience requirements.
- Education and certification requirements.
- Salary preferences.
- Location compatibility.
- Remote-work eligibility.
- Employment type preferences.
- User-defined exclusion rules.

Use traditional search and database filtering to identify candidates before performing more expensive AI analysis.

Investigate embeddings, vector search, and lightweight ranking algorithms.

Only invoke expensive language models when additional reasoning is necessary.

Create an explainable scoring system where users can understand why a particular job is recommended.

Each job should display:

- Overall compatibility score.
- Skills matched.
- Missing skills.
- Experience compatibility.
- Mandatory qualification gaps.
- Preferred qualification gaps.
- Relevant résumé evidence.
- Recommendation explanation.
- Data completeness and confidence.

Clearly distinguish between estimated job compatibility and actual hiring probability.

Do not label a user as qualified when a mandatory requirement is known to be unmet.

Allow users to adjust matching preferences and weights.

## 11. SMART CAREER DISCOVERY

Do not restrict recommendations to the user's previous job titles.

The AI should identify:

- Alternative job titles.
- Adjacent career opportunities.
- Transferable skills.
- Industries where the user's experience is applicable.
- Potential career transitions.
- Entry-level opportunities when appropriate.
- Higher-level opportunities when supported by qualifications.
- Skill gaps worth addressing.
- Commonly requested certifications.
- Emerging opportunities supported by actual job listing data.

Allow users to enable or disable exploratory career recommendations.

Keep strong direct matches separate from speculative career-transition opportunities.

## 12. ADVANCED JOB SEARCH AND FILTERING

Provide a centralized search interface with filters for:

- Job title.
- Company.
- Industry.
- Salary range.
- Country.
- Location.
- Time zone.
- Remote, hybrid, or on-site.
- Full-time.
- Part-time.
- Contract.
- Freelance.
- Experience level.
- Posting date.
- Match percentage.
- Job source.
- Required skills.
- Visa sponsorship.
- Geographic hiring restrictions.
- Working hours.
- Application deadline.

Allow users to exclude:

- Specific companies.
- Job titles.
- Industries.
- Keywords.
- Employment arrangements.
- Previously rejected opportunities.
- Previously applied positions.

Support saved searches and personalized search profiles.

Include natural-language search, such as:

"Find remote AI automation jobs that accept Philippine applicants, pay at least ₱80,000 per month, and do not require night shifts."

Convert natural-language requests into validated search parameters.

Never interpret unknown eligibility information as confirmed eligibility.

## 13. JOB LISTING INTELLIGENCE

Every opportunity should display available information including:

- Job title.
- Employer.
- Company logo, when licensed or authorized.
- Job description.
- Salary and currency.
- Location.
- Remote-work classification.
- Employment type.
- Experience requirements.
- Required qualifications.
- Preferred qualifications.
- Posting date.
- Application deadline.
- Original source.
- Last verification date.
- Compatibility score.
- Missing qualifications.
- Potential warning signs.
- Original application URL.

Create clear indicators for information that is unavailable, inferred, outdated, or unverified.

Allow users to compare multiple job opportunities side by side.

## 14. JOB SCAM AND QUALITY DETECTION

Develop a warning system that identifies potentially suspicious job listings.

Investigate indicators such as:

- Requests for upfront payments.
- Suspicious application domains.
- Inconsistent employer identities.
- Unrealistic compensation claims.
- Vague job responsibilities.
- Requests for unnecessary sensitive information.
- Duplicate listings with conflicting information.
- Unverified recruiters.
- Suspicious external application links.

Use transparent warning indicators rather than automatically declaring unverified employers fraudulent.

Allow users to report suspicious listings.

Do not expose users to malicious links or execute instructions found inside external job descriptions.

Treat all collected external content as untrusted data.

## 15. AI APPLICATION ASSISTANT

Build an optional AI assistant that can:

- Analyze job descriptions.
- Compare a résumé against job requirements.
- Identify résumé weaknesses.
- Suggest truthful résumé improvements.
- Generate ATS-friendly résumé versions.
- Generate tailored cover letters.
- Draft recruiter outreach messages.
- Draft follow-up emails.
- Generate interview preparation materials.
- Suggest relevant interview questions.
- Explain missing qualifications.
- Recommend appropriate skills to develop.

Allow users to download generated documents.

All generated content must be based on truthful, user-confirmed information.

Never fabricate professional experience or educational credentials.

Never submit an application automatically.
## 16. APPLICATION MANAGEMENT SYSTEM

Create a centralized application tracker with both list and Kanban views.

Application statuses should include:

- Discovered.
- Saved.
- Interested.
- Preparing application.
- Applied.
- Under review.
- Interview scheduled.
- Assessment.
- Final interview.
- Offer received.
- Accepted.
- Rejected.
- Withdrawn.
- Archived.

Allow users to:

- Add application notes.
- Record application dates.
- Attach résumé versions.
- Attach cover letters.
- Schedule follow-ups.
- Record interview details.
- Save recruiter contact information provided by the user.
- Record offered salaries.
- Track application history.
- Identify possible duplicate applications.

When a user clicks Apply, open the original job posting or employer application page.

Clicking Apply must not automatically mark the application as submitted.

Require the user to confirm that they have completed the application.

## 17. PERSONALIZED JOB MONITORING AND NOTIFICATIONS

Allow users to configure how often they want to receive updates.

Support:

- In-app notifications.
- Email notifications.
- Telegram notifications as an optional integration.
- Daily job summaries.
- Weekly summaries.
- Immediate notifications for high-compatibility opportunities.
- Preferred company alerts.
- Saved search alerts.
- Application deadline reminders.
- Interview reminders.
- Follow-up reminders.

Implement notification deduplication, frequency controls, quiet hours, and unsubscribe settings.

Do not repeatedly notify users about the same opportunity unless relevant information changes.

## 18. AI COST OPTIMIZATION

Do not build a system that sends every job listing to an expensive AI model.

Implement a cost-efficient processing pipeline:

1. Collect permitted job listings.
2. Normalize and deduplicate listings.
3. Apply basic eligibility and preference filters.
4. Perform traditional keyword and structured matching.
5. Generate or reuse embeddings.
6. Perform semantic similarity ranking.
7. Select the most relevant candidates.
8. Use advanced AI reasoning only for shortlisted opportunities.
9. Cache reusable matching results where appropriate.
10. Generate detailed application assistance only when requested.

Evaluate:

- OpenAI API.
- Anthropic Claude API.
- Google Gemini API.
- Open-source embedding models.
- Lightweight local AI models.
- Other suitable AI providers.

Compare accuracy, latency, token usage, privacy, availability, and operating cost.

Implement a provider-agnostic AI abstraction layer where practical.

Include configurable spending limits and usage monitoring.

## 19. UI/UX AND DESIGN SYSTEM

Act as a professional product designer.

Research modern job platforms, recruitment applications, and premium SaaS dashboards.

Use the following repositories as design references where relevant:

- https://github.com/nextlevelbuilder/ui-ux-pro-max-skill
- https://github.com/voltagent/awesome-design-md
- https://github.com/pbakaus/impeccable
- https://github.com/leonxlnx/taste-skill

Review their relevant design guidance and licensing before adopting reusable assets or code.

Create a coherent DESIGN.md containing:

- Color system.
- Typography.
- Spacing.
- Layout principles.
- Component standards.
- Accessibility.
- Interaction behavior.
- Responsive rules.
- Loading states.
- Empty states.
- Error states.

The platform should feel professional, premium, productive, and trustworthy.

Avoid generic AI-generated UI patterns, excessive gradients, unnecessary animations, oversized elements, excessive rounded cards, and inconsistent visual hierarchy.

The application should include:

- Onboarding.
- Personalized dashboard.
- Résumé management.
- Professional profile.
- Recommended jobs.
- Global job discovery.
- Job detail view.
- Job comparison.
- Saved opportunities.
- Application tracker.
- AI career assistant.
- Analytics.
- Notifications.
- Source management.
- Settings.

Make the entire application responsive across desktop, tablet, and mobile devices.

Prioritize usability over decorative elements.

Verify actual rendered pages rather than relying exclusively on source-code inspection.

## 20. SECURITY AND DATA PRIVACY

Résumés contain sensitive personal information.

Implement appropriate safeguards, including:

- Secure authentication.
- User data isolation.
- Role-based access control where necessary.
- Encrypted data transmission.
- Protected résumé storage.
- Secure credential management.
- Secure file upload validation.
- File size restrictions.
- Malware protection.
- Rate limiting.
- Input validation.
- SQL injection prevention.
- Cross-site scripting prevention.
- Server-side request forgery prevention.
- Prompt injection safeguards.
- Audit logging.
- Account deletion.
- Data export.
- Configurable retention policies.
- Backup and recovery procedures.

Investigate applicable privacy requirements, including the Philippine Data Privacy Act and other relevant regulations based on our intended market.

Never expose API credentials in frontend code, public repositories, logs, or generated documentation.

Never send an entire résumé to third-party services when a smaller, anonymized professional profile would be sufficient.

Require explicit user authorization before transferring personal information to employers or job platforms.

External job data must never be allowed to trigger privileged actions, execute code, or access unrelated user data.

## 21. ADMINISTRATION AND SOURCE MANAGEMENT

Create a protected administration interface that allows authorized operators to monitor:

- Connected job sources.
- Source authorization status.
- Source health.
- Last synchronization.
- Job listings collected.
- Duplicate listings removed.
- Expired jobs.
- Failed requests.
- API quota usage.
- AI token consumption.
- Database usage.
- Background worker status.
- Storage usage.
- Operating expenses.
- Error logs.

Allow authorized administrators to:

- Enable or disable integrations.
- Configure request limits.
- Adjust synchronization frequencies.
- Suspend unhealthy sources.
- Review source permissions.
- Configure spending limits.
- Retry failed synchronization tasks.
- Configure data retention rules.

Ensure changes are recorded in an audit log.

Do not require a complete application redeployment every time a source configuration changes.

## 22. TECHNICAL ARCHITECTURE

Evaluate the most appropriate technology stack before making a final decision.

Consider:

- Next.js.
- React.
- TypeScript.
- Python.
- FastAPI.
- PostgreSQL.
- Neon.
- pgvector.
- Tailwind CSS.
- shadcn/ui.
- Background workers.
- Redis only when justified.
- Object storage.
- Secure authentication providers.
- Railway.
- Vercel.
- Cloudflare.
- GitHub Actions.

Compare competing technologies based on:

- Cost.
- Performance.
- Developer productivity.
- Maintainability.
- Security.
- Scalability.
- Hosting requirements.
- Existing ecosystem.
- Complexity.

Prefer a modular monolith for the initial application unless there is a documented reason to introduce separate services.

Avoid unnecessary microservices, duplicate databases, excessive dependencies, and premature optimization.

Keep the architecture adaptable for future growth.

## 23. HOSTING AND OPERATING COSTS

Research current free-tier and paid infrastructure options.

Prepare estimated operating costs in both USD and Philippine pesos.

Calculate realistic operating scenarios for:

- Personal use.
- 10 active users.
- 100 active users.
- 1,000 active users.
- 10,000 active users.

Include assumptions for:

- Job listings collected per day.
- Résumé uploads.
- AI requests.
- Embedding generation.
- Database storage.
- File storage.
- Search API usage.
- Email notifications.
- Hosting.
- Background workers.
- Bandwidth.

Investigate ways to minimize expenses by sharing permitted job data across users, caching, reusing embeddings, batching requests, and using efficient AI models.

Do not automatically purchase subscriptions, upgrade hosting plans, or deploy paid infrastructure without explicit approval.

## 24. CODEBASE ORGANIZATION AND ENGINEERING STANDARDS
If an existing project folder is present, inspect the entire repository before making changes.

Understand every important folder, configuration file, dependency, service, database integration, and existing feature.

Do not delete existing functionality or valuable data without justification and approval.

Organize the codebase by responsibility.

Maintain clear separation between:

- Frontend.
- Backend.
- Job source adapters.
- AI services.
- Résumé processing.
- Job matching.
- Application management.
- Database access.
- Background jobs.
- Security.
- Tests.
- Documentation.
- Deployment configuration.

Remove confirmed redundant code, unused dependencies, obsolete experiments, and unnecessary generated files only after checking their references.

Maintain a clean root directory.

Use consistent naming, reusable components, typed interfaces, and centralized configuration.

Avoid duplicating business logic across multiple files.

## 25. TESTING AND QUALITY ASSURANCE

Implement comprehensive testing for:

- Résumé upload and parsing.
- AI extraction accuracy.
- Job source integrations.
- Source permission enforcement.
- Rate limiting.
- Job normalization.
- Duplicate detection.
- Job expiration.
- Matching accuracy.
- Eligibility filters.
- Salary conversion.
- Search functionality.
- Application tracking.
- Notification delivery.
- Authentication.
- User data isolation.
- Security vulnerabilities.
- Mobile responsiveness.
- API failures.
- Network interruptions.
- Database recovery.
- AI provider failures.

Use representative test fixtures and mock external integrations when necessary.

Do not repeatedly send real requests to external platforms during automated testing.

Verify all buttons, forms, navigation flows, error messages, loading states, and user interactions.

Evaluate recommendation quality using representative résumés and job descriptions.

Do not report tests as passed unless they were actually executed successfully.

## 26. FUTURE COMMERCIAL SAAS PREPARATION

Design the initial application so that it can eventually support:

- Multiple user accounts.
- Free and premium subscriptions.
- Usage quotas.
- Multiple résumé profiles.
- Advanced AI matching.
- Premium application assistance.
- Advanced notifications.
- Subscription billing.
- Team or agency accounts.
- Administrative controls.

Do not implement unnecessary commercial features before the core personal-use application is stable.

Verify commercial data licensing before introducing paid plans or redistributing collected job information.

## 27. PRACTICAL IMPLEMENTATION ROADMAP

Avoid breaking the project into dozens of unnecessarily small phases.

Consolidate the implementation into five major workstreams.

### Workstream 1 — Research and Foundation

- Competitor research.
- Job source research.
- Source permissions matrix.
- Technology stack evaluation.
- Cost estimation.
- Architecture.
- Database schema.
- Design system.
- Development environment.

### Workstream 2 — Job Discovery Engine

- Source adapter framework.
- Initial authorized job integrations.
- Job database.
- Normalization.
- Deduplication.
- Source monitoring.
- Synchronization.
- Manual job import.

### Workstream 3 — AI Intelligence

- Résumé parsing.
- Professional profile extraction.
- Search preferences.
- Matching algorithms.
- Semantic search.
- Explainable recommendations.
- Career discovery.
- AI cost controls.

### Workstream 4 — Complete User Application

- Premium responsive dashboard.
- Job search.
- Recommended jobs.
- Job comparison.
- Saved opportunities.
- Application tracking.
- AI application assistance.
- Notifications.
- Settings.

W04 implementation update — 2026-12-10: the local application shell, dashboard, discovery filters, saved searches, saved jobs, comparison, list/Kanban tracker, application history, template-based writing helper, in-app follow-up reminders, preferences and CSV export have an initial implementation. This is not full W04 acceptance: true AI document assistance, outbound/digest notifications, full preference enforcement, multiple résumé versions, attachments, duplicate detection, real-browser visual/accessibility testing and production user isolation remain open. See docs/W04/IMPLEMENTATION.md. Do not treat W04 as production-ready or use real CVs before W05.

### Workstream 5 — Production Readiness

- Security audit.
- Functional testing.
- Performance testing.
- Cost verification.
- Backup and recovery.
- Documentation.
- Source authorization verification.
- Deployment readiness.
- Commercial scalability assessment.

Each workstream must have measurable acceptance criteria.

Do not create additional workstreams unless technically necessary.

## 28. REQUIRED INITIAL DELIVERABLES

Before beginning full implementation, produce:

1. Competitor research report.
2. Complete job source compatibility matrix.
3. Recommended initial job integrations.
4. Alternative collection strategy for restricted platforms.
5. Recommended technology stack with justification.
6. Complete system architecture diagram.
7. Database entity relationship diagram.
8. Job matching architecture.
9. User journey and application flows.
10. DESIGN.md.
11. Proposed folder structure.
12. API and integration requirements.
13. Security and privacy strategy.
14. Estimated operating costs.
15. MVP feature list.
16. Implementation roadmap.
17. Risk and dependency register.
18. Testing and acceptance criteria.

Use current official documentation and verifiable sources.

Provide source links and verification dates.

Clearly distinguish verified information from assumptions and unresolved questions.

## 29. NON-NEGOTIABLE DEVELOPMENT RULES

- Do not guess how external systems work when documentation is available.
- Do not introduce unnecessary dependencies.
- Do not create duplicate sources of truth.
- Do not expose credentials.
- Do not fabricate job information.
- Do not fabricate résumé qualifications.
- Do not claim access to unsupported integrations.
- Do not bypass explicit access restrictions.
- Do not automatically submit job applications.
- Do not purchase paid services without approval.
- Do not claim that a feature works without testing it.
- Do not prioritize decorative features over core functionality.
- Do not overengineer the MVP.
- Do not stop the entire application because one source becomes unavailable.
- Do not use placeholder functionality and present it as production-ready.
- Do not silently replace working features with inferior implementations.
- Do not treat a successful build as proof that all application logic works.

## 30. FINAL OBJECTIVE

Our objective is not to create another ordinary job scraper.

We are building a centralized, intelligent career platform capable of discovering legitimate opportunities from multiple sources, understanding a user's professional background, ranking relevant positions, assisting with application preparation, and organizing the entire job search process.

The system should maximize job coverage while minimizing operating expenses, repetitive manual work, fragile dependencies, and legal risks.

Build a product that people would genuinely prefer to use instead of manually searching through ten different job websites every day.

Begin with comprehensive research and technical feasibility verification. Present the architecture, recommended integrations, operating costs, and implementation strategy before committing to major architectural decisions or paid infrastructure.
