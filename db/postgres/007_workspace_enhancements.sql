CREATE TABLE career.manual_import_provenance (
 user_id uuid NOT NULL REFERENCES career.accounts(id) ON DELETE CASCADE,
 manual_job_id uuid NOT NULL,
 source text NOT NULL CHECK(source IN ('csv','greenhouse','lever','ashby')),
 board text NOT NULL CHECK(length(board)<=200),
 permission_ref text NOT NULL CHECK(length(permission_ref) BETWEEN 1 AND 300),
 created_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(user_id,manual_job_id),
 FOREIGN KEY(user_id,manual_job_id) REFERENCES career.manual_jobs(user_id,id) ON DELETE CASCADE
);
CREATE TABLE career.application_milestones (
 user_id uuid NOT NULL REFERENCES career.accounts(id) ON DELETE CASCADE,
 application_id uuid NOT NULL,
 kind text NOT NULL CHECK(kind IN ('deadline','interview')),
 due_date date NOT NULL,
 PRIMARY KEY(user_id,application_id,kind),
 FOREIGN KEY(user_id,application_id) REFERENCES career.applications(user_id,id) ON DELETE CASCADE
);
CREATE TABLE career.alert_dismissals (
 user_id uuid NOT NULL REFERENCES career.accounts(id) ON DELETE CASCADE,
 fingerprint text NOT NULL CHECK(fingerprint ~ '^[a-f0-9]{64}$'),
 created_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(user_id,fingerprint)
);
ALTER TABLE career.manual_import_provenance ENABLE ROW LEVEL SECURITY;
ALTER TABLE career.manual_import_provenance FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON career.manual_import_provenance TO career_app USING(user_id=career.current_tenant()) WITH CHECK(user_id=career.current_tenant());
ALTER TABLE career.application_milestones ENABLE ROW LEVEL SECURITY;
ALTER TABLE career.application_milestones FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON career.application_milestones TO career_app USING(user_id=career.current_tenant()) WITH CHECK(user_id=career.current_tenant());
ALTER TABLE career.alert_dismissals ENABLE ROW LEVEL SECURITY;
ALTER TABLE career.alert_dismissals FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON career.alert_dismissals TO career_app USING(user_id=career.current_tenant()) WITH CHECK(user_id=career.current_tenant());
GRANT SELECT,INSERT,UPDATE,DELETE ON career.manual_import_provenance,career.application_milestones,career.alert_dismissals TO career_app;
CREATE INDEX application_milestones_due ON career.application_milestones(user_id,due_date);
INSERT INTO career.schema_version(version) VALUES(7);
