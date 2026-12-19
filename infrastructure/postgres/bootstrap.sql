-- Creates the three limited roles. Runs as the administrator when the data volume is first
-- created, and can be run again safely: it keeps all data, and takes away any role attribute,
-- membership or privilege that is not written here or granted by a migration. It also ends every
-- open session of the three roles in this database, so stop a running migration or load first.
-- It leaves other databases alone, and ends with an error if something needs a person to decide.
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

-- Remove anything the roles gained since. This takes privileges away and never adds one, so a
-- missing privilege is left for readiness and a person to find.
SELECT format('REVOKE %s FROM %s GRANTED BY %s CASCADE',
              m.roleid::regrole, m.member::regrole, m.grantor::regrole)
FROM pg_auth_members AS m
WHERE m.member::regrole::text IN ('twinops_migrator', 'twinops_seed', 'twinops_runtime')
   OR m.roleid::regrole::text IN ('twinops_migrator', 'twinops_seed', 'twinops_runtime')
\gexec
-- A role may store default settings for itself.
SELECT format('ALTER ROLE %I %s RESET ALL', limited.name, place.clause)
FROM (VALUES ('twinops_migrator'), ('twinops_seed'), ('twinops_runtime')) AS limited (name),
     (VALUES (''), (format('IN DATABASE %I', current_database()))) AS place (clause)
\gexec
-- An administrator can also store defaults for the whole database, or for every role on the
-- server. Other programs may rely on the second kind, so only TwinOps's own setting is removed
-- there. The last step reports the rest.
ALTER DATABASE :"DBNAME" RESET ALL;
ALTER ROLE ALL RESET app.organization_id;
REVOKE CREATE, TEMPORARY ON DATABASE :"DBNAME" FROM twinops_seed, twinops_runtime;
REVOKE CREATE ON SCHEMA public FROM twinops_seed, twinops_runtime;
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM PUBLIC;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM PUBLIC, twinops_seed, twinops_runtime;
REVOKE UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER, MAINTAIN
    ON ALL TABLES IN SCHEMA public FROM twinops_seed;
-- The seed role may add rows to tenant tables only: those with the tenant policy. The table that
-- records the schema revision is never one of them, whatever policies it has been given.
SELECT format('REVOKE INSERT ON %s FROM twinops_seed', c.oid::regclass)
FROM pg_class AS c
WHERE c.relnamespace = 'public'::regnamespace AND c.relkind IN ('r', 'p', 'v', 'm', 'f')
  AND (c.relname = 'alembic_version' OR NOT EXISTS (
      SELECT FROM pg_policy WHERE polrelid = c.oid AND polname = 'tenant_isolation'))
\gexec
REVOKE INSERT, UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER, MAINTAIN
    ON ALL TABLES IN SCHEMA public FROM twinops_runtime;

-- Large objects live outside the tables, and PostgreSQL lets every role create them. TwinOps
-- uses none. This applies to this database only, and the administrator keeps access.
-- pg_logical_emit_message lets any role write to the transaction log.
SELECT format('REVOKE ALL ON FUNCTION %s FROM PUBLIC, twinops_migrator, twinops_seed, twinops_runtime',
              p.oid::regprocedure)
FROM pg_proc AS p
WHERE p.pronamespace = 'pg_catalog'::regnamespace
  AND p.proname ~ '^(lo_|loread|lowrite|pg_logical_emit_message)'
\gexec

-- A session keeps the settings it started with, so one opened before this repair could still
-- carry a default organization. End those in this database. Programs reconnect with the repaired
-- settings.
-- The list is built first, because a WHERE clause may run its conditions in any order.
DO $$
DECLARE
    old_sessions integer[] := ARRAY(
        SELECT pid FROM pg_stat_activity
        WHERE datname = current_database()
          AND usename IN ('twinops_migrator', 'twinops_seed', 'twinops_runtime')
    );
    old_session integer;
BEGIN
    FOREACH old_session IN ARRAY old_sessions LOOP
        IF NOT pg_terminate_backend(old_session, 5000) THEN
            RAISE EXCEPTION 'an old session did not end: run this script again';
        END IF;
    END LOOP;
END $$;

-- Last, after every repair: what this script will not change by itself.
DO $$
DECLARE
    settings text := (
        SELECT string_agg(split_part(setting, '=', 1), ', ' ORDER BY setting)
        FROM pg_db_role_setting, unnest(setconfig) AS setting
        WHERE setrole = 0 AND setdatabase = 0
    );
BEGIN
    IF EXISTS (SELECT FROM pg_policy WHERE polrelid = to_regclass('public.alembic_version')) THEN
        RAISE EXCEPTION 'the roles are repaired, but alembic_version has a row-level security policy'
            USING HINT = 'No migration adds one. Find out where it came from, then drop it.';
    END IF;
    IF settings IS NOT NULL THEN
        RAISE EXCEPTION 'the roles are repaired, but settings are stored for every role on this server: %',
            settings USING HINT = 'Remove each with ALTER ROLE ALL RESET, or use another server.';
    END IF;
END $$;
