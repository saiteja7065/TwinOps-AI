"""The loader: repeatable, all or nothing, never overwriting, and only on a safe database."""

import threading
import time
from datetime import UTC, datetime

import pytest
from sqlalchemy import event, text
from sqlalchemy.exc import DBAPIError, OperationalError

from app.db import Database
from app.errors import ApiError
from app.main import create_app
from app.models import Base, EnergyReading
from seeding import __main__ as command
from seeding import dataset, loader
from seeding.loader import SeedRefused
from seeding.settings import SeedSettings
from tests.conftest import TEST_PORT, local_client

pytestmark = pytest.mark.integration

TABLES = sorted(Base.metadata.tables)
DEMO, ISOLATION = dataset.build()
BUILT = (datetime.now(UTC), datetime.now(UTC))
EXPECTED = {
    model.__tablename__: len(rows) + len(ISOLATION.rows[model]) for model, rows in DEMO.rows.items()
}
NOTHING = dict.fromkeys(TABLES, 0)


@pytest.fixture
def open_as_seed(test_database):
    opened = []

    def connect(name):
        settings = SeedSettings(
            _env_file=None,
            db_port=TEST_PORT,
            db_name=name,
            db_password=test_database.secret("seed"),
        )
        database = Database(settings, program="twinops-seed", read_only=False)
        opened.append(database)
        return database

    yield connect
    for database in opened:
        database.dispose()


def counts(test_database, name):
    """Counted by the administrator, who sees every organization."""
    union = " UNION ALL ".join(f"SELECT '{table}', count(*) FROM {table}" for table in TABLES)
    lines = test_database.psql(union, database=name).splitlines()
    return {table: int(count) for table, count in (line.split("|") for line in lines)}


def content(test_database, name):
    """Every stored byte, load times included."""
    hashes = ", ".join(
        f"(SELECT md5(string_agg(t::text, '' ORDER BY t::text)) FROM {table} t)" for table in TABLES
    )
    return test_database.psql(f"SELECT {hashes}", database=name)


# The command and repeated runs


def test_exact_counts_by_organization(test_database, reference):
    query = (
        "SELECT slug, (SELECT count(*) FROM energy_readings WHERE organization_id = o.id),"
        " (SELECT count(*) FROM alerts WHERE organization_id = o.id),"
        " (SELECT count(*) FROM buildings WHERE organization_id = o.id)"
        " FROM organizations o ORDER BY slug"
    )
    assert test_database.psql(query, database=reference).splitlines() == [
        "isolation-test|48|1|1",
        "twinops-demo|23040|7|8",
    ]
    assert counts(test_database, reference) == EXPECTED
    assert EXPECTED == {
        "organizations": 2,
        "campuses": 3,
        "buildings": 9,
        "meters": 18,
        "data_sources": 2,
        "ingestion_batches": 4,
        "tariffs": 3,
        "energy_readings": 23088,
        "alerts": 8,
    }


def test_command_repeats_without_changing_a_byte(test_database, seeded):
    before = content(test_database, seeded)
    for _ in range(2):
        done = test_database.seeding(database=seeded)
        assert done.returncode == 0, done.stderr
        assert done.stdout.count("Already present and identical") == 2
        assert dataset.DATASET_SHA256 in done.stdout
        assert test_database.passwords["seed"] not in done.stdout + done.stderr
    assert content(test_database, seeded) == before


def test_two_fresh_databases_get_identical_content(test_database, reference, empty, open_as_seed):
    results = loader.load(open_as_seed(empty), (DEMO, ISOLATION), BUILT)
    assert [result.inserted for result in results] == [True, True]
    batches = "SELECT id, content_sha256, row_count FROM ingestion_batches ORDER BY id"
    readings = (
        "SELECT md5(string_agg(concat_ws('|', meter_id, interval_start, value, quality), ','"
        " ORDER BY meter_id, interval_start)) FROM energy_readings"
    )
    for query in (batches, readings):
        assert test_database.psql(query, database=empty) == test_database.psql(
            query, database=reference
        )


def test_check_option_changes_nothing(test_database, empty):
    done = test_database.seeding("--check", database=empty)
    assert (done.returncode, done.stderr) == (0, "")
    assert counts(test_database, empty) == NOTHING


