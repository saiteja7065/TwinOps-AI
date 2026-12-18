"""The five P1 defects found by the independent Gate A review of 7e53046 (A01 to A05).

Each group first repeats the reviewer's counterexample, then covers the cases around it.
"""

import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import DateTime, insert, literal_column, select, text

from app.models import (
    Alert,
    Base,
    Building,
    Campus,
    DataSource,
    EnergyReading,
    IngestionBatch,
    Meter,
    Organization,
    Tariff,
)
from tests.integration.conftest import HOUR, START, denied, rejected_by, writing

pytestmark = pytest.mark.integration

# A01 and A02: a parent created by the same statement is invisible to a BEFORE trigger.

METER = (
    "INSERT INTO meters (id, organization_id, building_id, name, external_key, resource,"
    " measurement_kind, unit, interval_seconds, aggregation_role) VALUES (:meter, :org,"
    " :building, 'Late', :key, 'electricity', 'interval_energy', 'kWh', 3600, 'submeter')"
)
READING = (
    "INSERT INTO energy_readings (organization_id, meter_id, interval_start, interval_end,"
    " value, quality, ingestion_batch_id) VALUES (:org, :meter, :start, :end, 1, 'valid', :batch)"
)
SOURCE = (
    "INSERT INTO data_sources (id, organization_id, name, source_type)"
    " VALUES (:source, :org, 'Late', :source_type)"
)
BATCH = (
    "INSERT INTO ingestion_batches (organization_id, data_source_id, content_sha256, seed,"
    " generator_version, status, row_count, started_at) VALUES (:org, :source,"
    " repeat('a', 64), :seed, :version, 'running', 0, :start)"
)


def in_one_statement(parent, child, child_first):
    first, second = (child, parent) if child_first else (parent, child)
    return text(f"WITH first AS ({first}) {second}")


def late_meter(tenant, start, length):
    return {
        "org": tenant.id,
        "building": tenant.building,
        "batch": tenant.batch,
        "meter": uuid.uuid4(),
        "key": uuid.uuid4().hex,
        "start": start,
        "end": start + length,
    }


@pytest.mark.parametrize("child_first", [False, True], ids=["parent-first", "child-first"])
@pytest.mark.parametrize(
    ("start", "length", "constraint"),
    [
        (datetime(2026, 12, 1, 12, 3, tzinfo=UTC), HOUR / 6, "tr_energy_readings_length"),
        (START, 2 * HOUR, "tr_energy_readings_length"),
        (START + HOUR / 2, HOUR, "tr_energy_readings_alignment"),
    ],
    ids=["reviewer-case", "two-hours", "misaligned"],
)
def test_a01_reading_rules_hold_when_its_meter_is_new(
    seed, tenant_a, child_first, start, length, constraint
):
    statement = in_one_statement(METER, READING, child_first)
    with rejected_by(constraint), writing(seed, tenant_a.id) as session:
        session.execute(statement, late_meter(tenant_a, start, length))


@pytest.mark.parametrize("child_first", [False, True], ids=["parent-first", "child-first"])
def test_a01_correct_reading_with_a_new_meter_is_accepted(seed, runtime, tenant_a, child_first):
    values = late_meter(tenant_a, START, HOUR)
    with writing(seed, tenant_a.id) as session:
        session.execute(in_one_statement(METER, READING, child_first), values)
    with runtime.tenant_transaction(tenant_a.id) as session:
        query = select(EnergyReading.interval_start).where(
            EnergyReading.meter_id == values["meter"]
        )
        assert session.scalars(query).all() == [START]


def test_a01_fails_closed_when_the_meter_cannot_be_seen(seed, tenant_a, tenant_b):
    """The statement changes organization after inserting, so the check can no longer look."""
    statement = text(
        f"WITH added AS ({READING} RETURNING id)"
        " SELECT set_config('app.organization_id', :other, true) FROM added"
    )
    values = late_meter(tenant_a, START + HOUR, HOUR)
    values |= {"meter": tenant_a.meter, "other": str(tenant_b.id)}
    with rejected_by("tr_energy_readings_meter"), writing(seed, tenant_a.id) as session:
        session.execute(statement, values)


@pytest.fixture
def meter_in(insert_as_a, tenant_a):
    """Add a campus in a timezone, with one building and one meter."""

    def add(timezone):
        campus, building, meter = (uuid.uuid4() for _ in range(3))
        insert_as_a(Campus, tenant_a.campus_row(id=campus, timezone=timezone))
        insert_as_a(Building, tenant_a.building_row(id=building, campus_id=campus))
        insert_as_a(Meter, tenant_a.meter_row(id=meter, building_id=building))
        return meter

    return add


