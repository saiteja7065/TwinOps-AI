"""Is this database safe to load? Run as the seed role, which can read every catalog it needs.

Readiness checks the API's own role on every call. This goes further, once, before a load: all
three limited roles, the exact grants, the text of the policies, and how two tenants behave.
"""

import uuid
from collections.abc import Callable

from sqlalchemy import insert, select, text
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.orm import Session

from app.models import Base, Campus, Organization
from app.modules.system.service import (
    REQUIRED_POSTGRES_MAJOR,
    REQUIRED_REVISION,
    REVISION,
    triggers_changed,
)

TENANT_TABLES = sorted(Base.metadata.tables)
REVISION_TABLE = "alembic_version"

SETTING = "(NULLIF(current_setting('app.organization_id'::text, true), ''::text))::uuid"
LIMITED = "('twinops_migrator', 'twinops_seed', 'twinops_runtime')"
LOGINS = "('twinops_seed', 'twinops_runtime')"

# Each question must be answered with no.
QUESTIONS = {
    "the login is not the plain seed role": """
        SELECT current_user <> 'twinops_seed' OR session_user <> 'twinops_seed'""",
    "PostgreSQL is not the expected version": f"""
        SELECT current_setting('server_version_num')::int / 10000 <> {REQUIRED_POSTGRES_MAJOR}""",
    "a limited role is missing or has an elevated attribute": f"""
        SELECT count(*) <> 3 FROM pg_roles WHERE rolname IN {LIMITED} AND rolcanlogin
            AND NOT (rolsuper OR rolbypassrls OR rolcreaterole OR rolcreatedb OR rolreplication)""",
    "a limited role cannot connect": f"""
        SELECT NOT bool_and(has_database_privilege(oid, current_database(), 'CONNECT')
            AND has_schema_privilege(oid, 'public', 'USAGE'))
        FROM pg_roles WHERE rolname IN {LIMITED}""",
    "a limited role has a membership": f"""
        SELECT EXISTS (SELECT FROM pg_auth_members WHERE member::regrole::text IN {LIMITED}
            OR roleid::regrole::text IN {LIMITED})""",
    "a default setting is stored for a role or the database": f"""
        SELECT EXISTS (SELECT FROM pg_db_role_setting
            WHERE setrole IN (SELECT 0 UNION SELECT oid FROM pg_roles WHERE rolname IN {LIMITED})
            AND setdatabase IN (
                SELECT 0 UNION SELECT oid FROM pg_database WHERE datname = current_database()))""",
    "default privileges are stored": "SELECT EXISTS (SELECT FROM pg_default_acl)",
    "the seed or runtime role may create objects": f"""
        SELECT EXISTS (SELECT FROM pg_roles WHERE rolname IN {LOGINS} AND (
            has_schema_privilege(oid, 'public', 'CREATE')
            OR has_database_privilege(oid, current_database(), 'CREATE, TEMPORARY')))""",
    "the seed or runtime role owns something": f"""
        SELECT EXISTS (SELECT FROM pg_shdepend JOIN pg_roles r ON r.oid = refobjid
            WHERE refclassid = 'pg_authid'::regclass AND deptype = 'o' AND rolname IN {LOGINS})""",
    "a protected function can be called": f"""
        SELECT EXISTS (SELECT FROM pg_roles r, pg_proc p WHERE rolname IN {LIMITED}
            AND pronamespace = 'pg_catalog'::regnamespace
            AND proname ~ '^(lo_|loread|lowrite|pg_logical_emit_message)'
            AND has_function_privilege(r.oid, p.oid, 'EXECUTE'))""",
    "a function runs with its owner's privileges": """
        SELECT EXISTS (SELECT FROM pg_proc
            WHERE pronamespace = 'public'::regnamespace AND prosecdef)""",
    "a foreign key is not being checked": """
        SELECT EXISTS (SELECT FROM pg_trigger t JOIN pg_class c ON c.oid = tgrelid
            WHERE relnamespace = 'public'::regnamespace AND tgisinternal AND tgenabled <> 'O')""",
    "a column has its own grant": """
        SELECT EXISTS (SELECT FROM pg_attribute JOIN pg_class c ON c.oid = attrelid
            WHERE relnamespace = 'public'::regnamespace AND attacl IS NOT NULL)""",
}
TABLES = text("""
    SELECT relname, pg_get_userbyid(relowner), relrowsecurity, relforcerowsecurity
    FROM pg_class
    WHERE relnamespace = 'public'::regnamespace AND relkind IN ('r', 'p', 'v', 'm', 'f')
""")
POLICIES = text("""
    SELECT relname, polname, polcmd::text, polpermissive, polroles = '{0}',
        pg_get_expr(polqual, polrelid), pg_get_expr(polwithcheck, polrelid)
    FROM pg_policy JOIN pg_class c ON c.oid = polrelid
""")
# Everything granted to anyone except the owner, on tables and on sequences.
GRANTS = text("""
    SELECT relname, CASE grantee WHEN 0 THEN 'PUBLIC' ELSE pg_get_userbyid(grantee) END,
        privilege_type, is_grantable
    FROM pg_class, aclexplode(relacl)
    WHERE relnamespace = 'public'::regnamespace AND relkind IN ('r', 'p', 'v', 'm', 'f', 'S')
        AND grantee <> relowner
""")
ENTER = text("SELECT set_config('app.organization_id', :id, true)")


