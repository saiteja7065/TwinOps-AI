-- Runs once, as the administrator, when the data volume is first created.
-- It makes the one role the API may use. R0.1B.3 adds the migration and seed roles,
-- the tables, and the SELECT grants.
\getenv runtime_password TWINOPS_RUNTIME_DB_PASSWORD

CREATE ROLE twinops_runtime LOGIN PASSWORD :'runtime_password'
    NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS
    CONNECTION LIMIT 10;

-- PostgreSQL lets every role connect to every database by default. Remove that.
REVOKE ALL ON DATABASE :"DBNAME" FROM PUBLIC;
REVOKE ALL ON DATABASE postgres FROM PUBLIC;
REVOKE ALL ON DATABASE template1 FROM PUBLIC;
REVOKE ALL ON SCHEMA public FROM PUBLIC;

GRANT CONNECT ON DATABASE :"DBNAME" TO twinops_runtime;
