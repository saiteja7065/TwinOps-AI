-- Creates the three limited roles. Runs as the administrator when the data volume is first
-- created, and can be run again safely: it resets each role to exactly what is written here.
\set ON_ERROR_STOP on
\getenv migrator_password TWINOPS_MIGRATOR_DB_PASSWORD
\getenv seed_password TWINOPS_SEED_DB_PASSWORD
\getenv runtime_password TWINOPS_RUNTIME_DB_PASSWORD

SELECT format('CREATE ROLE %I', wanted.name)
FROM (VALUES ('twinops_migrator'), ('twinops_seed'), ('twinops_runtime')) AS wanted (name)
WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = wanted.name)
\gexec

-- Owns the tables and changes the schema. Even as owner it must obey row-level security.
ALTER ROLE twinops_migrator LOGIN PASSWORD :'migrator_password'
    NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS CONNECTION LIMIT 3;
-- Loads synthetic data. Migrations grant it SELECT and INSERT only.
ALTER ROLE twinops_seed LOGIN PASSWORD :'seed_password'
    NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS CONNECTION LIMIT 3;
-- Used by the API. Migrations grant it SELECT only.
ALTER ROLE twinops_runtime LOGIN PASSWORD :'runtime_password'
    NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS CONNECTION LIMIT 10;

-- PostgreSQL lets every role connect to every database by default. Remove that.
REVOKE ALL ON DATABASE :"DBNAME" FROM PUBLIC;
REVOKE ALL ON DATABASE postgres FROM PUBLIC;
REVOKE ALL ON DATABASE template1 FROM PUBLIC;
REVOKE ALL ON SCHEMA public FROM PUBLIC;

GRANT CONNECT ON DATABASE :"DBNAME" TO twinops_migrator, twinops_seed, twinops_runtime;
GRANT USAGE ON SCHEMA public TO twinops_migrator, twinops_seed, twinops_runtime;
GRANT CREATE ON SCHEMA public TO twinops_migrator;
-- Lets a migration install the trusted btree_gist extension.
GRANT CREATE ON DATABASE :"DBNAME" TO twinops_migrator;
