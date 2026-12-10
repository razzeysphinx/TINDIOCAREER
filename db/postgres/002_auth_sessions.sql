-- Synthetic authentication foundation. career_auth is a separate restricted role.
GRANT USAGE ON SCHEMA career TO career_auth;
GRANT SELECT ON career.auth_identities TO career_auth;
CREATE TABLE career.login_challenges (
  digest bytea PRIMARY KEY CHECK(octet_length(digest)=32),
  state_digest bytea NOT NULL CHECK(octet_length(state_digest)=32),
  nonce text NOT NULL,
  expires_at timestamptz NOT NULL
);
CREATE TABLE career.auth_sessions (
  digest bytea PRIMARY KEY CHECK(octet_length(digest)=32),
  user_id uuid NOT NULL REFERENCES career.accounts(id) ON DELETE CASCADE,
  csrf_digest bytea NOT NULL CHECK(octet_length(csrf_digest)=32),
  created_at timestamptz NOT NULL DEFAULT now(),
  last_seen timestamptz NOT NULL DEFAULT now(),
  expires_at timestamptz NOT NULL
);
CREATE INDEX auth_sessions_expiry ON career.auth_sessions(expires_at);
CREATE INDEX auth_sessions_user ON career.auth_sessions(user_id);
CREATE INDEX login_challenges_expiry ON career.login_challenges(expires_at);
REVOKE ALL ON career.login_challenges,career.auth_sessions FROM PUBLIC,career_app;
GRANT SELECT,INSERT,DELETE ON career.login_challenges TO career_auth;
GRANT SELECT,INSERT,DELETE ON career.auth_sessions TO career_auth;
GRANT UPDATE(last_seen) ON career.auth_sessions TO career_auth;
INSERT INTO career.schema_version(version) VALUES(2);
