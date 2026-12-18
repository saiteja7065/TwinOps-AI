"""Rules about the data itself. Each test names the constraint that must reject the row."""

import re
import threading
import time
import uuid
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from sqlalchemy import insert, select, text
from sqlalchemy.exc import DBAPIError

from app.models import (
    Alert,
    Building,
    Campus,
    DataSource,
    EnergyReading,
    IngestionBatch,
    Meter,
    Organization,
    Tariff,
)
from tests.integration.conftest import HOUR, START, create_tenant, denied, rejected_by, writing

pytestmark = pytest.mark.integration

ROWS = {
    Campus: "campus_row",
    Building: "building_row",
    Meter: "meter_row",
    IngestionBatch: "batch_row",
    EnergyReading: "reading_row",
    Tariff: "tariff_row",
    Alert: "alert_row",
}


def test_values_survive_exactly(runtime, tenant_a):
    with runtime.tenant_transaction(tenant_a.id) as session:
        reading = session.scalars(select(EnergyReading)).one()
        assert reading.value == Decimal("12.345678")
        assert reading.interval_start == START and reading.interval_end == START + HOUR
        assert isinstance(reading.id, int)
        assert session.scalars(select(Tariff.rate)).one() == Decimal("8.500000")


# The same wrong reference, tried on every foreign key that could cross a tenant boundary.
CROSS_TENANT = [
    (Building, "campus_id", "campus", "fk_buildings_campuses"),
    (Meter, "building_id", "building", "fk_meters_buildings"),
    (IngestionBatch, "data_source_id", "source", "fk_ingestion_batches_data_sources"),
    (EnergyReading, "meter_id", "meter", "fk_energy_readings_meters"),
    (EnergyReading, "ingestion_batch_id", "batch", "fk_energy_readings_ingestion_batches"),
    (Tariff, "campus_id", "campus", "fk_tariffs_campuses"),
    (Alert, "ingestion_batch_id", "batch", "fk_alerts_ingestion_batches"),
]


@pytest.mark.parametrize("role", ["seed", "bootstrap"])
@pytest.mark.parametrize(("model", "column", "target", "constraint"), CROSS_TENANT)
def test_reference_to_another_tenant_is_rejected(
    connect_as, tenant_a, tenant_b, role, model, column, target, constraint
):
    """Bootstrap ignores row-level security, so only the composite key can stop it."""
    row = getattr(tenant_a, ROWS[model])(**{column: getattr(tenant_b, target)})
    with rejected_by(constraint), writing(connect_as(role), tenant_a.id) as session:
        session.execute(insert(model).values(**row))


@pytest.mark.parametrize("role", ["seed", "bootstrap"])
def test_alert_for_another_tenants_building_is_rejected(connect_as, tenant_a, tenant_b, role):
    row = tenant_a.alert_row(building_id=tenant_b.building, meter_id=None)
    with rejected_by("fk_alerts_buildings"), writing(connect_as(role), tenant_a.id) as session:
        session.execute(insert(Alert).values(**row))


@pytest.mark.parametrize("role", ["seed", "bootstrap"])
def test_alert_meter_must_be_in_the_alert_building(connect_as, tenant_a, role):
    """Both belong to tenant A, but the meter is in a building on the other campus."""
    database = connect_as(role)
    row = tenant_a.alert_row(meter_id=tenant_a.other_meter)
    with rejected_by("fk_alerts_meters"), writing(database, tenant_a.id) as session:
        session.execute(insert(Alert).values(**row))
    with writing(database, tenant_a.id) as session:
        session.execute(insert(Alert).values(**tenant_a.alert_row(meter_id=None)))


