"""B5-05: a database rebuilt from a logical backup works, and a damaged one is still refused."""

import importlib.util
import subprocess
import uuid

import pytest

from app.main import create_app
from app.modules.system.service import RESTORED_FORMS, TRIGGERS, TRIGGERS_FOUND
from seeding import loader
from seeding.dataset import build
from seeding.loader import SeedRefused
from tests.conftest import BACKEND, local_client
from tests.integration.conftest import assert_problem, get
from tests.integration.test_gate_a_b4 import CHANGED_TRIGGERS
from tests.integration.test_seeding import open_as_seed  # noqa: F401

pytestmark = pytest.mark.integration

DEMO, ISOLATION = build()
READY = "/health/ready"
MAIN = "campuses/f61370cf-74ab-5f49-bf49-1c4110a62f98"
ALERT = "alerts/3f14a70c-1cb2-5ee9-996e-d1869c9c526f"
CONDITION = (
    "SELECT pg_get_triggerdef(oid) FROM pg_trigger"
    " WHERE tgname = 'fixed_columns' AND tgrelid = 'meters'::regclass"
)
FIXED = {
    "organization_id": "gen_random_uuid()",
    "building_id": "gen_random_uuid()",
    "resource": "'water'",
    "measurement_kind": "'other'",
    "unit": "'MWh'",
    "interval_seconds": "interval_seconds + 1",
    "aggregation_role": "'other'",
}


@pytest.fixture(scope="session")
def restored(test_database, reference):
    test_database.restore(reference, "twinops_restored")
    return "twinops_restored"


@pytest.fixture
def damaged(test_database, restored):
    """A private copy of the restored database. A copy keeps the restored form of every rule."""
    name = f"twinops_{uuid.uuid4().hex[:12]}"
    test_database.copy(restored, name)
    yield name
    test_database.drop(name)


