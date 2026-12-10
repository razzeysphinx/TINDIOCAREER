-- Separate short-lived Google OIDC code challenges, not synthetic ID token callbacks.
CREATE TABLE career.oidc_challenges (
 digest bytea PRIMARY KEY CHECK(octet_length(digest)=32),
 state_digest bytea NOT NULL CHECK(octet_length(state_digest)=32),
 nonce text NOT NULL CHECK(length(nonce) BETWEEN 43 AND 128),
 verifier text NOT NULL CHECK(length(verifier) BETWEEN 43 AND 128),
 expires_at timestamptz NOT NULL
);
CREATE INDEX oidc_challenges_expiry ON career.oidc_challenges(expires_at);
REVOKE ALL ON career.oidc_challenges FROM PUBLIC,career_app,career_discovery;
GRANT SELECT,INSERT,DELETE ON career.oidc_challenges TO career_auth;
INSERT INTO career.schema_version(version) VALUES(5);
