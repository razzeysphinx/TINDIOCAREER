-- Tenant privacy and operational counters; no account creation by the web role.
GRANT DELETE ON career.accounts TO career_app;
CREATE TABLE career.integration_ai_usage (
 user_id uuid NOT NULL REFERENCES career.accounts(id) ON DELETE CASCADE,
 day date NOT NULL, attempts integer NOT NULL DEFAULT 0 CHECK(attempts BETWEEN 0 AND 10),
 input_tokens bigint NOT NULL DEFAULT 0 CHECK(input_tokens>=0),
 output_tokens bigint NOT NULL DEFAULT 0 CHECK(output_tokens>=0),
 PRIMARY KEY(user_id,day)
);
CREATE TABLE career.integration_delivery (
 user_id uuid NOT NULL REFERENCES career.accounts(id) ON DELETE CASCADE,
 channel text NOT NULL CHECK(channel IN ('email','telegram')), period text NOT NULL,
 created_at timestamptz NOT NULL, state text NOT NULL CHECK(state IN ('reserved','sent','uncertain')),
 PRIMARY KEY(user_id,channel,period)
);
ALTER TABLE career.integration_ai_usage ENABLE ROW LEVEL SECURITY;
ALTER TABLE career.integration_ai_usage FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON career.integration_ai_usage TO career_app USING(user_id=career.current_tenant()) WITH CHECK(user_id=career.current_tenant());
ALTER TABLE career.integration_delivery ENABLE ROW LEVEL SECURITY;
ALTER TABLE career.integration_delivery FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON career.integration_delivery TO career_app USING(user_id=career.current_tenant()) WITH CHECK(user_id=career.current_tenant());
GRANT SELECT,INSERT,UPDATE ON career.integration_ai_usage,career.integration_delivery TO career_app;
INSERT INTO career.schema_version(version) VALUES(6);