def test_wrong_password_is_a_short_safe_message(test_database, empty, monkeypatch, capsys):
    secret = "a-wrong-password-for-the-test"
    for key, value in {"PORT": TEST_PORT, "NAME": empty, "PASSWORD": secret}.items():
        monkeypatch.setenv(f"TWINOPS_SEED_DB_{key}", str(value))
    assert command.main([]) == 1
    error = capsys.readouterr().err
    assert error == "No row was added or changed. PostgreSQL stopped the load: OperationalError\n"


def test_starting_the_api_loads_nothing(test_database, empty, live_settings):
    app = create_app(live_settings.model_copy(update={"db_name": empty}))
    with local_client(app) as client:
        assert client.get("/health/ready").status_code == 200
    assert counts(test_database, empty) == NOTHING


# Existing content that differs

CONFLICTS = {
    "one value": (
        "UPDATE energy_readings SET value = value + 0.000001 WHERE (organization_id, id) ="
        " (SELECT organization_id, min(id) FROM energy_readings GROUP BY 1 ORDER BY 1 LIMIT 1)",
        "energy_readings: 1 missing, 1 unexpected",
    ),
    "a missing hour": (
        "DELETE FROM energy_readings WHERE (organization_id, id) ="
        " (SELECT organization_id, max(id) FROM energy_readings GROUP BY 1 ORDER BY 1 LIMIT 1)",
        "energy_readings: 1 missing, 0 unexpected",
    ),
    "quality": (
        "UPDATE energy_readings SET quality = 'suspect'"
        f" WHERE organization_id = '{DEMO.id}' AND interval_start = '2026-12-01 18:30Z'",
        "energy_readings: 16 missing, 16 unexpected",
    ),
    "an edited alert": (
        "UPDATE alerts SET title = 'private text' WHERE severity = 'medium'",
        "alerts: 2 missing, 2 unexpected",
    ),
    "an extra campus": (
        "INSERT INTO campuses (organization_id, name, code, timezone)"
        f" VALUES ('{DEMO.id}', 'Other', 'other', 'UTC')",
        "campuses: 0 missing, 1 unexpected",
    ),
    "another price": ("UPDATE tariffs SET rate = 9", "tariffs: 2 missing, 2 unexpected"),
    "another hash": (
        "UPDATE ingestion_batches SET content_sha256 = repeat('0', 64) WHERE row_count = 23040",
        "ingestion_batches: 1 missing, 1 unexpected",
    ),
}


@pytest.mark.parametrize(("change", "message"), CONFLICTS.values(), ids=CONFLICTS)
def test_conflicting_content_is_refused_and_kept(test_database, seeded, change, message):
    test_database.psql(change, database=seeded)
    before = content(test_database, seeded)
    done = test_database.seeding(database=seeded)
    assert done.returncode == 1
    assert message in done.stderr and "private text" not in done.stderr
    assert content(test_database, seeded) == before


def test_a_conflict_in_the_second_organization_undoes_the_first(test_database, empty, open_as_seed):
    slug = "INSERT INTO organizations (id, name, slug) VALUES ('{}', 'Other', 'other')"
    test_database.psql(slug.format(ISOLATION.id), database=empty)
    with pytest.raises(SeedRefused, match="Isolation Test"):
        loader.load(open_as_seed(empty), (DEMO, ISOLATION), BUILT)
    assert counts(test_database, empty) == NOTHING | {"organizations": 1}


def test_a_name_taken_by_another_organization_is_refused(test_database, empty):
    sql = "INSERT INTO organizations (name, slug) VALUES ('Other', 'isolation-test')"
    test_database.psql(sql, database=empty)
    done = test_database.seeding(database=empty)
    assert (done.returncode, done.stderr) == (
        1,
        "No row was added or changed. PostgreSQL stopped the load: UniqueViolation\n",
    )
    assert counts(test_database, empty) == NOTHING | {"organizations": 1}


# Interrupted loads


def test_an_error_halfway_leaves_nothing_and_a_retry_works(
    test_database, empty, open_as_seed, monkeypatch
):
    original, done = loader.insert_rows, []

    def fail_at_alerts(session, model, rows):
        if model.__tablename__ == "alerts":
            assert session.scalar(text("SELECT count(*) FROM energy_readings")) == 23040
            raise RuntimeError("interrupted")
        original(session, model, rows)
        done.append(model)

    monkeypatch.setattr(loader, "insert_rows", fail_at_alerts)
    database = open_as_seed(empty)
    with pytest.raises(RuntimeError, match="interrupted"):
        loader.load(database, (DEMO, ISOLATION), BUILT)
    assert EnergyReading in done
    assert counts(test_database, empty) == NOTHING
    monkeypatch.undo()
    loader.load(database, (DEMO, ISOLATION), BUILT)
    assert counts(test_database, empty) == EXPECTED


