"""Readiness: can this process do useful work against the database right now?"""

from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError

from app.db import Database
from app.errors import ApiError, unsafe_database

REQUIRED_POSTGRES_MAJOR = 17
# The schema this code was written for. A test keeps it equal to the newest migration.
REQUIRED_REVISION = "0002"

MAJOR_VERSION = text("SELECT current_setting('server_version_num')::int / 10000")
# Is this role anything but read-only? Uses effective privileges, so whatever it
# inherits from PUBLIC or another role counts too.
ROLE_HAS_DRIFTED = text("""
    SELECT rolname <> 'twinops_runtime'
        OR rolsuper OR rolbypassrls OR rolcreaterole OR rolcreatedb OR rolreplication
        OR has_database_privilege(current_database(), 'CREATE, TEMPORARY')
        OR has_schema_privilege('public', 'CREATE')
        OR EXISTS (SELECT FROM pg_auth_members WHERE member = r.oid)
        OR EXISTS (
            SELECT FROM pg_db_role_setting  -- 0 means every role, or every database
            WHERE setrole IN (0, r.oid) AND setdatabase IN (
                0, (SELECT oid FROM pg_database WHERE datname = current_database())
            )
        )
        OR EXISTS (
            SELECT FROM pg_shdepend
            WHERE refclassid = 'pg_authid'::regclass AND refobjid = r.oid AND deptype = 'o'
        )
        OR EXISTS (
            SELECT FROM pg_proc
            WHERE pronamespace = 'pg_catalog'::regnamespace
                AND proname ~ '^(lo_|loread|lowrite|pg_logical_emit_message)'
                AND has_function_privilege(oid, 'EXECUTE')
        )
        OR EXISTS (
            SELECT FROM pg_class
            WHERE relnamespace = 'public'::regnamespace AND CASE relkind  -- CASE fixes the order
                WHEN 'S' THEN has_sequence_privilege(oid, 'SELECT, USAGE, UPDATE') ELSE false END
        )
        OR EXISTS (
            SELECT FROM pg_class
            WHERE relnamespace = 'public'::regnamespace AND relkind IN ('r', 'p', 'v', 'm', 'f')
                AND (
                    has_table_privilege(oid, 'DELETE, TRUNCATE, TRIGGER, MAINTAIN')
                    OR has_any_column_privilege(oid, 'INSERT, UPDATE, REFERENCES')
                    OR relname <> 'alembic_version' AND NOT (
                        relrowsecurity AND relforcerowsecurity
                        AND has_table_privilege(oid, 'SELECT')
                    )
                )
        )
    FROM pg_roles r
    WHERE rolname = current_user
""")
REVISION = text("SELECT version_num FROM public.alembic_version")


def check_readiness(database: Database) -> None:
    """Raise unless PostgreSQL has the right version, exact role privileges and schema revision.

    This only looks. Migrations are always run by a person, never by the API.
    """
    with database.transaction() as session:
        if session.scalar(MAJOR_VERSION) != REQUIRED_POSTGRES_MAJOR or session.scalar(
            ROLE_HAS_DRIFTED
        ):
            raise unsafe_database()
        try:
            current = list(session.scalars(REVISION)) == [REQUIRED_REVISION]
        except ProgrammingError:  # the table does not exist until the first migration
            current = False
        if not current:
            raise ApiError(
                503, "DATABASE_SCHEMA_MISMATCH", "The database schema is not the expected version"
            )
