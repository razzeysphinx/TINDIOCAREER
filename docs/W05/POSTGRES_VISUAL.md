# W05 PostgreSQL visual integration
Previous checkpoint fdffc13 fully verified: https://github.com/razzeysphinx/TINDIOCAREER/actions/runs/48566337107.

## Scope
Separate synthetic HTTPS ASGI harness now has server-rendered workspace pages using existing shell/CSS and tenant PostgreSQL repository: dashboard, manual discovery/search and local matching, saved comparisons, application management/history, confirmed profile and snapshot controls, local draft generation and editable documents/download, reminders, settings and keyword saved searches. All forms use a session-bound CSRF token verified against its stored digest; form token cookie Secure/HttpOnly/host-only/Strict, exact origin required by existing harness. Bounded URL-encoded form parser rejects duplicate fields. Escape dynamic content; CSP inherited from shell. No external fetch, live source, automatic application, production identity, real data, or SQLite writes. No changes to app.main routes.

## Verification
Authenticated two-user ASGI HTML form integration test: navigation, profile, job import/search, escaped labels, match, confirmation, document generation/save/download/delete, CSRF and cross-tenant rejection. Existing local Chromium job still tests only the original SQLite UI. New PostgreSQL Chromium rendering check is a synthetic in-process bridge (not real network TLS). Production browser end-to-end testing remains open.

## Remaining
Visual parity is partial: no live provider or source-policy schema, no uploaded resume parser route, no advanced live filters, Kanban, complete document linking UI, full export/account deletion, production sign-in or AI/notification delivery. Saved keyword searches are stored but not automatically run. Local writing templates only. A separate UI is used for safe integration, reusing visual shell rather than claiming full legacy route parity. Do not deploy harness or migrate actual data. Production auth, operational source state, security and operator recovery gates remain mandatory.

The Chromium bridge test renders all eight pages at 390, 768, 1024 and 1440px and submits a manual job form. It blocks external requests and uses synthetic cookie credentials from the test login. It does not verify real TLS, production sign-in or a production browser network. Screenshots are synthetic and retained seven days. Verify actual CI result before sign-off.

Browser run 48567457327 failed at immediate heading visibility. The next check explicitly verifies form submission status and waits for the resulting heading. See POSTGRES_DISCOVERY.md for current verification scope.

The Chromium bridge test checks actual POST response, Location and persisted record, then explicitly navigates to the page. Automatic redirect following remains unverified in the interception harness; real HTTPS browser tests are still required.

## HTTPS and résumé upload increment
The intercepted redirect continued to fail in run 48569166132 despite verified POST and persisted record. Replace bridge with real loopback HTTPS Uvicorn server, temporary self-signed test certificate and Chromium accepting only that test environment's certificate errors; external requests blocked. Default ASGI auth origin remains https://testserver, alternate origin restricted to explicit HTTPS loopback. Verify actual redirects, browser upload/review/confirm and 32 route checks. Multipart upload authenticates before read, caps actual body and timeout, verifies CSRF, closes upload objects and uses bounded subprocess parsing. Suggestions do not write to PostgreSQL until confirmed; no raw CV retained. Synthetic use only; parser is not full OS sandbox, multipart may spool temporary files, no malware scanner or OCR. Tests cover TXT/DOCX, malformed PDF, unsupported file, size limit and cross-session CSRF. No production identity or public deployment.
