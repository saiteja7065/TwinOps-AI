"""Can one tenant reach another, or the API's role do more than read? Every answer must be no."""

import uuid

import pytest
from sqlalchemy import insert, text
from sqlalchemy.exc import OperationalError

from app.errors import ApiError
from app.main import create_app
from app.models import Base, Campus
from app.security import TenantSession, local_identity
from tests.conftest import local_client
from tests.integration.conftest import denied, writing

pytestmark = pytest.mark.integration

TABLES = sorted(Base.metadata.tables)
LIMITED_ROLES = ["twinops_migrator", "twinops_runtime", "twinops_seed"]
TENANT_OF = {table: "id" if table == "organizations" else "organization_id" for table in TABLES}


def tenants_in(session, table):
    """A deliberately unscoped query: there is no WHERE clause to protect anyone."""
    return set(session.scalars(text(f"SELECT {TENANT_OF[table]} FROM {table}")))  # noqa: S608


def count(session, table, where="true", **values):
    query = f"SELECT count(*) FROM {table} WHERE {where}"  # noqa: S608
    return session.scalar(text(query), values)


# Reading


@pytest.mark.parametrize("table", TABLES)
def test_unscoped_query_returns_only_the_current_tenant(runtime, tenant_a, tenant_b, table):
    for tenant in (tenant_a, tenant_b):
        with runtime.tenant_transaction(tenant.id) as session:
            assert tenants_in(session, table) == {tenant.id}


@pytest.mark.parametrize("table", TABLES)
def test_asking_for_another_tenant_returns_nothing(runtime, tenant_a, tenant_b, table):
    with runtime.tenant_transaction(tenant_a.id) as session:
        assert count(session, table, f"{TENANT_OF[table]} = :other", other=tenant_b.id) == 0


def test_join_and_known_id_do_not_reveal_another_tenant(runtime, tenant_a, tenant_b):
    with runtime.tenant_transaction(tenant_a.id) as session:
        assert count(session, "buildings", "id = :id OR true", id=tenant_b.building) == 2
        joined = text(
            "SELECT DISTINCT r.organization_id FROM energy_readings r"
            " CROSS JOIN meters m CROSS JOIN buildings b CROSS JOIN alerts a"
        )
        assert set(session.scalars(joined)) == {tenant_a.id}


@pytest.mark.parametrize("role", ["runtime", "seed", "migrator"])
@pytest.mark.parametrize("context", [None, "", str(uuid.UUID(int=0))], ids=["none", "empty", "nil"])
def test_without_a_real_context_nothing_is_visible(connect_as, tenant_a, role, context):
    """Includes the owner of the tables, because row-level security is forced."""
    with connect_as(role).transaction() as session:
        if context is not None:
            session.execute(
                text("SELECT set_config('app.organization_id', :value, true)"), {"value": context}
            )
        assert {table: count(session, table) for table in TABLES} == dict.fromkeys(TABLES, 0)


def test_malformed_context_fails_instead_of_matching(runtime, tenant_a):
    with denied("22P02"), runtime.transaction() as session:  # invalid_text_representation
        session.execute(text("SELECT set_config('app.organization_id', 'x'' OR true --', true)"))
        count(session, "campuses")


def test_row_security_cannot_be_switched_off(runtime, tenant_a):
    with denied(), runtime.tenant_transaction(tenant_a.id) as session:
        session.execute(text("SET LOCAL row_security = off"))
        count(session, "campuses")


# Writing and privileges


@pytest.mark.parametrize("table", TABLES)
@pytest.mark.parametrize(
    "statement",
    [
        "INSERT INTO {table} DEFAULT VALUES",
        "UPDATE {table} SET {tenant} = {tenant}",
        "DELETE FROM {table}",
        "TRUNCATE {table} CASCADE",
        "ALTER TABLE {table} DISABLE ROW LEVEL SECURITY",
        "DROP POLICY tenant_isolation ON {table}",
        "DROP TABLE {table} CASCADE",
    ],
)
def test_runtime_role_cannot_write_or_alter(runtime, tenant_a, table, statement):
    sql = statement.format(table=table, tenant=TENANT_OF[table])
    with denied(), writing(runtime, tenant_a.id) as session:
        session.execute(text(sql))


