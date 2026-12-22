"""Readiness: can this process do useful work against the database right now?"""

from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.orm import Session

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
        -- An open connection outlives these three, so it would hide that no new one can work.
        OR NOT rolcanlogin
        OR NOT has_database_privilege(current_database(), 'CONNECT')
        OR NOT has_schema_privilege('public', 'USAGE')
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
# Rules that no constraint can express. The hash covers when the trigger fires and everything about
# its function, so a trigger that still exists but does less is noticed as well.
TRIGGERS_FOUND = text("""
    SELECT relname, tgname, tgenabled::text,
        md5(pg_get_triggerdef(t.oid) || pg_get_functiondef(tgfoid))
    FROM pg_trigger t JOIN pg_class c ON c.oid = tgrelid
    WHERE relnamespace = 'public'::regnamespace AND NOT tgisinternal
""")
TRIGGERS = {
    ("buildings", "fixed_columns", "O", "29fa4175497aa183cecc992ecd996f06"),
    ("campuses", "check_timezone", "O", "7a0ee8a1cfd02c9003a486045c7f2031"),
    ("campuses", "fixed_columns", "O", "33eb0c0cd7dffa06bbe24a2b2961b206"),
    ("data_sources", "fixed_columns", "O", "dd114f3556b2a1037c85c1643931cd9e"),
    ("energy_readings", "check_interval", "O", "7483a0a68285f440f5afeb3c1b8d0e72"),
    ("ingestion_batches", "check_origin", "O", "781173dfb7c75351088a317359a6f779"),
    ("meters", "fixed_columns", "O", "92ba29abd8ad17efdc81a4e6dcfd2f0b"),
}
# pg_restore reads a trigger back from its printed text. PostgreSQL 17 then stores the seven
# comparisons of this one trigger as a flat OR list instead of a nested one. The meaning is the
# same and the hash is not, so exactly this second form is accepted, for this trigger only.
RESTORED_FORMS = {
    ("meters", "fixed_columns", "O", "45b5695ba6b986ef758225feb8a6ba2c"): (
        ("meters", "fixed_columns", "O", "92ba29abd8ad17efdc81a4e6dcfd2f0b")
    ),
}
REVISION = text("SELECT version_num FROM public.alembic_version")


def triggers_changed(session: Session) -> bool:
    found = {tuple(row) for row in session.execute(TRIGGERS_FOUND)}
    return {RESTORED_FORMS.get(trigger, trigger) for trigger in found} != TRIGGERS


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
        if triggers_changed(session):
            raise unsafe_database()
