-- Private employer-authorized board snapshots. No automatic registration.
CREATE TABLE career.authorized_board_policy (
 user_id uuid NOT NULL REFERENCES career.accounts(id) ON DELETE CASCADE,
 source text NOT NULL CHECK(source IN ('greenhouse','lever','ashby')),
 board text NOT NULL CHECK(board ~ '^[A-Za-z0-9_-]{1,100}$'),
 company text NOT NULL CHECK(length(company) BETWEEN 1 AND 200),
 permission_ref text NOT NULL CHECK(length(permission_ref) BETWEEN 1 AND 300),
 enabled boolean NOT NULL DEFAULT false,
 suspended boolean NOT NULL DEFAULT false,
 expires_at timestamptz NOT NULL,
 generation uuid NOT NULL,
 reservation uuid,
 budget_day date NOT NULL DEFAULT (now() AT TIME ZONE 'UTC')::date,
 requests integer NOT NULL DEFAULT 0 CHECK(requests BETWEEN 0 AND 2),
 next_allowed timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(user_id,source)
);
CREATE TABLE career.authorized_board_rows (
 user_id uuid NOT NULL,
 source text NOT NULL,
 ref text NOT NULL CHECK(ref ~ '^[a-f0-9]{64}$'),
 payload jsonb NOT NULL CHECK(jsonb_typeof(payload)='object'),
 checked_at timestamptz NOT NULL,
 PRIMARY KEY(user_id,source,ref),
 FOREIGN KEY(user_id,source) REFERENCES career.authorized_board_policy(user_id,source) ON DELETE CASCADE
);
ALTER TABLE career.authorized_board_policy ENABLE ROW LEVEL SECURITY;
ALTER TABLE career.authorized_board_policy FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON career.authorized_board_policy TO career_app USING(user_id=career.current_tenant()) WITH CHECK(user_id=career.current_tenant());
ALTER TABLE career.authorized_board_rows ENABLE ROW LEVEL SECURITY;
ALTER TABLE career.authorized_board_rows FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON career.authorized_board_rows TO career_app USING(user_id=career.current_tenant()) WITH CHECK(user_id=career.current_tenant());
GRANT SELECT,INSERT,UPDATE,DELETE ON career.authorized_board_policy,career.authorized_board_rows TO career_app;
INSERT INTO career.schema_version(version) VALUES(9);