@pytest.mark.parametrize("role", ["runtime", "seed", "migrator"])
@pytest.mark.parametrize(
    "statement",
    [
        *(f"SET ROLE {role}" for role in ["postgres", "twinops_bootstrap"]),
        "SET SESSION AUTHORIZATION twinops_bootstrap",
        "ALTER ROLE CURRENT_USER BYPASSRLS",
        "ALTER ROLE CURRENT_USER SUPERUSER",
        "CREATE ROLE forbidden",
        "GRANT twinops_bootstrap TO CURRENT_USER",
        "COPY (SELECT 1) TO PROGRAM 'true'",
        "SELECT pg_read_file('/etc/passwd')",
    ],
)
def test_no_limited_role_can_gain_power(connect_as, role, statement):
    with pytest.raises(Exception) as error, writing(connect_as(role), None) as session:
        session.execute(text(statement))
    # 42704 and 22023: the "postgres" superuser name does not exist in this cluster at all.
    assert error.value.orig.sqlstate in {"42501", "42704", "22023"}


@pytest.mark.parametrize("role", LIMITED_ROLES)
def test_no_limited_role_can_become_another(connect_as, role):
    with connect_as("bootstrap").transaction() as session:
        others = [name for name in LIMITED_ROLES if name != role]
        query = text("SELECT pg_has_role(:role, :other, 'MEMBER')")
        assert not any(session.scalar(query, {"role": role, "other": name}) for name in others)


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE energy_readings SET value = 0",
        "DELETE FROM alerts",
        "TRUNCATE energy_readings",
        "CREATE TABLE forbidden (id int)",
        "ALTER TABLE campuses NO FORCE ROW LEVEL SECURITY",
        "UPDATE alembic_version SET version_num = 'x'",
    ],
)
def test_seed_role_can_only_add(seed, tenant_a, statement):
    with denied(), writing(seed, tenant_a.id) as session:
        session.execute(text(statement))


@pytest.mark.parametrize("context", ["other", "none"])
def test_writer_cannot_add_rows_to_another_tenant(seed, tenant_a, tenant_b, context):
    current = tenant_b.id if context == "other" else None
    with denied(), writing(seed, current) as session:
        session.execute(insert(Campus).values(**tenant_a.campus_row()))


def test_catalog_matches_the_security_design(connect_as):
    """Compares the whole configuration, so a table added later cannot be forgotten."""
    with connect_as("bootstrap").transaction() as session:
        tables = session.execute(
            text(
                "SELECT relname, pg_get_userbyid(relowner), relrowsecurity, relforcerowsecurity,"
                " (SELECT count(*) FROM pg_policy WHERE polrelid = c.oid)"
                " FROM pg_class c WHERE relnamespace = 'public'::regnamespace"
                " AND relkind IN ('r', 'p', 'v', 'm', 'f') AND relname <> 'alembic_version'"
            )
        ).all()
        grants = session.execute(
            text(
                "SELECT table_name, grantee, string_agg(privilege_type, ',' ORDER BY"
                " privilege_type) FROM information_schema.role_table_grants"
                " WHERE table_schema = 'public' AND grantee <> 'twinops_migrator'"
                " AND table_name IN (SELECT tablename FROM pg_tables WHERE schemaname = 'public')"
                " GROUP BY 1, 2"
            )
        ).all()
        roles = session.execute(
            text(
                "SELECT rolname, rolsuper OR rolbypassrls OR rolcreaterole OR rolcreatedb"
                " OR rolreplication, EXISTS (SELECT FROM pg_auth_members WHERE member = r.oid)"
                " FROM pg_roles r WHERE rolname LIKE 'twinops_%'"
                " AND rolname <> 'twinops_bootstrap' ORDER BY 1"
            )
        ).all()
        elevated_functions = session.scalar(
            text(
                "SELECT count(*) FROM pg_proc WHERE prosecdef"
                " AND pronamespace = 'public'::regnamespace"
            )
        )
    assert sorted(map(tuple, tables)) == [(t, "twinops_migrator", True, True, 1) for t in TABLES]
    expected = {(table, "twinops_runtime", "SELECT") for table in [*TABLES, "alembic_version"]}
    expected |= {(table, "twinops_seed", "INSERT,SELECT") for table in TABLES}
    expected |= {("alembic_version", "twinops_seed", "SELECT")}
    assert set(map(tuple, grants)) == expected
    assert list(map(tuple, roles)) == [(role, False, False) for role in LIMITED_ROLES]
    assert elevated_functions == 0


