"""The loaded dataset, read back through the API's own role and compared with the frontend demo."""

import json
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import insert, text

from app.models import EnergyReading
from app.modules.twin.geometry import load_site_plans
from seeding.dataset import DEMO_DAYS, SNAPSHOT, build_isolation, stable_id
from tests.conftest import BACKEND
from tests.integration.conftest import HOUR, START, rejected_by, writing

pytestmark = pytest.mark.integration

FRONTEND = json.loads((BACKEND / "tests/data/frontend_fixtures.json").read_text(encoding="utf-8"))
SELECTIONS = FRONTEND["selections"]
DEMO, ISOLATION = stable_id("twinops-demo", "organization"), build_isolation().id
DAY = 24 * HOUR
INDIA = ZoneInfo("Asia/Kolkata")
FIRST = SNAPSHOT - DEMO_DAYS * DAY
DAYS = {"24h": 1, "7d": 7, "30d": 30}
# Stored amounts have six decimals, so each one may be off by half of the last digit.
PER_READING = 0.5e-6


@pytest.fixture
def demo(connect_as, reference):
    with connect_as("runtime", db_name=reference).tenant_transaction(DEMO) as session:
        yield session


@pytest.fixture
def isolation(connect_as, reference):
    with connect_as("runtime", db_name=reference).tenant_transaction(ISOLATION) as session:
        yield session


def one(session, sql, **values):
    return session.execute(text(sql), values).one()


# Time grid, units, amounts and references


@pytest.mark.parametrize(("tenant", "streams", "hours"), [("demo", 16, 1440), ("isolation", 2, 24)])
def test_every_stream_has_every_hour_exactly_once(request, tenant, streams, hours):
    session = request.getfixturevalue(tenant)
    grid = session.execute(
        text(
            "SELECT m.id, count(r.id), count(DISTINCT r.interval_start), min(r.interval_start),"
            " max(r.interval_end), count(*) FILTER (WHERE r.interval_end <> r.interval_start"
            " + interval '1 hour') FROM meters m LEFT JOIN energy_readings r ON r.meter_id = m.id"
            " GROUP BY m.id"
        )
    ).all()
    assert len(grid) == streams
    window = (SNAPSHOT - hours * HOUR, SNAPSHOT)
    assert {tuple(row[1:]) for row in grid} == {(hours, hours, *window, 0)}


def test_window_is_sixty_whole_days_in_india(demo):
    assert FIRST.astimezone(INDIA) == datetime(2026, 10, 18, tzinfo=INDIA)
    assert SNAPSHOT.astimezone(INDIA) == datetime(2026, 12, 17, tzinfo=INDIA)
    days = demo.execute(
        text(
            "SELECT (interval_start AT TIME ZONE c.timezone)::date, count(*) FROM energy_readings r"
            " JOIN meters m ON m.id = r.meter_id JOIN buildings b ON b.id = m.building_id"
            " JOIN campuses c ON c.id = b.campus_id GROUP BY 1 ORDER BY 1"
        )
    ).all()
    assert [tuple(day) for day in days] == [
        (date(2026, 10, 18) + timedelta(days=n), 16 * 24) for n in range(60)
    ]


def test_units_quality_and_range(demo):
    streams = demo.execute(
        text(
            "SELECT m.measurement_kind, m.unit, m.aggregation_role, r.quality, count(*),"
            " count(r.value), bool_and(r.value = round(r.value, 6)), min(r.value) > 0,"
            " max(r.value) < 150 FROM energy_readings r JOIN meters m ON m.id = r.meter_id"
            " GROUP BY 1, 2, 3, 4 ORDER BY 1"
        )
    ).all()
    good = ("total", "valid", 11520, 11520, True, True, True)
    assert [tuple(row) for row in streams] == [
        ("average_demand", "kW", *good),
        ("interval_energy", "kWh", *good),
    ]