def test_a_killed_connection_leaves_nothing(test_database, empty, open_as_seed):
    database, statements = open_as_seed(empty), []

    @event.listens_for(database.engine, "before_cursor_execute")
    def kill_after_forty_batches(connection, cursor, statement, *_):
        if statement.startswith("INSERT INTO energy_readings"):
            statements.append(statement)
            if len(statements) == 40:
                pid = connection.connection.driver_connection.info.backend_pid
                test_database.psql(f"SELECT pg_terminate_backend({pid}, 5000)")

    with pytest.raises(OperationalError):
        loader.load(database, (DEMO, ISOLATION), BUILT)
    assert len(statements) == 40
    assert counts(test_database, empty) == NOTHING
    event.remove(database.engine, "before_cursor_execute", kill_after_forty_batches)
    loader.load(database, (DEMO, ISOLATION), BUILT)
    assert counts(test_database, empty) == EXPECTED


def test_a_second_loader_stops_instead_of_waiting(test_database, empty, open_as_seed, monkeypatch):
    original, holding, release = loader.insert_rows, threading.Event(), threading.Event()

    def pause(session, model, rows):
        original(session, model, rows)
        holding.set()
        assert release.wait(8)

    monkeypatch.setattr(loader, "insert_rows", pause)
    first = threading.Thread(
        target=loader.load, args=(open_as_seed(empty), (ISOLATION,), BUILT), daemon=True
    )
    first.start()
    assert holding.wait(10)
    started = time.monotonic()
    with pytest.raises(SeedRefused, match="Another load"):
        loader.load(open_as_seed(empty), (ISOLATION,), BUILT)
    assert time.monotonic() - started < 2
    release.set()
    first.join(20)
    assert counts(test_database, empty)["energy_readings"] == 48


# The safety checks. Every change must stop the load before a row is written.

POLICY = "ON alerts USING (true) WITH CHECK (true)"
LOOSE_READ = (
    "ALTER POLICY tenant_isolation ON buildings USING"
    " (organization_id = NULLIF(current_setting('app.organization_id', true), '')::uuid OR true)"
)
UNSAFE = [
    (LOOSE_READ, "a policy differs"),
    ("ALTER POLICY tenant_isolation ON alerts WITH CHECK (true)", "a policy differs"),
    ("ALTER POLICY tenant_isolation ON alerts TO twinops_seed", "a policy differs"),
    (f"CREATE POLICY extra {POLICY}", "a policy differs"),
    ("DROP POLICY tenant_isolation ON alerts", "a policy differs"),
    ("ALTER TABLE alerts NO FORCE ROW LEVEL SECURITY", "row-level security differ"),
    ("ALTER TABLE alerts DISABLE ROW LEVEL SECURITY", "row-level security differ"),
    ("ALTER TABLE alerts OWNER TO twinops_bootstrap", "owner"),
    ("CREATE TABLE extra (id int)", "the tables"),
    ("GRANT INSERT ON alembic_version TO twinops_seed", "grant differs"),
    ("GRANT INSERT ON alerts TO twinops_runtime", "grant differs"),
    ("GRANT UPDATE ON alerts TO twinops_seed", "grant differs"),
    ("GRANT SELECT ON alerts TO PUBLIC", "grant differs"),
    ("GRANT SELECT ON alerts TO twinops_seed WITH GRANT OPTION", "grant differs"),
    ("REVOKE INSERT ON alerts FROM twinops_seed", "grant differs"),
    ("REVOKE SELECT ON alembic_version FROM twinops_seed", "grant differs"),
    ("GRANT UPDATE ON SEQUENCE energy_readings_id_seq TO PUBLIC", "grant differs"),
    ("GRANT UPDATE (title) ON alerts TO twinops_seed", "a column has its own grant"),
    ("GRANT CREATE ON SCHEMA public TO twinops_seed", "may create objects"),
    ("GRANT TEMPORARY ON DATABASE {name} TO PUBLIC", "may create objects"),
    (
        "GRANT EXECUTE ON FUNCTION pg_logical_emit_message(boolean, text, text, boolean) TO PUBLIC",
        "a protected function",
    ),
    ("GRANT EXECUTE ON FUNCTION lo_create(oid) TO twinops_seed", "a protected function"),
    (
        "ALTER TABLE energy_readings DISABLE TRIGGER check_interval",
        "a trigger is missing, switched off",
    ),
    ("ALTER FUNCTION check_batch_origin() SECURITY DEFINER", "owner's privileges"),
    ("ALTER DATABASE {name} SET work_mem = '8MB'", "a default setting"),
    ("ALTER ROLE twinops_runtime IN DATABASE {name} SET work_mem = '8MB'", "a default setting"),
    (
        "ALTER DEFAULT PRIVILEGES FOR ROLE twinops_migrator GRANT ALL ON TABLES TO twinops_seed",
        "default privileges",
    ),
    ("UPDATE alembic_version SET version_num = '0001'", "schema revision"),
]