def hour_from(meter, start):
    return {"meter_id": meter, "interval_start": start, "interval_end": start + HOUR}


@pytest.mark.parametrize(
    ("timezone", "minute"),
    [("UTC", 0), ("Asia/Kolkata", 30), ("America/St_Johns", 30), ("Asia/Kathmandu", 15)],
)
def test_a01_readings_start_on_the_campus_hour(insert_as_a, tenant_a, meter_in, timezone, minute):
    """Minutes past the UTC hour at which an hour starts on that campus."""
    meter = meter_in(timezone)
    first = datetime(2026, 12, 1, 6, minute, tzinfo=UTC)
    insert_as_a(  # neighbours touch without overlapping
        EnergyReading,
        tenant_a.reading_row(**hour_from(meter, first)),
        tenant_a.reading_row(**hour_from(meter, first + HOUR)),
    )
    for wrong in {0, 15, 30, 45} - {minute}:
        start = datetime(2026, 12, 2, 6, wrong, tzinfo=UTC)
        with rejected_by("tr_energy_readings_alignment"):
            insert_as_a(EnergyReading, tenant_a.reading_row(**hour_from(meter, start)))


@pytest.mark.parametrize(
    ("midnight", "hours"),
    [(datetime(2026, 3, 8, 5, tzinfo=UTC), 23), (datetime(2026, 11, 1, 4, tzinfo=UTC), 25)],
    ids=["clocks-forward", "clocks-back"],
)
def test_a01_whole_daylight_saving_day_fits(insert_as_a, tenant_a, meter_in, midnight, hours):
    meter = meter_in("America/New_York")
    starts = [midnight + hour * HOUR for hour in range(hours)]
    insert_as_a(
        EnergyReading, *(tenant_a.reading_row(**hour_from(meter, start)) for start in starts)
    )


def test_a01_half_hour_daylight_saving_leaves_a_known_gap(insert_as_a, tenant_a, meter_in):
    """Lord Howe repeats 01:30 to 02:00, so the hourly grid moves by half an hour in UTC."""
    meter = meter_in("Australia/Lord_Howe")
    change = datetime(2026, 4, 4, 15, 0, tzinfo=UTC)
    insert_as_a(
        EnergyReading,
        tenant_a.reading_row(**hour_from(meter, change - HOUR)),
        tenant_a.reading_row(**hour_from(meter, change + HOUR / 2)),
    )
    with rejected_by("tr_energy_readings_alignment"):
        insert_as_a(EnergyReading, tenant_a.reading_row(**hour_from(meter, change + 2 * HOUR)))


def late_source(tenant, **changes):
    return {
        "org": tenant.id,
        "source": uuid.uuid4(),
        "source_type": "synthetic",
        "seed": 1,
        "version": "v1",
        "start": START,
    } | changes


@pytest.mark.parametrize("child_first", [False, True], ids=["parent-first", "child-first"])
@pytest.mark.parametrize(
    "missing", [{"seed": None}, {"version": None}, {"seed": None, "version": None}]
)
def test_a02_synthetic_batch_with_a_new_source_needs_provenance(
    seed, tenant_a, child_first, missing
):
    statement = in_one_statement(SOURCE, BATCH, child_first)
    with rejected_by("tr_ingestion_batches_origin"), writing(seed, tenant_a.id) as session:
        session.execute(statement, late_source(tenant_a, **missing))


@pytest.mark.parametrize("blank", ["", "   ", "\t\n", "\u00a0", "--"])
def test_a02_generator_version_must_say_something(insert_as_a, tenant_a, blank):
    with rejected_by("ck_ingestion_batches_generator_version"):
        insert_as_a(IngestionBatch, tenant_a.batch_row(generator_version=blank))


def test_a02_valid_provenance_is_accepted_including_seed_zero(seed, insert_as_a, tenant_a):
    insert_as_a(IngestionBatch, tenant_a.batch_row(seed=0))
    with writing(seed, tenant_a.id) as session:
        session.execute(in_one_statement(SOURCE, BATCH, False), late_source(tenant_a, seed=0))


def test_a02_other_sources_may_omit_provenance(seed, tenant_a):
    values = late_source(tenant_a, source_type="historical_observed", seed=None, version=None)
    with writing(seed, tenant_a.id) as session:
        session.execute(in_one_statement(SOURCE, BATCH, False), values)