def test_energy_equals_average_demand_for_every_hour(demo):
    pairs = one(
        demo,
        "SELECT count(*), count(*) FILTER (WHERE energy = demand AND rows = 2) FROM ("
        "SELECT count(*) AS rows, min(r.value) FILTER (WHERE m.unit = 'kWh') AS energy,"
        " min(r.value) FILTER (WHERE m.unit = 'kW') AS demand"
        " FROM energy_readings r JOIN meters m ON m.id = r.meter_id"
        " WHERE r.interval_end - r.interval_start = interval '1 hour'"
        " GROUP BY m.building_id, r.interval_start) AS hours",
    )
    assert tuple(pairs) == (11520, 11520)


def test_everything_is_labelled_synthetic(demo):
    labels = one(
        demo,
        "SELECT count(*), bool_and(s.source_type = 'synthetic'), min(s.attribution),"
        " count(DISTINCT b.id) FROM energy_readings r JOIN ingestion_batches b"
        " ON b.id = r.ingestion_batch_id JOIN data_sources s ON s.id = b.data_source_id",
    )
    assert tuple(labels) == (
        23040,
        True,
        "Invented for the TwinOps AI prototype. Not a measurement.",
        1,
    )
    assert one(demo, "SELECT count(*) FROM alerts WHERE ingestion_batch_id IS NULL")[0] == 0


def test_four_buildings_on_each_campus_and_geometry_for_all(demo):
    found = demo.execute(
        text("SELECT c.id, b.id FROM buildings b JOIN campuses c ON c.id = b.campus_id")
    ).all()
    per_campus = [campus for campus, _ in found]
    assert sorted(map(per_campus.count, set(per_campus))) == [4, 4]
    drawn = {
        (plan.campus_id, part.building_id)
        for plan in load_site_plans().campuses
        for part in plan.components
    }
    assert {tuple(row) for row in found} < drawn


@pytest.mark.parametrize("shift", [timedelta(0), HOUR / 2], ids=["duplicate", "overlap"])
def test_another_reading_for_a_covered_hour_is_refused(connect_as, seeded, shift):
    """Alignment is checked after the overlap, so the half-hour case reaches the overlap rule."""
    row = {
        "organization_id": DEMO,
        "meter_id": stable_id("twinops-demo", "meter", "a", "energy"),
        "interval_start": FIRST + shift,
        "interval_end": FIRST + shift + HOUR,
        "value": Decimal(1),
        "quality": "valid",
        "ingestion_batch_id": stable_id("twinops-demo", "batch", "synthetic-1", "readings"),
    }
    seed = connect_as("seed", db_name=seeded)
    with rejected_by("ex_energy_readings_overlap"), writing(seed, DEMO) as session:
        session.execute(insert(EnergyReading).values(**row))


# Tenants


def test_neither_organization_sees_the_other(demo, isolation):
    tables = ("campuses", "buildings", "meters", "tariffs", "alerts", "energy_readings")
    for session, other in ((demo, ISOLATION), (isolation, DEMO)):
        for table in tables:
            sql = f"SELECT count(*) FROM {table} WHERE organization_id = :other"
            assert one(session, sql, other=other)[0] == 0
    # The isolation readings are near 1,000 and the demo ones below 150, so a mix would show.
    assert one(demo, "SELECT max(value) FROM energy_readings")[0] < 150
    assert one(isolation, "SELECT min(value) FROM energy_readings")[0] >= 1000


# The 30 selections of the frontend demo

SCOPE = (
    " FROM buildings b JOIN campuses c ON c.id = b.campus_id"
    " WHERE c.code = :campus AND :building IN ('all', b.code)"
)
TOTAL = f"""
    SELECT count(*), sum(r.value), sum(r.value * t.rate), count(t.id)
    FROM energy_readings r
    JOIN meters m ON m.id = r.meter_id AND m.unit = :unit AND m.aggregation_role = 'total'
    JOIN (SELECT b.id, b.campus_id {SCOPE}) scope ON scope.id = m.building_id
    LEFT JOIN tariffs t ON t.campus_id = scope.campus_id AND r.interval_start >= t.effective_from
        AND (t.effective_to IS NULL OR r.interval_end <= t.effective_to)
    WHERE r.quality = 'valid' AND r.interval_start >= :start AND r.interval_end <= :end
"""
ALERTS = f"""
    SELECT a.title, a.status, a.severity, a.occurred_at, a.building_id
    FROM alerts a WHERE a.building_id IN (SELECT b.id {SCOPE})
        AND a.occurred_at >= :start AND a.occurred_at < :end
"""


