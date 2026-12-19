"""The boundary cases left by the Gate A review of 6685466 (B4-01 to B4-04 and B4-06)."""

import subprocess

import pytest
from sqlalchemy import event, text

from app.main import create_app
from app.models import Base
from app.modules.system.service import TRIGGERS
from seeding import loader
from seeding.loader import SeedRefused
from tests.conftest import local_client
from tests.integration.conftest import denied, writing
from tests.integration.test_drift_recovery import READY, repaired, state  # noqa: F401
from tests.integration.test_seeding import (  # noqa: F401
    BUILT,
    DEMO,
    ISOLATION,
    NOTHING,
    counts,
    open_as_seed,
)

pytestmark = pytest.mark.integration

LIMITED = ["runtime", "seed", "migrator"]


# B4-01: the script must stay inside the database it was pointed at.


def test_b4_01_other_databases_keep_their_sessions(connect_as, test_database, empty, repaired):  # noqa: F811
    here = {role: connect_as(role) for role in LIMITED}
    peer = {role: connect_as(role, db_name=empty) for role in LIMITED}
    before = {role: state(database)[0] for role, database in here.items()}
    with peer["seed"].engine.connect() as busy:
        busy.execute(text("SELECT set_config('app.probe', 'work in progress', true)"))
        peer_before = {role: state(peer[role])[0] for role in ("runtime", "migrator")}
        test_database.bootstrap("twinops_test")
        # The open transaction in the other database is still there.
        assert busy.scalar(text("SELECT current_setting('app.probe')")) == "work in progress"
    assert {role: state(peer[role])[0] for role in peer_before} == peer_before
    for role, database in here.items():
        database.engine.dispose()
        assert state(database)[0] != before[role]
    pids = ", ".join(map(str, before.values()))
    alive = f"SELECT count(*) FROM pg_stat_activity WHERE pid IN ({pids})"
    assert test_database.psql(alive) == "0"


def test_b4_01_settings_of_other_programs_are_reported_not_removed(
    online,
    test_database,
    empty,
    repaired,  # noqa: F811
):
    everyone = (
        "SELECT array_to_string(setconfig, ',') FROM pg_db_role_setting WHERE setrole = 0 AND"
    )
    test_database.psql("ALTER ROLE ALL SET work_mem = '6MB'")
    test_database.psql("ALTER ROLE ALL SET app.organization_id = 'x'")
    test_database.psql(f"ALTER DATABASE {empty} SET work_mem = '7MB'")
    test_database.psql("ALTER DATABASE twinops_test SET work_mem = '8MB'")
    try:
        with pytest.raises(subprocess.CalledProcessError) as error:
            test_database.bootstrap("twinops_test")
        assert "stored for every role on this server" in error.value.stderr
        assert test_database.psql(f"{everyone} setdatabase = 0") == "work_mem=6MB"
        database = "setdatabase = (SELECT oid FROM pg_database WHERE datname = '{}')"
        assert test_database.psql(f"{everyone} {database.format(empty)}") == "work_mem=7MB"
        assert test_database.psql(f"{everyone} {database.format('twinops_test')}") == ""
        assert online.get(READY).json()["code"] == "DATABASE_BASELINE_INVALID"
    finally:
        test_database.psql("ALTER ROLE ALL RESET work_mem")
    test_database.bootstrap("twinops_test")
    assert online.get(READY).status_code == 200


# B4-02: an integrity trigger that is gone, off or different.

CHANGED_TRIGGERS = [
    "DROP TRIGGER check_interval ON energy_readings",
    "DROP TRIGGER check_origin ON ingestion_batches",
    "DROP TRIGGER check_timezone ON campuses",
    "DROP TRIGGER fixed_columns ON meters",
    "ALTER TABLE energy_readings DISABLE TRIGGER check_interval",
    "ALTER TABLE energy_readings ENABLE REPLICA TRIGGER check_interval",
    # The right name and function, but only after a change and never after an insert.
    "CREATE OR REPLACE TRIGGER check_interval AFTER UPDATE ON energy_readings"
    " FOR EACH ROW EXECUTE FUNCTION check_reading_interval()",
    "CREATE OR REPLACE TRIGGER check_interval AFTER INSERT OR UPDATE ON energy_readings"
    " FOR EACH ROW EXECUTE FUNCTION check_batch_origin()",
    # Everything looks right except what the function does.
    "CREATE OR REPLACE FUNCTION check_reading_interval() RETURNS trigger"
    " LANGUAGE plpgsql SET search_path = '' AS 'BEGIN RETURN NULL; END'",
]


@pytest.mark.parametrize("change", CHANGED_TRIGGERS, ids=[c[:60] for c in CHANGED_TRIGGERS])
def test_b4_02_a_changed_trigger_stops_loading_and_readiness(
    test_database,
    empty,
    open_as_seed,  # noqa: F811
    live_settings,
    change,
):
    app = create_app(live_settings.model_copy(update={"db_name": empty}))
    with local_client(app) as client:
        assert client.get(READY).status_code == 200
        test_database.psql(change, database=empty)
        assert client.get(READY).json().get("code") == "DATABASE_BASELINE_INVALID"
    with pytest.raises(SeedRefused, match="a trigger is missing, switched off or different"):
        loader.load(open_as_seed(empty), (DEMO, ISOLATION), BUILT)
    assert counts(test_database, empty) == NOTHING


