"""B5-01: the reporting snapshot belongs to the dataset. No reading may move it.

The expected times are written out here on purpose, not taken from the code under test.
"""

import pytest

from app.main import create_app
from app.models import IngestionBatch
from seeding import dataset
from tests.conftest import local_client
from tests.integration.conftest import create_tenant

pytestmark = pytest.mark.integration

DEMO, ISOLATION = (f"'{organization.id}'" for organization in dataset.build())
SNAPSHOT = "2026-12-16T18:30:00Z"  # 17 December, midnight in India
STREAMS = 16
DAY = 24 * STREAMS  # readings in the last 24 hours, all streams together
HOUR_AGO, HOUR_AHEAD = "2026-12-16 17:30Z", "2026-12-16 19:30Z"

LAST = f"organization_id = {DEMO} AND interval_end = '{SNAPSHOT}'"
DELETE = "DELETE FROM energy_readings WHERE"
KEEP_ONE = f"{DELETE} {LAST} AND id <> (SELECT min(id) FROM energy_readings WHERE {LAST})"
AFTER = (
    "INSERT INTO energy_readings (organization_id, meter_id, interval_start, interval_end,"
    " value, quality, ingestion_batch_id) SELECT organization_id, meter_id, interval_end,"
    " interval_end + interval '1 hour', {value}, '{quality}', ingestion_batch_id"
    f" FROM energy_readings WHERE {LAST}"
)
SPOIL = "UPDATE energy_readings SET quality = '{quality}', value = {value} WHERE " + LAST


@pytest.fixture
def context(live_settings):
    """What /context answers for one organization, through a server of its own."""

    def ask(database, organization, status=200):
        identity = {"local_principal": "tester", "local_organization_id": organization.strip("'")}
        settings = live_settings.model_copy(update={"db_name": database} | identity)
        with local_client(create_app(settings)) as client:
            assert client.get("/health/ready").status_code == 200
            response = client.get("/api/v1/context")
            assert response.status_code == status, response.text
            body = response.json()
            if status != 200:
                assert "snapshot_at" not in response.text
                assert organization.strip("'") not in response.text
                return body["code"]
            for path in ("campuses", "campuses?limit=1"):  # only /context states the snapshot
                assert "snapshot_at" not in client.get(f"/api/v1/{path}").json()["meta"]
            return body["meta"]["snapshot_at"]

    return ask


def last_day(test_database, database):
    """Readings in the 24 hours before the fixed time: rows stored, and rows fit to use."""
    row = test_database.psql(
        "SELECT count(*), count(*) FILTER (WHERE quality = 'valid') FROM energy_readings"
        f" WHERE organization_id = {DEMO} AND interval_start >= '2026-12-15T18:30:00Z'"
        f" AND interval_end <= '{SNAPSHOT}'",
        database=database,
    )
    return tuple(map(int, row.split("|")))


@pytest.mark.parametrize(
    ("changes", "newest", "stored", "usable"),
    [
        pytest.param([], SNAPSHOT, DAY, DAY, id="complete"),
        pytest.param([KEEP_ONE], SNAPSHOT, DAY - 15, DAY - 15, id="one-final-reading-left"),
        pytest.param([f"{DELETE} {LAST}"], HOUR_AGO, DAY - 16, DAY - 16, id="final-hour-gone"),
        pytest.param(
            [f"{DELETE} organization_id = {DEMO} AND interval_end > '2026-12-16T13:30:00Z'"],
            "2026-12-16 13:30Z",
            DAY - 5 * STREAMS,
            DAY - 5 * STREAMS,
            id="final-five-hours-gone",
        ),
        pytest.param(
            [AFTER.format(value="NULL", quality="missing")],
            HOUR_AHEAD,
            DAY,
            DAY,
            id="later-missing-reading",
        ),
        pytest.param(
            [AFTER.format(value="999", quality="valid")],
            HOUR_AHEAD,
            DAY,
            DAY,
            id="later-valid-reading",
        ),
        pytest.param(
            [SPOIL.format(quality="missing", value="NULL")], SNAPSHOT, DAY, DAY - 16, id="missing"
        ),
        pytest.param(
            [SPOIL.format(quality="suspect", value="value")], SNAPSHOT, DAY, DAY - 16, id="suspect"
        ),
        pytest.param(
            [SPOIL.format(quality="invalid", value="value")], SNAPSHOT, DAY, DAY - 16, id="invalid"
        ),
        pytest.param([f"{DELETE} organization_id = {DEMO}"], None, 0, 0, id="no-readings"),
    ],
)
def test_readings_never_move_the_snapshot(
    test_database, seeded, context, changes, newest, stored, usable
):
    for change in changes:
        test_database.psql(change, database=seeded)
    found = test_database.psql(
        f"SELECT max(interval_end) = '{newest or SNAPSHOT}'::timestamptz"
        f" FROM energy_readings WHERE organization_id = {DEMO}",
        database=seeded,
    )
    assert found == ("t" if newest else "")  # the damage is really there

    assert context(seeded, DEMO) == SNAPSHOT
    assert context(seeded, ISOLATION) == SNAPSHOT
    # The window stays in place, so what is missing from it can be counted: 384 are expected.
    assert last_day(test_database, seeded) == (stored, usable)