INVALID = [
    (Campus, {"timezone": "Mars/Olympus"}, "tr_campuses_timezone"),
    (Campus, {"timezone": "IST-5:30"}, "tr_campuses_timezone"),
    (Campus, {"timezone": "posix/Asia/Kolkata"}, "tr_campuses_timezone"),
    (Campus, {"timezone": "localtime"}, "tr_campuses_timezone"),
    (Campus, {"code": "  "}, "ck_campuses_code"),
    (Campus, {"status": "deleted"}, "ck_campuses_status"),
    (Building, {"area_m2": 0}, "ck_buildings_area_m2"),
    (Building, {"area_m2": Decimal("NaN")}, "ck_buildings_area_m2"),
    (Building, {"floor_count": 0}, "ck_buildings_floor_count"),
    (Meter, {"unit": "kW"}, "ck_meters_kind_unit"),
    (Meter, {"unit": "MWh"}, "ck_meters_kind_unit"),
    (Meter, {"measurement_kind": "average_demand"}, "ck_meters_kind_unit"),
    (Meter, {"resource": "water"}, "ck_meters_resource"),
    (Meter, {"interval_seconds": 900}, "ck_meters_interval_seconds"),
    (Meter, {"aggregation_role": "total"}, "uq_meters_one_total"),
    (IngestionBatch, {"seed": None}, "tr_ingestion_batches_origin"),
    (IngestionBatch, {"generator_version": None}, "tr_ingestion_batches_origin"),
    (IngestionBatch, {"content_sha256": "z" * 64}, "ck_ingestion_batches_content_sha256"),
    (IngestionBatch, {"completed_at": None}, "ck_ingestion_batches_completion"),
    (IngestionBatch, {"completed_at": START - HOUR}, "ck_ingestion_batches_chronology"),
    (IngestionBatch, {"row_count": -1}, "ck_ingestion_batches_row_count"),
    (EnergyReading, {"value": Decimal("-0.000001")}, "ck_energy_readings_value"),
    (EnergyReading, {"value": Decimal("NaN")}, "ck_energy_readings_value"),
    (EnergyReading, {"value": Decimal("NaN"), "quality": "invalid"}, "ck_energy_readings_value"),
    (EnergyReading, {"value": None}, "ck_energy_readings_valid_has_value"),
    (EnergyReading, {"quality": "missing"}, "ck_energy_readings_missing_has_no_value"),
    (EnergyReading, {"quality": "estimated"}, "ck_energy_readings_quality"),
    (EnergyReading, {"interval_end": START + 3 * HOUR}, "tr_energy_readings_length"),
    (EnergyReading, {"interval_end": START - HOUR}, "ck_energy_readings_interval"),
    (
        EnergyReading,  # on the hour in UTC, which is half past the hour on an Indian campus
        {"interval_start": START + 1.5 * HOUR, "interval_end": START + 2.5 * HOUR},
        "tr_energy_readings_alignment",
    ),
    (Tariff, {"rate": Decimal("-1")}, "ck_tariffs_rate"),
    (Tariff, {"rate": Decimal("NaN")}, "ck_tariffs_rate"),
    (Tariff, {"currency": "inr"}, "ck_tariffs_currency"),
    (Tariff, {"effective_to": START - 400 * 24 * HOUR}, "ck_tariffs_effective_range"),
    (Alert, {"severity": "critical"}, "ck_alerts_severity"),
    (Alert, {"status": "resolved"}, "ck_alerts_resolution"),
    (Alert, {"resolved_at": START + HOUR}, "ck_alerts_resolution"),
    (Alert, {"status": "resolved", "resolved_at": START - HOUR}, "ck_alerts_chronology"),
]


@pytest.mark.parametrize(
    ("model", "changes", "constraint"),
    INVALID,
    ids=lambda value: (
        value.__tablename__ if isinstance(value, type) else value if isinstance(value, str) else ""
    ),
)
def test_invalid_row_is_rejected(insert_as_a, tenant_a, model, changes, constraint):
    with rejected_by(constraint):
        insert_as_a(model, getattr(tenant_a, ROWS[model])(**changes))


@pytest.mark.parametrize("value", [Decimal("Infinity"), Decimal("-Infinity"), Decimal("1e12")])
def test_unstorable_reading_is_rejected(insert_as_a, tenant_a, value):
    """No infinities, and no more than 12 digits before the point."""
    with rejected_by("ck_energy_readings_value"):
        insert_as_a(EnergyReading, tenant_a.reading_row(value=value))


def test_infinite_timestamp_is_rejected(seed, tenant_a):
    with pytest.raises(DBAPIError), writing(seed, tenant_a.id) as session:
        session.execute(
            text(
                "INSERT INTO energy_readings (organization_id, meter_id, interval_start,"
                " interval_end, value, quality, ingestion_batch_id)"
                " VALUES (:org, :meter, '-infinity', 'infinity', 1, 'valid', :batch)"
            ),
            {"org": tenant_a.id, "meter": tenant_a.meter, "batch": tenant_a.batch},
        )


def test_every_quality_can_be_stored_and_zero_is_not_missing(insert_as_a, runtime, tenant_a):
    insert_as_a(
        EnergyReading,
        tenant_a.reading_row(1, value=0),
        tenant_a.reading_row(2, value=None, quality="missing"),
        tenant_a.reading_row(3, value=999, quality="suspect"),
        tenant_a.reading_row(4, value=None, quality="invalid"),
    )
    with runtime.tenant_transaction(tenant_a.id) as session:
        query = select(EnergyReading.quality, EnergyReading.value)
        stored = session.execute(query.order_by(EnergyReading.interval_start)).all()
    assert [tuple(row) for row in stored[1:]] == [
        ("valid", Decimal(0)),
        ("missing", None),
        ("suspect", Decimal(999)),
        ("invalid", None),
    ]