def test_b4_02_expected_triggers_cover_every_rule_in_the_schema():
    by_table = {(table, name) for table, name, _, _ in TRIGGERS}
    assert {
        ("campuses", "check_timezone"),
        ("ingestion_batches", "check_origin"),
        ("energy_readings", "check_interval"),
    } < by_table
    assert {table for table, name in by_table if name == "fixed_columns"} == {
        "buildings",
        "campuses",
        "data_sources",
        "meters",
    }


# B4-03: a load that succeeds into a database the API cannot open.


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        ("REVOKE CONNECT ON DATABASE {name} FROM twinops_runtime", "cannot connect"),
        ("REVOKE CONNECT ON DATABASE {name} FROM twinops_migrator", "cannot connect"),
        ("REVOKE USAGE ON SCHEMA public FROM twinops_runtime", "cannot connect"),
    ],
)
def test_b4_03_missing_access_stops_the_load(
    test_database,
    empty,
    open_as_seed,  # noqa: F811
    change,
    problem,
):
    test_database.psql(change.format(name=empty), database=empty)
    with pytest.raises(SeedRefused, match=problem):
        loader.load(open_as_seed(empty), (DEMO, ISOLATION), BUILT)
    assert counts(test_database, empty) == NOTHING
    test_database.bootstrap(empty)
    loader.check(open_as_seed(empty))


def test_b4_03_readiness_does_not_trust_an_old_connection(online, test_database, repaired):  # noqa: F811
    """The pooled connection still works, but no new one could be opened."""
    assert online.get(READY).status_code == 200
    test_database.psql("REVOKE CONNECT ON DATABASE twinops_test FROM twinops_runtime")
    assert online.get(READY).json().get("code") == "DATABASE_BASELINE_INVALID"
    test_database.bootstrap("twinops_test")
    assert online.get(READY).status_code == 200


@pytest.mark.parametrize("connection", ["pooled", "fresh"])
def test_b5_03_readiness_notices_a_role_that_may_not_log_in(
    live_settings,
    online,
    test_database,
    repaired,  # noqa: F811
    connection,
):
    """An open connection keeps working after NOLOGIN, so only the role itself can tell."""
    assert online.get(READY).status_code == 200
    pool = online.app.state.database.engine.pool
    assert pool.checkedin() == 1
    test_database.psql("ALTER ROLE twinops_runtime NOLOGIN")
    if connection == "pooled":
        expected = "DATABASE_BASELINE_INVALID"
    else:
        online.app.state.database.engine.dispose()
        expected = "DATABASE_UNAVAILABLE"  # PostgreSQL refuses the login itself
    refused = online.get(READY)
    assert (refused.status_code, refused.json()["code"]) == (503, expected)
    assert not any(word in refused.text.lower() for word in ("twinops_runtime", "login", "role"))
    assert online.get("/health/live").status_code == 200

    test_database.psql("ALTER ROLE twinops_runtime LOGIN")
    assert online.get(READY).status_code == 200
    with local_client(create_app(live_settings)) as newcomer:
        assert newcomer.get(READY).status_code == 200


# B4-04: a stray policy made the revision table look like a tenant table.


@pytest.mark.parametrize("grant", ["INSERT", "INSERT (version_num)"])
@pytest.mark.parametrize("name", ["stray", "tenant_isolation"])
def test_b4_04_revision_table_is_repaired_despite_a_policy(
    test_database,
    empty,
    connect_as,
    open_as_seed,  # noqa: F811
    grant,
    name,
):
    test_database.psql(
        f"CREATE POLICY {name} ON alembic_version FOR SELECT USING (true)", database=empty
    )
    test_database.psql(f"GRANT {grant} ON alembic_version TO twinops_seed", database=empty)
    with pytest.raises(subprocess.CalledProcessError) as error:
        test_database.bootstrap(empty)
    assert "alembic_version has a row-level security policy" in error.value.stderr
    with denied(), writing(connect_as("seed", db_name=empty), None) as session:
        session.execute(text("INSERT INTO alembic_version VALUES ('forged')"))

    test_database.psql(f"DROP POLICY {name} ON alembic_version", database=empty)
    test_database.bootstrap(empty)
    loader.check(open_as_seed(empty))


# B4-06: every query names its organization, and a leak still shows.


def test_b4_06_loader_reads_name_their_organization(empty, open_as_seed):  # noqa: F811
    database, reads = open_as_seed(empty), []

    @event.listens_for(database.engine, "before_cursor_execute")
    def record(connection, cursor, statement, *_):
        if statement.startswith("SELECT") and any(
            f"FROM {table}" in statement for table in Base.metadata.tables
        ):
            reads.append(statement)

    with database.transaction() as session:
        loader.load_organization(session, ISOLATION, BUILT)
    assert len(reads) >= 2 * len(Base.metadata.tables)
    assert all("WHERE" in statement for statement in reads)


def test_b4_06_a_leak_between_organizations_is_still_found(
    test_database,
    seeded,
    open_as_seed,  # noqa: F811
    monkeypatch,
):
    """Without the checks before loading, the comparison alone must notice."""
    monkeypatch.setattr(loader, "find_problems", lambda _: [])
    test_database.psql("ALTER POLICY tenant_isolation ON alerts USING (true)", database=seeded)
    with pytest.raises(SeedRefused, match="alerts: 1 from another organization"):
        loader.load(open_as_seed(seeded), (DEMO, ISOLATION), BUILT)
