"""The three privilege-drift defects left by the Gate A re-review of 10a2021 (F1-01 to F1-03)."""

import pytest
from sqlalchemy import text

from app.errors import ApiError
from tests.conftest import local_client
from tests.integration.conftest import denied, writing
from tests.integration.test_tenant_security import tenants_in

pytestmark = pytest.mark.integration

SESSION = text("SELECT pg_backend_pid(), current_setting('app.organization_id', true)")
READY = "/health/ready"


@pytest.fixture
def repaired(test_database):
    """Whatever a test breaks, the administrator's script has to be enough to repair it."""
    yield
    test_database.bootstrap("twinops_test")


def state(database):
    """The session as PostgreSQL handed it over, before this project sets anything."""
    with database.engine.connect() as connection:
        return connection.execute(SESSION).one()


# F1-01: a default organization set by an administrator outlives its repair in open sessions.

DEFAULTS = [
    "ALTER ROLE twinops_runtime IN DATABASE twinops_test SET app.organization_id = '{}'",
    "ALTER ROLE twinops_runtime SET app.organization_id = '{}'",
    "ALTER DATABASE twinops_test SET app.organization_id = '{}'",
    "ALTER ROLE ALL SET app.organization_id = '{}'",
]


@pytest.mark.parametrize("change", DEFAULTS)
def test_f1_01_repair_also_ends_sessions_opened_before_it(
    connect_as, online_app, test_database, tenant_a, tenant_b, repaired, change
):
    test_database.psql(change.format(tenant_a.id))
    database = connect_as("runtime", db_pool_size=1, db_max_overflow=0)
    before, inherited = state(database)
    assert inherited == str(tenant_a.id)  # the reviewer's starting point
    with local_client(online_app) as client:
        assert client.get(READY).json()["code"] == "DATABASE_BASELINE_INVALID"
        test_database.bootstrap("twinops_test")
        assert client.get(READY).status_code == 200

    after, remaining = state(database)
    assert after != before and not remaining
    for tenant in (tenant_a, tenant_b):
        with database.tenant_transaction(tenant.id) as session:
            assert tenants_in(session, "campuses") == {tenant.id}
        with database.transaction() as session:
            assert session.execute(SESSION).one() == (after, "")
            assert tenants_in(session, "campuses") == set()


@pytest.mark.parametrize("change", DEFAULTS)
def test_f1_01_a_default_organization_is_never_used(
    connect_as, test_database, tenant_a, tenant_b, repaired, change
):
    test_database.psql(change.format(tenant_a.id))
    database = connect_as("runtime", db_pool_size=1, db_max_overflow=0)
    unsafe = pytest.raises(ApiError, match="DATABASE_BASELINE_INVALID")
    with unsafe, database.transaction() as session:
        pytest.fail(f"visible: {tenants_in(session, 'campuses')}")
    with pytest.raises(ApiError), database.tenant_transaction(tenant_b.id):
        pytest.fail("an unsafe connection was used")


def test_f1_01_a_contaminated_session_is_discarded(connect_as, tenant_a, tenant_b):
    """One session is dirty and the database itself is fine, so the next attempt works."""
    database = connect_as("runtime", db_pool_size=1, db_max_overflow=0)
    with database.engine.begin() as connection:
        sql = text("SELECT pg_backend_pid(), set_config('app.organization_id', :id, false)")
        dirty = connection.execute(sql, {"id": str(tenant_a.id)}).one()
    assert state(database) == dirty
    with pytest.raises(ApiError), database.transaction():
        pytest.fail("the dirty session was used")
    clean, context = state(database)
    assert clean != dirty[0] and not context
    with database.tenant_transaction(tenant_b.id) as session:
        assert tenants_in(session, "campuses") == {tenant_b.id}


def test_bootstrap_ends_every_limited_session_and_keeps_data(
    connect_as, test_database, tenant_a, repaired
):
    roles = ["runtime", "seed", "migrator"]
    before = {role: state(connect_as(role))[0] for role in roles}
    for _ in range(2):  # and can be repeated
        test_database.bootstrap("twinops_test")
    pids = ", ".join(map(str, before.values()))
    assert test_database.psql(f"SELECT count(*) FROM pg_stat_activity WHERE pid IN ({pids})") == "0"
    with connect_as("runtime").tenant_transaction(tenant_a.id) as session:
        assert tenants_in(session, "energy_readings") == {tenant_a.id}


# F1-02: privileges that do not belong to a table.


@pytest.mark.parametrize("grantee", ["PUBLIC", "twinops_runtime"])
@pytest.mark.parametrize(
    "privilege",
    [
        "UPDATE ON SEQUENCE energy_readings_id_seq",
        "SELECT ON SEQUENCE energy_readings_id_seq",
        "USAGE ON SEQUENCE energy_readings_id_seq",
        "EXECUTE ON FUNCTION pg_logical_emit_message(boolean, text, bytea, boolean)",
        "EXECUTE ON FUNCTION pg_logical_emit_message(boolean, text, text, boolean)",
    ],
)
def test_f1_02_readiness_notices_every_protected_privilege(
    online, test_database, repaired, privilege, grantee
):
    assert online.get(READY).status_code == 200
    test_database.psql(f"GRANT {privilege} TO {grantee}")
    assert online.get(READY).json().get("code") == "DATABASE_BASELINE_INVALID"
    test_database.bootstrap("twinops_test")
    assert online.get(READY).status_code == 200


# F1-03: what may be written outside the tenant tables.


@pytest.mark.parametrize(
    "grant",
    [
        "INSERT ON alembic_version TO twinops_seed",
        "INSERT (version_num) ON alembic_version TO twinops_seed",
        "ALL ON alembic_version TO twinops_seed",
        "INSERT ON alembic_version TO PUBLIC",
    ],
)
def test_f1_03_bootstrap_protects_the_revision_table(seed, test_database, repaired, grant):
    test_database.psql(f"GRANT {grant}")
    test_database.bootstrap("twinops_test")
    with denied(), writing(seed, None) as session:
        session.execute(text("INSERT INTO alembic_version VALUES ('forged')"))
    grants = test_database.psql(
        "SELECT relname, has_any_column_privilege('twinops_seed', oid, 'INSERT'),"
        " has_table_privilege('twinops_seed', oid, 'SELECT'),"
        " has_any_column_privilege('twinops_seed', oid, 'UPDATE, REFERENCES'),"
        " has_table_privilege('twinops_seed', oid, 'DELETE, TRUNCATE, TRIGGER, MAINTAIN')"
        " FROM pg_class WHERE relnamespace = 'public'::regnamespace AND relkind = 'r' ORDER BY 1"
    ).splitlines()
    assert len(grants) == 10
    assert all(
        row == f"{row.split('|')[0]}|{'f' if row.startswith('alembic') else 't'}|t|f|f"
        for row in grants
    )
