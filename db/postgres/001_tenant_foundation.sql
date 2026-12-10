-- 001: isolated PostgreSQL foundation. Run only in a fresh synthetic database.
CREATE SCHEMA career;
REVOKE ALL ON SCHEMA career FROM PUBLIC;
GRANT USAGE ON SCHEMA career TO career_app;
CREATE FUNCTION career.current_tenant() RETURNS uuid LANGUAGE sql STABLE
SET search_path=pg_catalog AS $$ SELECT nullif(current_setting('career.user_id',true),'')::uuid $$;
REVOKE ALL ON FUNCTION career.current_tenant() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION career.current_tenant() TO career_app;
CREATE TABLE career.schema_version (version integer PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE career.accounts (id uuid PRIMARY KEY, created_at timestamptz NOT NULL DEFAULT now());
ALTER TABLE career.accounts ENABLE ROW LEVEL SECURITY;
ALTER TABLE career.accounts FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON career.accounts TO career_app USING (id=career.current_tenant()) WITH CHECK (id=career.current_tenant());
GRANT SELECT ON career.accounts TO career_app;
CREATE TABLE career.profiles (user_id uuid PRIMARY KEY REFERENCES career.accounts(id) ON DELETE CASCADE, payload jsonb NOT NULL CHECK(jsonb_typeof(payload)='object'), version bigint NOT NULL DEFAULT 1 CHECK(version>0));
ALTER TABLE career.profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE career.profiles FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON career.profiles TO career_app USING (user_id=career.current_tenant()) WITH CHECK (user_id=career.current_tenant());
GRANT SELECT, INSERT, UPDATE, DELETE ON career.profiles TO career_app;
CREATE TABLE career.profile_snapshots (user_id uuid NOT NULL REFERENCES career.accounts(id) ON DELETE CASCADE, id uuid NOT NULL, name text NOT NULL CHECK(length(name) BETWEEN 1 AND 100), payload jsonb NOT NULL CHECK(jsonb_typeof(payload)='object'), created_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY(user_id,id));
ALTER TABLE career.profile_snapshots ENABLE ROW LEVEL SECURITY;
ALTER TABLE career.profile_snapshots FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON career.profile_snapshots TO career_app USING (user_id=career.current_tenant()) WITH CHECK (user_id=career.current_tenant());
GRANT SELECT, INSERT, UPDATE, DELETE ON career.profile_snapshots TO career_app;
CREATE TABLE career.manual_jobs (user_id uuid NOT NULL REFERENCES career.accounts(id) ON DELETE CASCADE, id uuid NOT NULL, title text NOT NULL CHECK(length(title) BETWEEN 1 AND 200), company text NOT NULL CHECK(length(company) BETWEEN 1 AND 200), location text NOT NULL DEFAULT '', url text NOT NULL CHECK(url LIKE 'https://%' AND length(url)<=4096), skills text NOT NULL DEFAULT '', created_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY(user_id,id), UNIQUE(user_id,url));
ALTER TABLE career.manual_jobs ENABLE ROW LEVEL SECURITY;
ALTER TABLE career.manual_jobs FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON career.manual_jobs TO career_app USING (user_id=career.current_tenant()) WITH CHECK (user_id=career.current_tenant());
GRANT SELECT, INSERT, UPDATE, DELETE ON career.manual_jobs TO career_app;
CREATE TABLE career.saved_opportunities (user_id uuid NOT NULL REFERENCES career.accounts(id) ON DELETE CASCADE, id uuid NOT NULL, source text NOT NULL CHECK(source IN ('manual','himalayas')), manual_job_id uuid, provider_ref text, label text NOT NULL CHECK(length(label) BETWEEN 1 AND 200), created_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY(user_id,id), FOREIGN KEY(user_id,manual_job_id) REFERENCES career.manual_jobs(user_id,id) ON DELETE CASCADE, CHECK((source='manual' AND manual_job_id IS NOT NULL AND provider_ref IS NULL) OR (source='himalayas' AND manual_job_id IS NULL AND provider_ref IS NOT NULL AND provider_ref ~ '^[a-f0-9]{64}$')), UNIQUE(user_id,manual_job_id), UNIQUE(user_id,source,provider_ref));
ALTER TABLE career.saved_opportunities ENABLE ROW LEVEL SECURITY;
ALTER TABLE career.saved_opportunities FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON career.saved_opportunities TO career_app USING (user_id=career.current_tenant()) WITH CHECK (user_id=career.current_tenant());
GRANT SELECT, INSERT, UPDATE, DELETE ON career.saved_opportunities TO career_app;
CREATE TABLE career.applications (user_id uuid NOT NULL REFERENCES career.accounts(id) ON DELETE CASCADE, id uuid NOT NULL, saved_id uuid NOT NULL, status text NOT NULL DEFAULT 'Saved' CHECK(status IN ('Discovered','Saved','Interested','Preparing application','Applied','Under review','Interview scheduled','Assessment','Final interview','Offer received','Accepted','Rejected','Withdrawn','Archived')), applied_date date, follow_up_date date, recruiter_name text NOT NULL DEFAULT '' CHECK(length(recruiter_name)<=200), recruiter_email text NOT NULL DEFAULT '' CHECK(length(recruiter_email)<=254), offered_salary numeric(16,2) CHECK(offered_salary>=0 AND offered_salary<=1000000000000), salary_currency text NOT NULL DEFAULT '', notes text NOT NULL DEFAULT '' CHECK(length(notes)<=4000), created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY(user_id,id), UNIQUE(user_id,saved_id), FOREIGN KEY(user_id,saved_id) REFERENCES career.saved_opportunities(user_id,id) ON DELETE CASCADE, CHECK((offered_salary IS NULL AND salary_currency='') OR (offered_salary IS NOT NULL AND salary_currency ~ '^[A-Z]{3}$')));
ALTER TABLE career.applications ENABLE ROW LEVEL SECURITY;
ALTER TABLE career.applications FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON career.applications TO career_app USING (user_id=career.current_tenant()) WITH CHECK (user_id=career.current_tenant());
GRANT SELECT, INSERT, UPDATE, DELETE ON career.applications TO career_app;
CREATE TABLE career.application_events (user_id uuid NOT NULL REFERENCES career.accounts(id) ON DELETE CASCADE, id uuid NOT NULL, application_id uuid NOT NULL, old_status text CHECK(old_status IN ('Discovered','Saved','Interested','Preparing application','Applied','Under review','Interview scheduled','Assessment','Final interview','Offer received','Accepted','Rejected','Withdrawn','Archived')), new_status text NOT NULL CHECK(new_status IN ('Discovered','Saved','Interested','Preparing application','Applied','Under review','Interview scheduled','Assessment','Final interview','Offer received','Accepted','Rejected','Withdrawn','Archived')), detail text NOT NULL DEFAULT '' CHECK(length(detail)<=1000), created_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY(user_id,id), FOREIGN KEY(user_id,application_id) REFERENCES career.applications(user_id,id) ON DELETE CASCADE);
ALTER TABLE career.application_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE career.application_events FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON career.application_events TO career_app USING (user_id=career.current_tenant()) WITH CHECK (user_id=career.current_tenant());
GRANT SELECT, INSERT ON career.application_events TO career_app;
CREATE TABLE career.document_drafts (user_id uuid NOT NULL REFERENCES career.accounts(id) ON DELETE CASCADE, id uuid NOT NULL, application_id uuid, kind text NOT NULL CHECK(kind IN ('cover-letter','recruiter-message','follow-up','interview-prep','user-document')), title text NOT NULL CHECK(length(title) BETWEEN 1 AND 200), content text NOT NULL CHECK(length(content) BETWEEN 1 AND 20000), created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY(user_id,id), FOREIGN KEY(user_id,application_id) REFERENCES career.applications(user_id,id) ON DELETE CASCADE);
ALTER TABLE career.document_drafts ENABLE ROW LEVEL SECURITY;
ALTER TABLE career.document_drafts FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON career.document_drafts TO career_app USING (user_id=career.current_tenant()) WITH CHECK (user_id=career.current_tenant());
GRANT SELECT, INSERT, UPDATE, DELETE ON career.document_drafts TO career_app;
CREATE TABLE career.saved_searches (user_id uuid NOT NULL REFERENCES career.accounts(id) ON DELETE CASCADE, id uuid NOT NULL, name text NOT NULL CHECK(length(name) BETWEEN 1 AND 100), query text NOT NULL DEFAULT '' CHECK(length(query)<=100), geo text NOT NULL DEFAULT 'any' CHECK(geo IN ('any','compatible','conflict','unknown')), employment text NOT NULL DEFAULT '', compatible_only boolean NOT NULL DEFAULT false, min_salary numeric(16,2) CHECK(min_salary>=0 AND min_salary<=1000000000000), currency text NOT NULL DEFAULT '', use_preferences boolean NOT NULL DEFAULT false, sort_order text NOT NULL DEFAULT 'match' CHECK(sort_order IN ('match','newest')), created_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY(user_id,id), CHECK((min_salary IS NULL AND currency='') OR (min_salary IS NOT NULL AND currency ~ '^[A-Z]{3}$')));
ALTER TABLE career.saved_searches ENABLE ROW LEVEL SECURITY;
ALTER TABLE career.saved_searches FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON career.saved_searches TO career_app USING (user_id=career.current_tenant()) WITH CHECK (user_id=career.current_tenant());
GRANT SELECT, INSERT, UPDATE, DELETE ON career.saved_searches TO career_app;
CREATE TABLE career.workspace_settings (user_id uuid PRIMARY KEY REFERENCES career.accounts(id) ON DELETE CASCADE, payload jsonb NOT NULL CHECK(jsonb_typeof(payload)='object'), updated_at timestamptz NOT NULL DEFAULT now());
ALTER TABLE career.workspace_settings ENABLE ROW LEVEL SECURITY;
ALTER TABLE career.workspace_settings FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON career.workspace_settings TO career_app USING (user_id=career.current_tenant()) WITH CHECK (user_id=career.current_tenant());
GRANT SELECT, INSERT, UPDATE, DELETE ON career.workspace_settings TO career_app;
CREATE TABLE career.removed_opportunities (user_id uuid NOT NULL REFERENCES career.accounts(id) ON DELETE CASCADE, source text NOT NULL CHECK(source IN ('manual','himalayas')), reference text NOT NULL, PRIMARY KEY(user_id,source,reference));
ALTER TABLE career.removed_opportunities ENABLE ROW LEVEL SECURITY;
ALTER TABLE career.removed_opportunities FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON career.removed_opportunities TO career_app USING (user_id=career.current_tenant()) WITH CHECK (user_id=career.current_tenant());
GRANT SELECT, INSERT, UPDATE, DELETE ON career.removed_opportunities TO career_app;
-- Identity mapping belongs to a separate trusted account provisioning service.
-- No grants to the application role; do not use user-supplied identity claims.
CREATE TABLE career.auth_identities (
 issuer text NOT NULL, subject text NOT NULL, user_id uuid NOT NULL REFERENCES career.accounts(id) ON DELETE CASCADE,
 PRIMARY KEY(issuer,subject), UNIQUE(user_id,issuer)
);
REVOKE ALL ON career.auth_identities FROM PUBLIC,career_app;
CREATE INDEX applications_follow_up ON career.applications(user_id,follow_up_date);
CREATE INDEX application_events_history ON career.application_events(user_id,application_id,created_at);
CREATE INDEX document_drafts_application ON career.document_drafts(user_id,application_id);
INSERT INTO career.schema_version(version) VALUES(1);