# The registration decides. The API's role cannot write it, so these edits use the administrator.

UNLOCK = "SET session_replication_role = replica;"  # triggers forbid some of these edits
BATCHES = f"ingestion_batches WHERE organization_id = {DEMO}"
COPY = (
    "INSERT INTO ingestion_batches (organization_id, data_source_id, generator_version, seed,"
    " content_sha256, status, row_count, started_at, completed_at) SELECT organization_id,"
    " data_source_id, {version}, 1, content_sha256, status, row_count, started_at, completed_at"
    f" FROM {BATCHES} LIMIT 1"
)


def change_batches(values):
    return f"{UNLOCK} UPDATE ingestion_batches SET {values} WHERE organization_id = {DEMO}"


# Exchanges the two hashes. They must never be equal, so one steps aside first.
READINGS, ALERTS = (batch["content_sha256"] for batch in dataset.build()[0].rows[IngestionBatch])
SWAP = "; ".join(
    change_batches(f"content_sha256 = '{new}'") + f" AND content_sha256 = '{old}'"
    for old, new in ((READINGS, "0" * 64), (ALERTS, READINGS), ("0" * 64, ALERTS))
)


@pytest.mark.parametrize(
    "change",
    [
        pytest.param(
            f"{DELETE} organization_id = {DEMO}; DELETE FROM alerts WHERE organization_id = {DEMO};"
            f" DELETE FROM {BATCHES}",
            id="no-registration",
        ),
        pytest.param(
            f"DELETE FROM alerts WHERE organization_id = {DEMO};"
            f" DELETE FROM {BATCHES} AND row_count = 7",
            id="half-registered",
        ),
        pytest.param(change_batches("generator_version = 'synthetic-2'"), id="unknown-version"),
        pytest.param(change_batches("seed = 1"), id="other-seed"),
        pytest.param(
            change_batches("content_sha256 = repeat('0', 64)") + " AND row_count = 7",
            id="other-content",
        ),
        pytest.param(change_batches("status = 'failed'"), id="failed-load"),
        pytest.param(
            f"{UNLOCK} UPDATE data_sources SET source_type = 'simulated'"
            f" WHERE organization_id = {DEMO}",
            id="other-source-type",
        ),
        pytest.param(COPY.format(version="'synthetic-1'"), id="one-registration-too-many"),
        pytest.param(change_batches("row_count = 0"), id="other-size"),
        pytest.param(SWAP, id="swapped-content"),
    ],
)
def test_a_damaged_registration_is_an_error_not_a_guess(test_database, seeded, context, change):
    test_database.psql(change, database=seeded)
    assert context(seeded, DEMO, status=503) == "DATASET_REFERENCE_INVALID"
    assert context(seeded, ISOLATION) == SNAPSHOT


def test_another_dataset_beside_the_reference_changes_nothing(test_database, seeded, context):
    test_database.psql(COPY.format(version="'meter-import-1'"), database=seeded)
    assert context(seeded, DEMO) == SNAPSHOT


def test_an_unrelated_dataset_has_no_snapshot(connect_as, empty, context):
    """It has a synthetic source, a completed load and a reading, but no agreed reporting time."""
    tenant = create_tenant(connect_as("seed", db_name=empty))
    assert context(empty, f"'{tenant.id}'") is None


def test_a_copied_registration_does_not_lend_its_snapshot(
    test_database, connect_as, seeded, context
):
    tenant = create_tenant(connect_as("seed", db_name=seeded))
    test_database.psql(
        "INSERT INTO ingestion_batches (organization_id, data_source_id, generator_version, seed,"
        f" content_sha256, status, row_count, started_at, completed_at) SELECT '{tenant.id}',"
        f" '{tenant.source}', generator_version, seed, content_sha256, status, row_count,"
        f" started_at, completed_at FROM {BATCHES}",
        database=seeded,
    )
    assert context(seeded, f"'{tenant.id}'", status=503) == "DATASET_REFERENCE_INVALID"
    assert context(seeded, DEMO) == SNAPSHOT
