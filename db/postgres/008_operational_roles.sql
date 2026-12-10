-- Trusted provisioning is separate from schema ownership and ordinary users.
GRANT USAGE ON SCHEMA career TO career_provisioner;
CREATE POLICY provision_accounts ON career.accounts FOR INSERT TO career_provisioner WITH CHECK (true);
CREATE POLICY inspect_accounts ON career.accounts FOR SELECT TO career_provisioner USING (true);
GRANT SELECT(id), INSERT(id) ON career.accounts TO career_provisioner;
GRANT SELECT,INSERT ON career.auth_identities TO career_provisioner;
GRANT SELECT(version) ON career.schema_version TO career_app,career_auth,career_discovery,career_provisioner;
ALTER TABLE career.live_source ADD COLUMN reconciled_hash text CHECK(reconciled_hash IS NULL OR reconciled_hash ~ '^[a-f0-9]{64}$');
INSERT INTO career.schema_version(version) VALUES(8);