@pytest.fixture(scope="session")
def recovery():
    path = BACKEND.parent / "scripts" / "database_recovery.py"
    spec = importlib.util.spec_from_file_location("database_recovery", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def triggers(test_database, name):
    lines = test_database.psql(str(TRIGGERS_FOUND), database=name).splitlines()
    return {tuple(line.split("|")) for line in lines}


def test_the_restored_form_is_the_only_difference(test_database, reference, restored):
    """If PostgreSQL ever stops changing the text, this says that the exception can go."""
    assert triggers(test_database, reference) == TRIGGERS
    ((second, first),) = RESTORED_FORMS.items()
    assert triggers(test_database, restored) == TRIGGERS - {first} | {second}


def test_both_forms_make_the_same_comparisons(test_database, reference, restored):
    """Seven comparisons joined only by OR mean the same however they are grouped."""
    before, after = (test_database.psql(CONDITION, database=n) for n in (reference, restored))
    assert before != after
    assert before.replace("(", "").replace(")", "") == after.replace("(", "").replace(")", "")
    condition = after.partition(" WHEN ")[2].partition(" EXECUTE ")[0]
    assert condition.count(" IS DISTINCT FROM ") == len(FIXED)
    assert condition.count(" OR ") == len(FIXED) - 1
    assert " AND " not in condition and "NOT" not in condition


@pytest.mark.parametrize("column", FIXED)
def test_every_fixed_column_is_still_protected(test_database, restored, column):
    change = f"UPDATE meters SET {column} = {FIXED[column]}"
    with pytest.raises(subprocess.CalledProcessError) as error:
        test_database.psql(change, database=restored)
    assert "this column cannot be changed" in error.value.stderr


@pytest.mark.parametrize(
    ("statement", "rule"),
    [
        ("UPDATE campuses SET timezone = 'Nowhere/None'", "not a known IANA zone"),
        ("UPDATE energy_readings SET interval_end = interval_end + interval '1 hour'", "interval"),
        ("UPDATE ingestion_batches SET generator_version = NULL", "generator|provenance|synthetic"),
    ],
)
def test_the_other_rules_still_refuse_bad_rows(test_database, restored, statement, rule):
    with pytest.raises(subprocess.CalledProcessError) as error:
        test_database.psql(statement, database=restored)
    assert "ERROR" in error.value.stderr
    assert any(word in error.value.stderr for word in rule.split("|")), error.value.stderr


def test_a_column_that_may_change_still_can(test_database, damaged):
    test_database.psql("UPDATE meters SET name = 'Renamed'", database=damaged)
    assert test_database.psql("SELECT DISTINCT name FROM meters", database=damaged) == "Renamed"


def test_rows_schema_and_rights_are_the_same(test_database, reference, restored, recovery):
    def of(name):
        def psql(sql):
            return test_database.psql(sql, database=name)

        return recovery.row_hashes(psql), recovery.catalog(psql)

    (rows, expected), (restored_rows, found) = of(reference), of(restored)
    assert rows == restored_rows
    for kind, objects in expected.items():
        assert objects, kind
        assert recovery.differences(kind, objects, found[kind]) == []
    assert rows[f"energy_readings of {DEMO.id}"][0] == 23_040
    assert rows[f"energy_readings of {ISOLATION.id}"][0] == 48
    assert sum(count for count, _ in rows.values()) == 23_137
    assert len(found["row-level security"]) == 10
    assert len(found["triggers"]) == len(TRIGGERS)


def test_every_program_accepts_a_restored_database(test_database, restored, client_for):
    client = client_for(DEMO.id, database=restored)
    assert client.get(READY).status_code == 200
    assert test_database.seeding("--check", database=restored).returncode == 0
    test_database.migrate("check", database=restored)
    again = test_database.seeding(database=restored)
    assert again.returncode == 0
    assert again.stdout.count("Already present and identical") == 2


def test_the_api_answers_the_same(client_for, reference, restored):
    before, after = (client_for(DEMO.id, database=name) for name in (reference, restored))
    paths = ["context", "campuses", f"{MAIN}/buildings", "alerts", ALERT]
    paths += [f"{MAIN}/energy/overview?period={period}" for period in ("24h", "7d", "30d")]
    same_request = {"X-Request-ID": "restore-test"}
    for path in paths:
        assert get(before, path, headers=same_request) == get(after, path, headers=same_request)
    # The Main Campus values the owner accepted in R0.1B.6.
    data = get(after, f"{MAIN}/energy/overview")["data"]
    assert data["energy"]["current"]["value"] == 4868.001447
    assert data["energy"]["previous"]["value"] == 4211.835133


def test_organizations_stay_apart_after_a_restore(client_for, restored):
    client = client_for(ISOLATION.id, database=restored)
    assert len(get(client, "campuses")["data"]) == 1
    assert_problem(client, MAIN, 404, "RESOURCE_NOT_FOUND")
    assert_problem(client, ALERT, 404, "RESOURCE_NOT_FOUND")


def test_a_second_restore_changes_nothing_more(test_database, restored):
    name = f"twinops_{uuid.uuid4().hex[:12]}"
    test_database.restore(restored, name)
    try:
        assert triggers(test_database, name) == triggers(test_database, restored)
    finally:
        test_database.drop(name)


def test_a_restore_over_existing_tables_changes_nothing(test_database, damaged, recovery):
    """The guide promises this, in case someone picks the wrong database."""

    def psql(sql):
        return test_database.psql(sql, database=damaged)

    psql("UPDATE campuses SET name = 'Newer than the backup'")
    before = recovery.row_hashes(psql), recovery.catalog(psql)
    login = "-U twinops_bootstrap -d"
    command = (
        f"pg_dump -Fc {login} twinops_reference"
        f" | pg_restore --exit-on-error --single-transaction {login} {damaged}"
    )
    with pytest.raises(subprocess.CalledProcessError) as error:
        test_database.compose("exec", "-T", "postgres", "sh", "-c", command)
    assert "already exists" in error.value.stderr
    assert (recovery.row_hashes(psql), recovery.catalog(psql)) == before


def test_without_bootstrap_a_restore_is_not_ready(test_database, restored, client_for):
    """A dump does not say who may connect, so the written procedure needs that step."""
    name = f"twinops_{uuid.uuid4().hex[:12]}"
    test_database.psql(f'CREATE DATABASE "{name}" TEMPLATE "{restored}"')
    try:
        response = client_for(DEMO.id, database=name).get(READY)
        assert (response.status_code, response.json()["code"]) == (503, "DATABASE_BASELINE_INVALID")
    finally:
        test_database.drop(name)


def flat(comparisons, function="reject_fixed_column_change"):
    """The restored trigger, written again with something different."""
    return (
        "CREATE OR REPLACE TRIGGER fixed_columns BEFORE UPDATE ON meters FOR EACH ROW"
        f" WHEN ({comparisons}) EXECUTE FUNCTION {function}()"
    )


COMPARISONS = [f"old.{column} IS DISTINCT FROM new.{column}" for column in FIXED]
NEAR_MISSES = {
    "one column fewer": flat(" OR ".join(COMPARISONS[:-1])),
    "all must change": flat(" AND ".join(COMPARISONS)),
    "one AND among the ORs": flat(" OR ".join(COMPARISONS[:-1]) + " AND " + COMPARISONS[-1]),
    "never fires": flat(f"({' OR '.join(COMPARISONS)}) AND false"),
    "another function": flat(" OR ".join(COMPARISONS), "check_batch_origin"),
    "switched off": "ALTER TABLE meters DISABLE TRIGGER fixed_columns",
    "only during replication": "ALTER TABLE meters ENABLE REPLICA TRIGGER fixed_columns",
    "function that does nothing": (
        "CREATE OR REPLACE FUNCTION reject_fixed_column_change() RETURNS trigger"
        " LANGUAGE plpgsql SET search_path = '' AS 'BEGIN RETURN NEW; END'"
    ),
    "moved to another table": (
        "DROP TRIGGER fixed_columns ON meters;"
        "CREATE TRIGGER fixed_columns BEFORE UPDATE ON alerts FOR EACH ROW"
        " EXECUTE FUNCTION reject_fixed_column_change()"
    ),
    "one trigger too many": (
        "CREATE TRIGGER extra BEFORE UPDATE ON meters FOR EACH ROW"
        " EXECUTE FUNCTION reject_fixed_column_change()"
    ),
} | {change[:60]: change for change in CHANGED_TRIGGERS}


@pytest.mark.parametrize("change", NEAR_MISSES.values(), ids=NEAR_MISSES)
def test_a_restored_database_with_a_changed_rule_is_refused(
    test_database,
    damaged,
    open_as_seed,  # noqa: F811
    live_settings,
    change,
):
    with local_client(create_app(live_settings.model_copy(update={"db_name": damaged}))) as client:
        assert client.get(READY).status_code == 200
        test_database.psql(change, database=damaged)
        assert client.get(READY).json().get("code") == "DATABASE_BASELINE_INVALID"
    with pytest.raises(SeedRefused, match="a trigger is missing, switched off or different"):
        loader.check(open_as_seed(damaged))


def test_the_restored_form_is_accepted_for_its_own_trigger_only():
    ((second, first),) = RESTORED_FORMS.items()
    assert second[:3] == first[:3] == ("meters", "fixed_columns", "O")
    assert first in TRIGGERS and second not in TRIGGERS
