-- Operator-only example, NOT automatically applied. Create with approved
-- database administrator on a fresh isolated target; configure LOGIN secrets
-- privately. Never run with synthetic CI credentials or grant runtime memberships.
CREATE ROLE career_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS NOINHERIT;
CREATE ROLE career_auth LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS NOINHERIT;
CREATE ROLE career_discovery LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS NOINHERIT;
CREATE ROLE career_provisioner LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS NOINHERIT;
-- Set passwords using the provider's trusted console or psql password prompt.
-- Schema-owner role and database CREATE permission must be arranged separately.
-- Runtime roles must not own schemas/tables or inherit membership in owner roles.
