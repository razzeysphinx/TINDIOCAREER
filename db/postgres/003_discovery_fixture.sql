-- Disposable synthetic catalog only. No live policy or provider credentials.
GRANT USAGE ON SCHEMA career TO career_discovery;
CREATE TABLE career.fixture_source (
  source text PRIMARY KEY CHECK(source='himalayas'),
  enabled boolean NOT NULL DEFAULT false,
  policy_expires timestamptz NOT NULL DEFAULT '1970-01-01 00:00:00+00',
  suspended boolean NOT NULL DEFAULT false,
  next_allowed timestamptz NOT NULL DEFAULT '1970-01-01 00:00:00+00',
  budget_day date NOT NULL DEFAULT (now() AT TIME ZONE 'UTC')::date,
  requests integer NOT NULL DEFAULT 0 CHECK(requests BETWEEN 0 AND 12),
  health text NOT NULL DEFAULT 'disabled'
);
INSERT INTO career.fixture_source(source) VALUES('himalayas');
CREATE TABLE career.fixture_listings (
  ref text PRIMARY KEY CHECK(ref ~ '^[a-f0-9]{64}$'),
  source text NOT NULL REFERENCES career.fixture_source(source),
  payload jsonb NOT NULL CHECK(jsonb_typeof(payload)='object'),
  updated bigint NOT NULL,
  expires timestamptz NOT NULL,
  checked timestamptz NOT NULL
);
CREATE INDEX fixture_expiry ON career.fixture_listings(expires);
CREATE VIEW career.fixture_visible WITH (security_barrier=true) AS
 SELECT l.ref,l.payload,l.checked,l.expires
 FROM career.fixture_listings l JOIN career.fixture_source s USING(source)
 WHERE s.enabled AND NOT s.suspended AND s.policy_expires>statement_timestamp()
 AND l.expires>statement_timestamp() AND l.checked>statement_timestamp()-interval '1 hour';
REVOKE ALL ON career.fixture_source,career.fixture_listings,career.fixture_visible FROM PUBLIC,career_app,career_auth;
GRANT SELECT,UPDATE ON career.fixture_source TO career_discovery;
GRANT SELECT,INSERT,UPDATE,DELETE ON career.fixture_listings TO career_discovery;
GRANT SELECT ON career.fixture_visible TO career_app;
INSERT INTO career.schema_version(version) VALUES(3);