def test_a02_fails_closed_when_the_source_cannot_be_seen(seed, tenant_a, tenant_b):
    statement = text(
        f"WITH added AS ({BATCH} RETURNING id)"
        " SELECT set_config('app.organization_id', :other, true) FROM added"
    )
    values = late_source(tenant_a, source=tenant_a.source, other=str(tenant_b.id))
    with rejected_by("tr_ingestion_batches_source"), writing(seed, tenant_a.id) as session:
        session.execute(statement, values)


# A03: large objects are stored outside the tables, so table privileges do not cover them.

LIMITED_ROLES = ["runtime", "seed", "migrator"]


@pytest.fixture
def large_object(test_database):
    """One that anybody may change, so only the function privileges can refuse."""
    number = test_database.psql("SELECT lo_from_bytea(0, 'original')")
    test_database.psql(f"GRANT SELECT, UPDATE ON LARGE OBJECT {number} TO PUBLIC")
    yield number
    assert test_database.psql(f"SELECT lo_get({number})") == r"\x6f726967696e616c"
    test_database.psql(f"SELECT lo_unlink({number})")


@pytest.mark.parametrize("role", LIMITED_ROLES)
@pytest.mark.parametrize(
    "call",
    [
        "lo_create(0)",
        "lo_creat(-1)",
        "lo_from_bytea(0, 'x')",
        "lo_put({number}, 0, 'x')",
        "lo_open({number}, 131072)",  # 131072 opens it for writing
        "lowrite(0, 'x')",
        "lo_truncate(0, 0)",
        "lo_truncate64(0, 0)",
        "lo_unlink({number})",
        "lo_get({number})",
        "lo_import('/etc/hostname')",
        "lo_export({number}, '/tmp/export')",
    ],
)
def test_a03_no_limited_role_can_use_large_objects(connect_as, large_object, role, call):
    """In an explicit read-write transaction, because read-only is only a default."""
    with denied(), writing(connect_as(role), None) as session:
        assert session.scalar(text("SHOW transaction_read_only")) == "off"
        session.execute(text(f"SELECT {call.format(number=large_object)}"))


def test_a03_effective_privileges_cover_every_large_object_function(connect_as):
    """Includes whatever a role inherits from PUBLIC, and any overload not called above."""
    query = text(
        "SELECT p.oid::regprocedure::text, r.rolname FROM pg_proc p CROSS JOIN pg_roles r"
        " WHERE p.pronamespace = 'pg_catalog'::regnamespace AND p.proname ~ '^(lo_|loread|lowrite)'"
        " AND r.rolname IN ('twinops_runtime', 'twinops_seed', 'twinops_migrator')"
        " AND has_function_privilege(r.oid, p.oid, 'EXECUTE')"
    )
    with connect_as("bootstrap").transaction() as session:
        assert session.execute(query).all() == []
        assert session.scalar(text("SELECT count(*) FROM pg_largeobject_metadata")) == 0


# A04: NUMERIC(18,6) rounds before any rule sees the value.


def reading_value(tenant, value):
    return EnergyReading, tenant.reading_row(value=value), "ck_energy_readings_value"


def tariff_rate(tenant, rate):
    row = tenant.tariff_row(rate=rate, effective_from=START, effective_to=None)
    return Tariff, row, "ck_tariffs_rate"


@pytest.mark.parametrize("target", [reading_value, tariff_rate])
@pytest.mark.parametrize(
    "value",
    [
        Decimal("-0.0000004"),
        Decimal("-0.0000005"),
        Decimal("-1e-300"),
        -4e-7,
        Decimal("-1"),
        Decimal("0.0000004"),
        Decimal("1.1234567"),
        Decimal("1e12"),
        Decimal("NaN"),
        Decimal("Infinity"),
        Decimal("-Infinity"),
    ],
    ids=str,
)
def test_a04_number_outside_the_contract_is_rejected_unrounded(
    insert_as_a, tenant_a, target, value
):
    model, row, constraint = target(tenant_a, value)
    with rejected_by(constraint):
        insert_as_a(model, row)


def test_a04_bulk_insert_does_not_round_either(seed, tenant_a):
    """SQLAlchemy adds its own casts here, taken from the column type in the model."""
    rows = [
        tenant_a.tariff_row(campus_id=campus, rate=rate, effective_from=START, effective_to=None)
        for campus, rate in [
            (tenant_a.campus, Decimal("1")),
            (tenant_a.other_campus, Decimal("-0.0000004")),
        ]
    ]
    statement = insert(Tariff).returning(Tariff.rate, sort_by_parameter_order=True)
    with rejected_by("ck_tariffs_rate"), writing(seed, tenant_a.id) as session:
        session.execute(statement, rows)