@pytest.mark.parametrize(("change", "problem"), UNSAFE, ids=[change[:60] for change, _ in UNSAFE])
def test_an_unsafe_database_is_not_loaded(test_database, empty, open_as_seed, change, problem):
    loader.check(open_as_seed(empty))
    test_database.psql(change.format(name=empty), database=empty)
    with pytest.raises(SeedRefused, match=problem):
        loader.load(open_as_seed(empty), (DEMO, ISOLATION), BUILT)
    assert counts(test_database, empty) == NOTHING


@pytest.mark.parametrize(
    ("change", "undo", "problem"),
    [
        (
            "ALTER ROLE twinops_runtime BYPASSRLS",
            "ALTER ROLE twinops_runtime NOBYPASSRLS",
            "elevated attribute",
        ),
        (
            "GRANT twinops_migrator TO twinops_seed",
            "REVOKE twinops_migrator FROM twinops_seed",
            "a membership",
        ),
    ],
)
def test_an_unsafe_role_stops_the_load(test_database, empty, open_as_seed, change, undo, problem):
    """Roles belong to the whole server, so these are undone even if the test fails."""
    test_database.psql(change)
    try:
        with pytest.raises(SeedRefused, match=problem):
            loader.load(open_as_seed(empty), (DEMO, ISOLATION), BUILT)
    finally:
        test_database.psql(undo)
    assert counts(test_database, empty) == NOTHING


def test_a_default_organization_stops_the_load(test_database, empty):
    sql = f"ALTER DATABASE {empty} SET app.organization_id = '{DEMO.id}'"
    test_database.psql(sql)
    done = test_database.seeding(database=empty)
    assert done.returncode == 1 and "expected baseline" in done.stderr
    assert counts(test_database, empty) == NOTHING


def test_behaviour_is_tested_even_if_the_configuration_looks_right(
    test_database, empty, open_as_seed, monkeypatch
):
    """The second group of checks does not rely on the first."""
    test_database.psql(LOOSE_READ.replace("buildings", "campuses"), database=empty)
    monkeypatch.setattr("seeding.preflight.CHECKS", loader.find_problems.__globals__["CHECKS"][1:])
    loader.check(open_as_seed(empty))  # campuses are not what the probe reads
    test_database.psql("ALTER POLICY tenant_isolation ON organizations USING (true)", empty)
    with pytest.raises(SeedRefused, match="one organization can see another"):
        loader.check(open_as_seed(empty))
    test_database.psql("ALTER POLICY tenant_isolation ON campuses WITH CHECK (true)", empty)
    with pytest.raises(SeedRefused, match="one organization can add rows to another"):
        loader.check(open_as_seed(empty))
    assert counts(test_database, empty) == NOTHING


def test_the_wrong_role_cannot_load(empty, connect_as, test_database):
    for role in ("runtime", "migrator"):
        with pytest.raises(SeedRefused, match="not the plain seed role"):
            loader.load(connect_as(role, db_name=empty), (DEMO, ISOLATION), BUILT)
    assert counts(test_database, empty) == NOTHING


def test_existing_limits_still_apply_to_the_loader(empty, open_as_seed):
    database = open_as_seed(empty)
    query = text(
        "SELECT current_setting('statement_timeout'), current_setting('lock_timeout'),"
        " current_setting('idle_in_transaction_session_timeout')"
    )
    with database.transaction() as session:
        assert session.execute(query).one() == ("5s", "2s", "10s")
    with pytest.raises(DBAPIError), database.transaction() as session:
        session.execute(text("SELECT pg_sleep(30)"))
    with pytest.raises(ApiError), database.transaction(DEMO.id) as session:
        raise ApiError(409, "TEST", "rolled back like any other error")