def enter(session: Session, organization_id: uuid.UUID | None) -> None:
    """Switch the organization for the rest of this transaction."""
    session.execute(ENTER, {"id": str(organization_id or "")})


def expected_policies() -> set[tuple[object, ...]]:
    policies: set[tuple[object, ...]] = set()
    for table in TENANT_TABLES:
        rule = f"({'id' if table == 'organizations' else 'organization_id'} = {SETTING})"
        policies.add((table, "tenant_isolation", "*", True, True, rule, rule))
    return policies


def expected_grants() -> set[tuple[object, ...]]:
    reads = {
        (table, role, "SELECT", False)
        for table in (*TENANT_TABLES, REVISION_TABLE)
        for role in ("twinops_runtime", "twinops_seed")
    }
    return reads | {(table, "twinops_seed", "INSERT", False) for table in TENANT_TABLES}


def rows(session: Session, query: object) -> set[tuple[object, ...]]:
    return {tuple(row) for row in session.execute(query)}  # type: ignore[call-overload]


def configuration_problems(session: Session) -> list[str]:
    problems = [name for name, query in QUESTIONS.items() if session.scalar(text(query))]
    tables = {(table, "twinops_migrator", True, True) for table in TENANT_TABLES}
    if rows(session, TABLES) != tables | {(REVISION_TABLE, "twinops_migrator", False, False)}:
        return [*problems, "the tables, their owner or their row-level security differ"]
    if rows(session, POLICIES) != expected_policies():
        problems.append("a policy differs from the design")
    if rows(session, GRANTS) != expected_grants():
        problems.append("a table or sequence grant differs from the design")
        return problems  # the next query may not be permitted
    if rows(session, REVISION) != {(REQUIRED_REVISION,)}:
        problems.append("the schema revision is not the expected one")
    if triggers_changed(session):
        problems.append("a trigger is missing, switched off or different")
    return problems


def behaviour_problems(session: Session) -> list[str]:
    """Add two throwaway organizations, try to cross between them, and undo everything."""
    a, b = uuid.uuid4(), uuid.uuid4()
    problems = []

    def visible() -> set[uuid.UUID]:
        return set(session.scalars(select(Organization.id)))

    probe = session.begin_nested()
    try:
        for organization in (a, b):
            enter(session, organization)
            row = {"id": organization, "name": "Probe", "slug": f"probe-{organization.hex}"}
            session.execute(insert(Organization).values(**row))
            if visible() != {organization}:
                problems.append("one organization can see another")
        crossing = {"organization_id": a, "name": "Probe", "code": "probe", "timezone": "UTC"}
        try:
            with session.begin_nested():
                session.execute(insert(Campus).values(**crossing))  # b is the current one
            problems.append("one organization can add rows to another")
        except ProgrammingError as error:
            if getattr(error.orig, "sqlstate", None) != "42501":  # insufficient_privilege
                raise
        enter(session, None)
        if visible():
            problems.append("rows are visible without an organization")
    finally:
        probe.rollback()  # also restores the previous organization setting
    return problems


CHECKS: tuple[Callable[[Session], list[str]], ...] = (configuration_problems, behaviour_problems)


def find_problems(session: Session) -> list[str]:
    """Stops at the first group with a problem, so nothing is written to a doubtful database."""
    for check in CHECKS:
        if problems := check(session):
            return problems
    return []
