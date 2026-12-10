# W05 authentication and session foundation — isolated synthetic harness
Previous migration checkpoint 069836b fully successful: https://github.com/razzeysphinx/TINDIOCAREER/actions/runs/48562846546 (79 local tests, 10 PostgreSQL tests, Chromium).

## Delivered
SQL 002 adds hashed one-time login challenges and opaque session-token digests, hashed CSRF tokens, idle/absolute expiration and account cascade. Separate restricted career_auth role can read identity mapping and create/delete sessions, update only last_seen; cannot read private workspace tables or modify identities. career_app cannot read session tables. Account creation remains trusted provisioning, no automatic signup or email matching.
PyJWT RS256 verification with pinned synthetic RSA key, expected issuer and single audience, required exp/iat/sub/nonce, authorized party check, nonce comparison, age/expiry checks. Challenges bound to browser cookie and state, consumed before validation. Session rotation on successful re-login, server-side revocation on logout, 30-minute idle and 8-hour absolute expiry. Secure HttpOnly host-only cookies, SameSite, exact Origin and per-session CSRF on mutations. Authenticated synthetic routes derive owner from verified server-side session, not client headers or URL user ID. Tests use HTTPS ASGI TestClient and real PostgreSQL 17, no external calls. No passwords or provider tokens stored. Session/CSRF raw values never stored in DB.

## Boundaries
This is NOT a production OIDC authorization-code flow. A test-only callback accepts a synthetic signed ID token; never expose it or mount the harness in app.main. Fixed issuer and disposable local DSNs; no real provider, real account, Neon database or public deployment. Production requires provider selection, validated discovery/JWKS with rotation, actual server-side authorization-code exchange with PKCE, callback state and nonce, HTTPS/proxy hardening, request/rate limits, CSRF delivery after reload, session cleanup/audit/revocation, account deletion/export, security review, and all route integration. Session check and tenant operation use separate connections: in-flight requests authorized before logout may finish. No refresh token handling or production login UI. Idle timestamp is updated on authenticated access including denied mutations; revisit abuse policy. All identity data synthetic. Test role can mint sessions if compromised; segregate and protect credentials. RLS is defense in depth, not protection against arbitrary SQL using compromised runtime credential. No full auth claim or production approval until remaining gates pass.

## References
https://openid.net/specs/openid-connect-core-1_0-errata2.html
https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html
https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html
https://pyjwt.readthedocs.io/en/stable/api.html