def near(value, readings, scale=1.0):
    return pytest.approx(value, rel=1e-12, abs=readings * PER_READING * scale + 1e-9)


def total(session, where, start, end, unit="kWh"):
    """Energy, its cost and the number of valid readings in [start, end)."""
    count, value, cost, priced = one(session, TOTAL, start=start, end=end, unit=unit, **where)
    assert count == priced  # every hour has exactly one price
    return count, value, cost


@pytest.mark.parametrize(
    "selection", SELECTIONS, ids=lambda s: f"{s['campus']}-{s['building']}-{s['period']}"
)
def test_selection_matches_the_accepted_frontend(demo, selection):
    where = {"campus": selection["campus"], "building": selection["building"]}
    length = DAYS[selection["period"]] * DAY
    buildings = 4 if selection["building"] == "all" else 1
    windows = {"current": SNAPSHOT - length, "previous": SNAPSHOT - 2 * length}
    step = HOUR if selection["period"] == "24h" else DAY

    for name, start in windows.items():
        shown = selection[name]
        count, energy, cost = total(demo, where, start, start + length)
        assert count == buildings * length / HOUR
        assert float(energy) == near(shown["kWh"], count)
        assert cost == energy * Decimal("8.5")
        assert float(cost) == near(shown["cost"], count, scale=8.5)
        last_hour = start + length - HOUR
        _, demand, _ = total(demo, where, last_hour, last_hour + HOUR, unit="kW")
        assert float(demand) == near(shown["kW"], buildings)

        for index, point in enumerate(selection["series"]):
            at = start + index * step
            _, energy, _ = total(demo, where, at, at + step)
            assert float(energy) == near(point[name], buildings * step / HOUR)
            if name == "current":
                local = at.astimezone(INDIA)
                label = f"{local:%H:%M}" if step == HOUR else f"{local.day} {local:%b}"
                assert point["label"] == label

    start = windows["current"]
    for usage in selection["usage"]:
        count, energy, _ = total(demo, where | {"building": usage["id"]}, start, SNAPSHOT)
        assert float(energy) == near(usage["kWh"], count)

    # The frontend counts alerts that are still open. Its list holds every alert in the window.
    rows = demo.execute(text(ALERTS), where | {"start": start, "end": SNAPSHOT}).all()
    shown = {a["id"]: a for a in FRONTEND["alerts"] if a["id"] in selection["alerts"]}
    assert {row.title for row in rows} == {alert["title"] for alert in shown.values()}
    still_open = [row for row in rows if row.status == "open"]
    assert len(still_open) == selection["current"]["anomalies"]
    assert {row.building_id for row in still_open} == {
        stable_id("twinops-demo", "building", usage["id"])
        for usage in selection["usage"]
        if usage["attention"]
    }


def test_there_are_thirty_selections():
    assert len({(s["campus"], s["building"], s["period"]) for s in SELECTIONS}) == 30


def test_previous_alert_counts_differ_on_purpose(demo):
    """The frontend shows one fixed number per building with no alerts behind it, whatever the
    period. The database counts real rows, so the two cannot agree. See synthetic-dataset.md."""
    found, shown = {}, {}
    for selection in SELECTIONS:
        if selection["building"] == "all":
            length = DAYS[selection["period"]] * DAY
            window = {"start": SNAPSHOT - 2 * length, "end": SNAPSHOT - length}
            where = {"campus": selection["campus"], "building": "all"}
            key = (selection["campus"], selection["period"])
            found[key] = len(demo.execute(text(ALERTS), where | window).all())
            shown[key] = selection["previous"]["anomalies"]
    assert shown == {
        (campus, period): {"main": 5, "north": 3}[campus]
        for campus in ("main", "north")
        for period in DAYS
    }
    assert found == {
        ("main", "24h"): 1,
        ("north", "24h"): 1,
        ("main", "7d"): 0,
        ("north", "7d"): 0,
        ("main", "30d"): 0,
        ("north", "30d"): 0,
    }