# Connection reuse


def test_context_never_outlives_its_transaction(connect_as, tenant_a, tenant_b):
    """One physical connection is reused after success, errors, a timeout and a rollback."""
    database = connect_as("runtime", db_pool_size=1, db_max_overflow=0)

    def current():
        with database.transaction() as session:
            return session.execute(text("SELECT pg_backend_pid(), count(*) FROM campuses")).one()

    process, visible = current()
    assert visible == 0

    with database.tenant_transaction(tenant_a.id) as session:
        assert tenants_in(session, "campuses") == {tenant_a.id}
    assert current() == (process, 0)

    with pytest.raises(RuntimeError), database.tenant_transaction(tenant_a.id) as session:
        assert tenants_in(session, "campuses") == {tenant_a.id}
        raise RuntimeError
    assert current() == (process, 0)

    with denied(), database.tenant_transaction(tenant_a.id) as session:
        session.execute(text("SELECT * FROM pg_authid"))
    assert current() == (process, 0)

    with pytest.raises(OperationalError), database.tenant_transaction(tenant_a.id) as session:
        session.execute(text("SELECT pg_sleep(30)"))
    assert current() == (process, 0)

    with database.tenant_transaction(tenant_a.id) as session:
        assert tenants_in(session, "campuses") == {tenant_a.id}
        session.rollback()
    assert current() == (process, 0)

    with database.tenant_transaction(tenant_b.id) as session:
        assert tenants_in(session, "campuses") == {tenant_b.id}
    assert current() == (process, 0)


# Through the API


@pytest.fixture
def tenant_app(live_settings, tenant_a):
    """A test-only route. R0.1B.3 ships no domain endpoints."""
    identity = {"local_principal": "tester", "local_organization_id": tenant_a.id}
    app = create_app(live_settings.model_copy(update=identity))

    @app.get("/test/campuses")
    def campuses(session: TenantSession, fail: bool = False) -> list[str]:
        found = [str(tenant) for tenant in tenants_in(session, "campuses")]
        if fail:
            raise ApiError(409, "TEST_FAILURE", "Failed on purpose")
        return found

    return app


def test_client_cannot_choose_the_tenant(tenant_app, tenant_a, tenant_b):
    other = str(tenant_b.id)
    with local_client(tenant_app) as client:
        client.cookies.set("organization_id", other)
        response = client.get(
            f"/test/campuses?organization_id={other}&app.organization_id={other}",
            headers={"X-Organization-ID": other, "X-Tenant-ID": other, "Authorization": other},
        )
    assert response.json() == [str(tenant_a.id)]


def test_failed_request_releases_its_connection_and_context(tenant_app, tenant_a):
    database = tenant_app.state.database
    with local_client(tenant_app) as client:
        assert client.get("/test/campuses?fail=true").status_code == 409
        assert database.engine.pool.checkedout() == 0
        with database.transaction() as session:
            assert count(session, "campuses") == 0
        assert client.get("/test/campuses").json() == [str(tenant_a.id)]


def test_without_identity_the_request_is_refused(tenant_app, live_settings):
    tenant_app.state.settings = live_settings
    with local_client(tenant_app) as client:
        response = client.get("/test/campuses")
    assert response.status_code == 401
    assert response.json()["code"] == "IDENTITY_REQUIRED"
    with pytest.raises(ApiError):
        local_identity(live_settings)