def test_duplicate_reading_is_rejected_twice_over(insert_as_a, connect_as, tenant_a):
    """The overlap rule answers first. Without it, the unique rule still refuses."""
    with rejected_by("ex_energy_readings_overlap"):
        insert_as_a(EnergyReading, tenant_a.reading_row(0))
    owner = connect_as("migrator")
    with rejected_by("uq_energy_readings_start"), writing(owner, tenant_a.id) as session:
        session.execute(
            text("ALTER TABLE energy_readings DROP CONSTRAINT ex_energy_readings_overlap")
        )
        session.execute(insert(EnergyReading).values(**tenant_a.reading_row(0)))


def test_adjacent_readings_and_other_meters_are_allowed(insert_as_a, tenant_a):
    insert_as_a(
        EnergyReading,
        tenant_a.reading_row(1),
        tenant_a.reading_row(2),
        tenant_a.reading_row(0, meter_id=tenant_a.other_meter),
    )


def test_overlap_is_rejected_even_without_the_alignment_trigger(connect_as, tenant_a):
    """Shows the exclusion constraint works by itself. Everything here is rolled back."""
    shifted = {"interval_start": START + 0.5 * HOUR, "interval_end": START + 1.5 * HOUR}
    owner = connect_as("migrator")
    with rejected_by("ex_energy_readings_overlap"), writing(owner, tenant_a.id) as session:
        session.execute(text("ALTER TABLE energy_readings DISABLE TRIGGER check_interval"))
        session.execute(insert(EnergyReading).values(**tenant_a.reading_row(**shifted)))


def test_alignment_follows_the_campus_clock_across_daylight_saving(insert_as_a, seed, tenant_a):
    """London repeats 01:00 on 25 October 2026. Both real hours must fit, without overlap."""
    ids = {name: uuid.uuid4() for name in ("campus", "building", "meter")}
    insert_as_a(Campus, tenant_a.campus_row(id=ids["campus"], timezone="Europe/London"))
    insert_as_a(Building, tenant_a.building_row(id=ids["building"], campus_id=ids["campus"]))
    insert_as_a(Meter, tenant_a.meter_row(id=ids["meter"], building_id=ids["building"]))
    midnight = datetime(2026, 10, 24, 23, 0, tzinfo=UTC)
    rows = [
        tenant_a.reading_row(
            meter_id=ids["meter"],
            interval_start=midnight + hour * HOUR,
            interval_end=midnight + (hour + 1) * HOUR,
        )
        for hour in range(25)  # the local day is 25 hours long
    ]
    insert_as_a(EnergyReading, *rows)


def test_tariffs_may_touch_but_not_overlap(insert_as_a, tenant_a):
    ongoing = {"effective_from": START, "effective_to": None}
    insert_as_a(Tariff, tenant_a.tariff_row(**ongoing))  # starts exactly when the first ends
    insert_as_a(Tariff, tenant_a.tariff_row(campus_id=tenant_a.other_campus, **ongoing))
    late = {"effective_from": START + 999 * 24 * HOUR, "effective_to": None}
    with rejected_by("ex_tariffs_overlap"):
        insert_as_a(Tariff, tenant_a.tariff_row(**late))


def test_simultaneous_overlapping_tariffs_cannot_both_win(seed, connect_as, tenant_a):
    row = tenant_a.tariff_row(effective_from=START, effective_to=None)
    outcome: list[str | None] = []

    def second_writer() -> None:
        try:
            with writing(seed, tenant_a.id) as session:
                session.execute(insert(Tariff).values(**row))
            outcome.append("committed")
        except DBAPIError as error:
            outcome.append(error.orig.diag.constraint_name)

    with writing(seed, tenant_a.id) as first:
        first.execute(insert(Tariff).values(**row))
        process = first.scalar(text("SELECT pg_backend_pid()"))
        rival = threading.Thread(target=second_writer)
        rival.start()
        waiting = text(
            "SELECT EXISTS (SELECT FROM pg_stat_activity WHERE :pid = ANY (pg_blocking_pids(pid)))"
        )
        observer = connect_as("bootstrap")
        deadline = time.monotonic() + 1.5  # the rival gives up after its 2 s lock timeout
        blocked = False
        while not blocked and time.monotonic() < deadline:
            with observer.transaction() as session:
                blocked = session.scalar(waiting, {"pid": process})
        assert blocked and outcome == []  # it waits to learn whether the first writer commits
    rival.join(timeout=10)
    assert outcome == ["ex_tariffs_overlap"]


