-- Separate scoped Himalayas candidate catalog. Default disabled.
-- Only a disposable local PostgreSQL test role is currently supported.
CREATE TABLE career.live_source (
 source text PRIMARY KEY CHECK(source='himalayas'),
 owner_id uuid REFERENCES career.accounts(id) ON DELETE SET NULL,
 mode text NOT NULL DEFAULT 'rehearsal' CHECK(mode IN ('rehearsal','local-personal')),
 enabled boolean NOT NULL DEFAULT false,
 revision text NOT NULL DEFAULT '',
 policy_expires timestamptz NOT NULL DEFAULT '1970-01-01 00:00:00+00',
 generation uuid,
 suspended boolean NOT NULL DEFAULT false,
 budget_day date NOT NULL DEFAULT (now() AT TIME ZONE 'UTC')::date,
 requests integer NOT NULL DEFAULT 0 CHECK(requests BETWEEN 0 AND 12),
 next_allowed timestamptz NOT NULL DEFAULT '1970-01-01 00:00:00+00',
 next_search timestamptz NOT NULL DEFAULT '1970-01-01 00:00:00+00',
 reservation uuid,
 health text NOT NULL DEFAULT 'disabled'
);
INSERT INTO career.live_source(source) VALUES('himalayas');
CREATE TABLE career.live_candidates (
 ref text PRIMARY KEY CHECK(ref ~ '^[a-f0-9]{64}$'),
 guid text NOT NULL,
 updated bigint NOT NULL,
 expires timestamptz NOT NULL,
 checked timestamptz
);
CREATE TABLE career.live_confirmed (
 ref text PRIMARY KEY REFERENCES career.live_candidates(ref) ON DELETE CASCADE,
 payload jsonb NOT NULL CHECK(jsonb_typeof(payload)='object'),
 updated bigint NOT NULL,
 expires timestamptz NOT NULL,
 checked timestamptz NOT NULL
);
CREATE VIEW career.live_visible WITH (security_barrier=true) AS
 SELECT l.ref,l.payload,l.checked,l.expires,s.mode
 FROM career.live_confirmed l JOIN career.live_source s ON s.source='himalayas'
 WHERE s.owner_id=career.current_tenant() AND s.enabled AND NOT s.suspended
 AND s.policy_expires>statement_timestamp()
 AND s.revision IN ('himalayas-clause-113-reviewed-2026-12-10','synthetic-rehearsal')
 AND l.expires>statement_timestamp() AND l.checked>statement_timestamp()-interval '15 minutes';
REVOKE ALL ON career.live_source,career.live_candidates,career.live_confirmed,career.live_visible FROM PUBLIC,career_app,career_auth;
GRANT SELECT,UPDATE ON career.live_source TO career_discovery;
GRANT SELECT,INSERT,UPDATE,DELETE ON career.live_candidates,career.live_confirmed TO career_discovery;
GRANT SELECT ON career.live_visible TO career_app;
INSERT INTO career.schema_version(version) VALUES(4);