def test_alerts_fall_in_the_interval_where_the_frontend_draws_them(demo):
    """The frontend places an alert floor(age) hours before the last hour."""
    rows = {row.title: row for row in demo.execute(text("SELECT * FROM alerts")).all()}
    assert len(rows) == 7
    displayed_at = datetime(2026, 12, 16, 18, 29, tzinfo=UTC)  # 23:59 in India
    for alert in FRONTEND["alerts"]:
        row = rows[alert["title"]]
        assert row.occurred_at == displayed_at - timedelta(minutes=round(alert["ageHours"] * 60))
        hour = SNAPSHOT - HOUR * (int(alert["ageHours"]) + 1)
        assert hour <= row.occurred_at < hour + HOUR
        assert (row.status == "open") == alert["active"]
        assert row.resolved_at == (None if alert["active"] else row.occurred_at)


def test_the_alert_about_a_whole_building_names_its_meter(demo):
    linked = demo.execute(
        text(
            "SELECT a.title, m.external_key, m.building_id = a.building_id FROM alerts a"
            " JOIN meters m ON m.id = a.meter_id"
        )
    ).all()
    assert [tuple(row) for row in linked] == [("Load returned to normal", "d-demand", True)]


# Bad data, built on a separate small tenant. The reference dataset has none.


@pytest.fixture
def day_with_problems(runtime, insert_as_a, tenant_a):
    """Hours 1 to 5: a normal value, a real zero, then missing, invalid and suspect ones."""
    insert_as_a(
        EnergyReading,
        tenant_a.reading_row(hour=1, value=Decimal("10.5")),
        tenant_a.reading_row(hour=2, value=Decimal(0)),
        tenant_a.reading_row(hour=3, value=None, quality="missing"),
        tenant_a.reading_row(hour=4, value=Decimal(999), quality="invalid"),
        tenant_a.reading_row(hour=5, value=Decimal(500), quality="suspect"),
    )
    with runtime.tenant_transaction(tenant_a.id) as session:
        yield session, tenant_a


def test_only_valid_readings_count_and_gaps_stay_visible(day_with_problems):
    """Six expected hours from 1 to 6. Hour 6 has no row at all."""
    session, tenant = day_with_problems
    slots = session.execute(
        text(
            "SELECT r.quality, r.value FROM generate_series(CAST(:start AS timestamptz), :end,"
            " interval '1 hour') AS slot LEFT JOIN energy_readings r"
            " ON r.meter_id = :meter AND r.interval_start = slot ORDER BY slot"
        ),
        {"meter": tenant.meter, "start": START + HOUR, "end": START + 6 * HOUR},
    ).all()
    assert [tuple(slot) for slot in slots] == [
        ("valid", Decimal("10.5")),
        ("valid", Decimal(0)),  # zero is a measurement
        ("missing", None),  # a known gap is not zero
        ("invalid", Decimal(999)),
        ("suspect", Decimal(500)),
        (None, None),  # and a missing row is not zero either
    ]
    valid = [value for quality, value in slots if quality == "valid"]
    assert sum(valid) == Decimal("10.5")
    assert len(valid) / len(slots) == pytest.approx(2 / 6)  # partial, so never a full total


def test_a_window_without_valid_readings_has_no_total(day_with_problems):
    session, tenant = day_with_problems
    query = (
        "SELECT sum(value) FILTER (WHERE quality = 'valid') FROM energy_readings"
        " WHERE meter_id = :meter AND interval_start >= :start AND interval_start < :end"
    )
    window = {"meter": tenant.meter, "start": START + 3 * HOUR, "end": START + 7 * HOUR}
    assert one(session, query, **window)[0] is None  # unknown, not zero


def test_the_reference_dataset_has_no_bad_data(demo, isolation):
    for session in (demo, isolation):
        query = "SELECT count(*) FROM energy_readings WHERE quality <> 'valid' OR value IS NULL"
        assert one(session, query)[0] == 0