def test_names_are_unique_within_a_tenant_only(insert_as_a, seed, tenant_a, tenant_b):
    insert_as_a(Campus, tenant_a.campus_row(code="SHARED"))
    with writing(seed, tenant_b.id) as session:
        session.execute(insert(Campus).values(**tenant_b.campus_row(code="SHARED")))
    with rejected_by("uq_campuses_code"):
        insert_as_a(Campus, tenant_a.campus_row(code="SHARED"))


def test_same_load_cannot_be_recorded_twice(insert_as_a, tenant_a):
    row = tenant_a.batch_row()
    insert_as_a(IngestionBatch, row)
    with rejected_by("uq_ingestion_batches_identity"):
        insert_as_a(IngestionBatch, row)


def test_unseeded_load_is_allowed_for_other_sources_but_still_unique(insert_as_a, tenant_a):
    source = uuid.uuid4()
    insert_as_a(
        DataSource,
        {
            "id": source,
            "organization_id": tenant_a.id,
            "name": "Archive",
            "source_type": "historical_observed",
        },
    )
    row = tenant_a.batch_row(data_source_id=source, seed=None, generator_version=None)
    insert_as_a(IngestionBatch, row)
    with rejected_by("uq_ingestion_batches_identity"):
        insert_as_a(IngestionBatch, row)


@pytest.mark.parametrize(
    "statement",
    [
        "DELETE FROM organizations",
        "DELETE FROM campuses",
        "DELETE FROM buildings",
        "DELETE FROM meters",
        "DELETE FROM data_sources",
        "DELETE FROM ingestion_batches",
    ],
)
def test_parent_in_use_cannot_be_deleted(connect_as, tenant_a, statement):
    """Tried as the table owner, the only limited role that holds DELETE at all."""
    foreign_key_violation = "23503"
    owner = connect_as("migrator")
    with denied(foreign_key_violation), writing(owner, tenant_a.id) as session:
        session.execute(text(statement))


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE campuses SET timezone = 'Europe/London'",
        "UPDATE buildings SET campus_id = gen_random_uuid()",
        "UPDATE meters SET measurement_kind = 'average_demand', unit = 'kW'",
        "UPDATE meters SET building_id = gen_random_uuid()",
        "UPDATE data_sources SET source_type = 'physical_live'",
    ],
)
def test_facts_behind_stored_readings_cannot_change(connect_as, tenant_a, statement):
    owner = connect_as("migrator")
    with denied("23001"), writing(owner, tenant_a.id) as session:
        session.execute(text(statement))
    with writing(owner, tenant_a.id) as session:
        session.execute(text("UPDATE meters SET name = 'Renamed'"))  # ordinary edits still work


# At prototype size, PostgreSQL rightly reads the small tables whole instead of using an index.
# For those, "small" discourages that, to show which index it would pick as they grow.
QUERIES = {
    ("uq_buildings_code", "small"): "FROM buildings WHERE organization_id = :org"
    " AND campus_id = :campus ORDER BY code, id LIMIT 25",
    ("uq_meters_building", "small"): "FROM meters WHERE organization_id = :org"
    " AND building_id = :building ORDER BY id",
    ("ex_tariffs_overlap", "small"): "FROM tariffs WHERE organization_id = :org"
    " AND campus_id = :campus AND resource = 'electricity'"
    " AND tstzrange(effective_from, effective_to) @> :at",
    ("uq_energy_readings_start", "large"): "FROM energy_readings WHERE organization_id = :org"
    " AND meter_id = :meter AND interval_start >= :at AND interval_start < :until"
    " ORDER BY interval_start",
    ("ix_alerts_recent", "large"): "FROM alerts WHERE organization_id = :org"
    " AND occurred_at >= :at ORDER BY occurred_at DESC, id DESC LIMIT 25",
    ("ix_alerts_building_recent", "large"): "FROM alerts WHERE organization_id = :org"
    " AND building_id = :building AND occurred_at >= :at"
    " ORDER BY occurred_at DESC, id DESC LIMIT 25",
    # What PostgreSQL asks before it lets a meter or batch be deleted.
    ("ix_alerts_meter", "large"): "FROM alerts WHERE organization_id = :org"
    " AND building_id = :building AND meter_id = :meter",
    ("ix_alerts_batch", "large"): "FROM alerts WHERE organization_id = :org"
    " AND ingestion_batch_id = :batch",
}