@pytest.mark.parametrize(
    ("target", "value"),
    [
        *((target, value) for target in (reading_value, tariff_rate) for value in ("0", "-0.0")),
        *((target, "0.000001") for target in (reading_value, tariff_rate)),
        (reading_value, "1.1000000"),  # a longer way to write a value that fits
        (reading_value, "999999999999.999999"),
        (tariff_rate, "999999.999999"),
    ],
)
def test_a04_every_value_in_the_contract_survives_exactly(
    insert_as_a, runtime, tenant_a, target, value
):
    model, row, _ = target(tenant_a, Decimal(value))
    insert_as_a(model, row)
    column = EnergyReading.value if model is EnergyReading else Tariff.rate
    with runtime.tenant_transaction(tenant_a.id) as session:
        assert Decimal(value) in session.scalars(select(column)).all()


# A05: PostgreSQL stores timestamps that Python cannot represent.

TIMESTAMPS = [
    (mapper.class_, column.name)
    for mapper in sorted(Base.registry.mappers, key=lambda mapper: mapper.class_.__name__)
    for column in mapper.local_table.columns
    if isinstance(column.type, DateTime)
]


def complete_row(tenant, model):
    """A row of any model that the seed role may add for this organization."""
    if model is Organization:
        return {"id": uuid.uuid4(), "name": "Test", "slug": f"test-{uuid.uuid4().hex}"}
    if model is DataSource:
        return {"organization_id": tenant.id, "name": "Test", "source_type": "synthetic"}
    name = {Campus: "campus", Building: "building", Meter: "meter", IngestionBatch: "batch"}
    name |= {EnergyReading: "reading", Tariff: "tariff", Alert: "alert"}
    row = getattr(tenant, f"{name[model]}_row")()
    if model is Tariff:
        row |= {"effective_from": START, "effective_to": START + HOUR}
    if model is Alert:
        row |= {"status": "resolved", "resolved_at": START + HOUR}
    return row


@pytest.mark.parametrize(
    "stamp", ["infinity", "-infinity", "4713-01-01 00:00+00 BC", "10000-01-01 00:00+00"]
)
@pytest.mark.parametrize(
    ("model", "column"), TIMESTAMPS, ids=lambda value: getattr(value, "__tablename__", value)
)
def test_a05_unreadable_timestamp_is_rejected(seed, tenant_a, model, column, stamp):
    row = complete_row(tenant_a, model)
    row[column] = literal_column(f"'{stamp}'::timestamptz")
    with denied("23514"), writing(seed, row.get("organization_id", row.get("id"))) as session:
        session.execute(insert(model).values(**row))


def test_a05_every_timestamp_column_has_the_rule(connect_as):
    """Read from the live catalog, so a column added later cannot be forgotten."""
    query = text(
        "SELECT a.attrelid::regclass || '.' || a.attname FROM pg_attribute a"
        " JOIN pg_class c ON c.oid = a.attrelid AND c.relkind = 'r'"
        " AND c.relnamespace = 'public'::regnamespace"
        " WHERE a.atttypid = 'timestamptz'::regtype AND NOT EXISTS (SELECT FROM pg_constraint k"
        " WHERE k.conrelid = a.attrelid AND k.conname LIKE '%\\_supported\\_times'"
        " AND k.convalidated AND a.attnum = ANY (k.conkey))"
    )
    assert len(TIMESTAMPS) == 20
    with connect_as("bootstrap").transaction() as session:
        assert session.scalars(query).all() == []


@pytest.mark.parametrize("timezone", ["UTC", "Asia/Kolkata", "Pacific/Kiritimati", "Etc/GMT+12"])
def test_a05_every_permitted_timestamp_can_be_read(seed, runtime, timezone):
    """The limits leave a day at each end, so no timezone can push one out of range."""
    first = datetime(1, 1, 2, tzinfo=UTC)
    last = datetime(9999, 12, 31, tzinfo=UTC) - timedelta(microseconds=1)
    organization = uuid.uuid4()
    with writing(seed, organization) as session:
        row = {"id": organization, "name": "Test", "slug": f"test-{organization.hex}"}
        session.execute(insert(Organization).values(**row, created_at=first, updated_at=last))
    with runtime.tenant_transaction(organization) as session:
        session.execute(text("SELECT set_config('TimeZone', :zone, true)"), {"zone": timezone})
        stored = session.execute(select(Organization.created_at, Organization.updated_at)).one()
    assert tuple(stored) == (first, last)