# Meaningless filler with the planned row counts: 16 meters with 1,440 hours each.
FILLER = [
    "INSERT INTO campuses (organization_id, name, code, timezone)"
    " SELECT :org, 'Filler', 'C' || n, 'Asia/Kolkata' FROM generate_series(1, 20) n",
    "INSERT INTO tariffs (organization_id, campus_id, resource, currency, rate, effective_from)"
    " SELECT :org, id, 'electricity', 'INR', 1, :at FROM campuses WHERE code LIKE 'C%'"
    " AND length(code) < 5",
    "INSERT INTO buildings (organization_id, campus_id, name, code, building_type)"
    " SELECT :org, id, 'Filler', 'B' || n, 'filler' FROM campuses, generate_series(1, 5) n",
    "INSERT INTO meters (organization_id, building_id, name, external_key, resource,"
    " measurement_kind, unit, interval_seconds, aggregation_role)"
    " SELECT :org, id, 'Filler', id::text || n, 'electricity', 'interval_energy', 'kWh', 3600,"
    " 'submeter' FROM buildings, generate_series(1, 3) n",
    "INSERT INTO energy_readings (organization_id, meter_id, interval_start, interval_end, value,"
    " quality, ingestion_batch_id)"
    " SELECT :org, m.id, t, t + interval '1 hour', 1, 'valid', :batch"
    " FROM (SELECT id FROM meters WHERE name = 'Filler' ORDER BY id LIMIT 16) m,"
    " generate_series(CAST(:at AS timestamptz), CAST(:at AS timestamptz)"
    " + interval '1439 hours', interval '1 hour') t",
    "INSERT INTO alerts (organization_id, building_id, type, severity, title, description,"
    " occurred_at) SELECT :org, id, 'filler', 'low', 'Filler', '',"
    " CAST(:at AS timestamptz) + n * interval '1 hour'"
    " FROM buildings, generate_series(1, 20) n",
]


def test_planned_queries_use_their_index_at_prototype_size(test_database, fresh, connect_as):
    test_database.migrate("upgrade", "head", database=fresh)
    seed = connect_as("seed", db_name=fresh, db_statement_timeout_ms=5000)
    tenant = create_tenant(seed)
    values = {"org": tenant.id, "batch": tenant.batch, "at": START}
    # Without fresh statistics on the new meters, checking 23,040 readings takes six times longer.
    for statements in (FILLER[:4], FILLER[4:]):
        with writing(seed, tenant.id) as session:
            for statement in statements:
                session.execute(text(statement), values)
        test_database.psql("ANALYZE", fresh)

    with connect_as("runtime", db_name=fresh).tenant_transaction(tenant.id) as session:
        assert session.scalar(text("SELECT count(*) FROM energy_readings")) == 23_041
        meter = session.scalar(
            text("SELECT meter_id FROM energy_readings ORDER BY id DESC LIMIT 1")
        )
        values |= {"campus": tenant.campus, "building": tenant.building, "meter": meter}
        values["until"] = START + 24 * HOUR
        for (index, size), query in QUERIES.items():
            session.execute(
                text("SELECT set_config('enable_seqscan', :mode, true)"),
                {"mode": "off" if size == "small" else "on"},
            )
            rows = session.scalars(text(f"EXPLAIN SELECT * {query}"), values)
            plan = "\n".join(rows)
            assert re.search(rf"(using|on) {index}\b", plan), plan


def test_every_foreign_key_has_an_index(connect_as):
    """The key's columns must be the first columns of some index on the child table."""
    query = text(
        "SELECT conname FROM pg_constraint k WHERE contype = 'f'"
        " AND connamespace = 'public'::regnamespace AND NOT EXISTS ("
        "SELECT FROM pg_index i WHERE i.indrelid = k.conrelid AND i.indpred IS NULL"
        " AND (string_to_array(i.indkey::text, ' ')::int2[])[1:cardinality(k.conkey)] @> k.conkey)"
    )
    with connect_as("bootstrap").transaction() as session:
        assert session.scalars(query).all() == []


def test_slug_is_unique_across_the_platform(seed):
    slug = f"test-{uuid.uuid4().hex}"
    for attempt in range(2):
        organization = uuid.uuid4()
        statement = insert(Organization).values(id=organization, name="Test", slug=slug)
        if attempt == 0:
            with writing(seed, organization) as session:
                session.execute(statement)
        else:
            with rejected_by("uq_organizations_slug"), writing(seed, organization) as session:
                session.execute(statement)
