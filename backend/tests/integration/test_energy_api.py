"""The energy overview on a small organization whose every number can be checked by hand.

Two buildings, X and Y. Unless a test says otherwise, each uses 2 and 1 kWh per hour in the last
24 hours and 1 kWh per hour in the 24 hours before. One kWh costs 10 INR.
"""

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import event, insert, text

from app import models
from app.config import Capability
from app.modules.energy import reference
from app.modules.energy.reference import ReferenceDataset
from seeding import dataset
from tests.integration.conftest import HOUR, assert_problem, get, writing

pytestmark = pytest.mark.integration

SNAPSHOT = datetime(2026, 12, 16, 18, 30, tzinfo=UTC)  # 17 December, midnight in India
D = Decimal


@dataclass
class World:
    """One organization with a registered reference dataset. Hours are counted from the snapshot:
    -1 is the last one before it."""

    seed: object
    snapshot: datetime = SNAPSHOT
    id: uuid.UUID = field(default_factory=uuid.uuid4)
    source: uuid.UUID = field(default_factory=uuid.uuid4)
    batch: uuid.UUID = field(default_factory=uuid.uuid4)
    campus: uuid.UUID = None
    streams: dict = field(default_factory=dict)

    def add(self, model, *rows):
        rows = [{"organization_id": self.id} | row for row in rows]
        if model is models.Organization:
            rows = [{k: v for k, v in row.items() if k != "organization_id"} for row in rows]
        with writing(self.seed, self.id) as session:
            session.execute(insert(model), rows)

    def add_campus(self, timezone="Asia/Kolkata"):
        campus, code = uuid.uuid4(), uuid.uuid4().hex
        self.add(models.Campus, {"id": campus, "name": "C", "code": code, "timezone": timezone})
        return campus

    def building(self, code, *, kinds=("energy", "demand"), role="total", campus=None, **values):
        building = {"id": uuid.uuid4(), "campus_id": campus or self.campus, "name": code}
        self.add(models.Building, building | {"code": code, "building_type": "lab"} | values)
        for kind in kinds:
            self.meter(code, building["id"], kind, role)
        return building["id"]

    def meter(self, code, building, kind, role="total"):
        meter = {
            "id": uuid.uuid4(),
            "building_id": building,
            "name": kind,
            "external_key": uuid.uuid4().hex,
            "resource": "electricity",
            "measurement_kind": {"energy": "interval_energy", "demand": "average_demand"}[kind],
            "unit": {"energy": "kWh", "demand": "kW"}[kind],
            "interval_seconds": 3600,
            "aggregation_role": role,
        }
        self.add(models.Meter, meter)
        self.streams[code, kind, role] = meter["id"]

    def read(self, code, kind, hours, value, quality="valid", role="total"):
        rows = [
            {
                "meter_id": self.streams[code, kind, role],
                "interval_start": self.snapshot + hour * HOUR,
                "interval_end": self.snapshot + (hour + 1) * HOUR,
                "value": None if value is None else D(value),
                "quality": quality,
                "ingestion_batch_id": self.batch,
            }
            for hour in hours
        ]
        self.add(models.EnergyReading, *rows)

    def change(self, code, kind, hours, value, quality="valid"):
        """Replace readings. The seed role may only add, so the administrator does it."""
        self.remove(code, kind, hours)
        self.read(code, kind, hours, value, quality)

    def remove(self, code, kind, hours):
        starts = ", ".join(f"'{(self.snapshot + hour * HOUR).isoformat()}'" for hour in hours)
        self.sql(
            f"DELETE FROM energy_readings WHERE meter_id = '{self.streams[code, kind, 'total']}'"
            f" AND interval_start IN ({starts})"
        )

    def tariff(self, rate, start=None, end=None, currency="INR", campus=None):
        row = {"campus_id": campus or self.campus, "resource": "electricity", "currency": currency}
        row |= {"rate": D(rate), "effective_from": start or self.snapshot - 400 * 24 * HOUR}
        self.add(models.Tariff, row | {"effective_to": end})

    def alert(self, building, ago, status="open", resolved=None, **values):
        row = {"id": uuid.uuid4(), "building_id": building, "type": "test", "severity": "high"}
        row |= {"title": "Alert", "description": "Test", "status": status}
        row |= {"occurred_at": self.snapshot - ago, "resolved_at": resolved}
        self.add(models.Alert, row | values)
        return str(row["id"])

    def overview(self, period="24h", status=200, campus=None, **query):
        path = f"campuses/{campus or self.campus}/energy/overview"
        return get(self.client, path, status, params={"period": period} | query)["data"]


@pytest.fixture
def make_world(connect_as, test_database, client_for, monkeypatch):
    def make(timezone="Asia/Kolkata", snapshot=SNAPSHOT, client=None):
        world = World(connect_as("seed"), snapshot)
        world.sql = test_database.psql
        world.add(
            models.Organization, {"id": world.id, "name": "Small", "slug": f"s-{world.id.hex}"}
        )
        source = {"id": world.source, "name": "Test", "source_type": "synthetic"}
        world.add(models.DataSource, source)
        sha256 = world.id.hex * 2
        batch = {"id": world.batch, "data_source_id": world.source, "generator_version": "small-1"}
        batch |= {"seed": 7, "content_sha256": sha256, "status": "completed", "row_count": 1}
        world.add(models.IngestionBatch, batch | {"started_at": snapshot, "completed_at": snapshot})
        known = ReferenceDataset(
            "small-1", snapshot, {world.id: (7, frozenset({(world.batch, sha256, 1)}))}
        )
        monkeypatch.setattr(reference, "DATASETS", (*reference.DATASETS, known))
        world.campus = world.add_campus(timezone)
        world.client = client_for(world.id, database="twinops_test")
        return world

    return make


@pytest.fixture
def world(make_world):
    """Complete data. The demand of X rises to 50 kW in hour -20 and that of Y to 45 in -15."""
    world = make_world()
    world.x, world.y = world.building("x"), world.building("y")
    world.read("x", "energy", range(-24, 0), 2)
    world.read("y", "energy", range(-24, 0), 1)
    for code, high in (("x", -20), ("y", -15)):
        world.read(code, "energy", range(-48, -24), 1)
        world.read(code, "demand", [h for h in range(-48, 0) if h != high], 10)
        world.read(code, "demand", [high], {"x": 50, "y": 45}[code])
    world.tariff(10)
    return world


def building(data, code):
    return next(item for item in data["buildings"] if item["code"] == code)


def counts(quality):
    names = ("expected", "observed", "valid", "absent", "missing", "suspect", "invalid")
    return tuple(quality[name] for name in names)


# Complete data


def test_complete_data(world):
    data = world.overview()
    energy = data["energy"]
    assert (energy["current"]["value"], energy["previous"]["value"]) == (72, 48)  # 24 x 3, 24 x 2
    assert energy["change"] == {
        "comparable": True,
        "absolute": 24,
        "percent": 50,
        "reasons": [],
    }
    assert counts(energy["current"]["quality"]) == (48, 48, 48, 0, 0, 0, 0)
    assert energy["current"]["quality"]["coverage"] == 1

    cost = data["cost"]
    assert (cost["current"]["value"], cost["current"]["currency"]) == ("720.00", "INR")
    assert (cost["previous"]["value"], cost["current"]["tariff_coverage"]) == ("480.00", 1)
    assert (cost["change"]["absolute"], cost["change"]["percent"]) == ("240.00", 50)

    demand = data["current_demand"]
    assert (demand["current"]["value"], demand["previous"]["value"]) == (20, 20)
    assert demand["current"]["interval"]["start"] == "2026-12-16T17:30:00Z"
    assert demand["previous"]["interval"]["start"] == "2026-12-15T17:30:00Z"
    assert (demand["change"]["absolute"], demand["change"]["percent"]) == (0, 0)

    for code, share in (("x", 200 / 3), ("y", 100 / 3)):
        item = building(data, code)
        assert item["share_percent"] == pytest.approx(share, rel=1e-12)
        assert (item["status"], item["open_alerts"], item["demand"]["value"]) == ("normal", 0, 10)
    assert [p["energy_kwh"] for p in data["series"]["current"]] == [3] * 24
    assert [p["energy_kwh"] for p in data["series"]["previous"]] == [2] * 24
    assert data["provenance"] == [
        {
            "source_type": "synthetic",
            "generator_version": "small-1",
            "seed": 7,
            "readings": 192,
        }
    ]


def test_the_peak_is_coincident(world):
    """50 + 10 in one hour and 10 + 45 in another. Adding the separate peaks would give 95."""
    peak = world.overview()["peak_demand"]
    assert peak["current"]["value"] == 60
    assert peak["current"]["interval_start"] == "2026-12-15T22:30:00Z"  # hour -20
    assert (peak["current"]["complete_hours"], peak["current"]["complete"]) == (24, True)
    assert (peak["previous"]["value"], peak["change"]["percent"]) == (20, 200)
    assert world.overview(building_id=world.y)["peak_demand"]["current"]["value"] == 45


def test_one_building(world):
    data = world.overview(building_id=world.x)
    assert data["scope"] == {
        "organization_id": str(world.id),
        "campus_id": str(world.campus),
        "campus_name": "C",
        "timezone": "Asia/Kolkata",
        "building_id": str(world.x),
    }
    assert (data["energy"]["current"]["value"], data["energy"]["previous"]["value"]) == (48, 24)
    assert data["cost"]["current"]["value"] == "480.00"
    assert [(b["code"], b["share_percent"]) for b in data["buildings"]] == [("x", 100)]


def test_demand_does_not_depend_on_the_period(world):
    for period in ("24h", "7d", "30d"):
        demand = world.overview(period)["current_demand"]
        assert demand["current"]["value"] == 20
        assert demand["current"]["interval"]["end"] == "2026-12-16T18:30:00Z"
    assert demand["previous"]["interval"]["start"] == "2026-11-16T17:30:00Z"
    assert demand["previous"]["value"] is None  # 30 days earlier nothing was stored
    assert demand["change"]["reasons"] == ["previous_unavailable"]


def test_days_without_readings_stay_in_the_chart(world):
    """Only two of the seven days have readings."""
    data = world.overview("7d")
    points = data["series"]["current"]
    assert [p["energy_kwh"] for p in points] == [None] * 5 + [48, 72]
    assert [(counts(p["quality"])[:3], p["complete"]) for p in points[4:6]] == [
        ((48, 0, 0), False),
        ((48, 48, 48), True),
    ]
    energy = data["energy"]["current"]
    assert (energy["value"], energy["complete"]) == (120, False)
    assert energy["quality"]["coverage"] == pytest.approx(96 / 336)
    assert len(data["series"]["previous"]) == 7
    assert data["energy"]["change"]["reasons"] == ["current_partial", "previous_unavailable"]


# Gaps


def test_a_missing_final_hour_is_not_replaced_by_an_older_one(world):
    for code in ("x", "y"):
        for kind in ("energy", "demand"):
            world.remove(code, kind, [-1])
    data = world.overview()
    assert data["current_window"]["end"] == "2026-12-16T18:30:00Z"  # nothing moved
    demand = data["current_demand"]
    assert (demand["current"]["value"], demand["current"]["reasons"]) == (
        None,
        ["no_valid_readings"],
    )
    assert demand["current"]["interval"]["start"] == "2026-12-16T17:30:00Z"
    assert demand["change"]["reasons"] == ["current_unavailable"]

    energy = data["energy"]
    assert (energy["current"]["value"], energy["current"]["complete"]) == (69, False)
    assert counts(energy["current"]["quality"]) == (48, 46, 46, 2, 0, 0, 0)
    assert energy["change"] == {
        "comparable": False,
        "absolute": None,
        "percent": None,
        "reasons": ["current_partial"],
    }
    assert (data["cost"]["current"]["value"], data["cost"]["current"]["complete"]) == (
        "690.00",
        False,
    )
    last = data["series"]["current"][-1]
    assert last["interval_id"] == "hour-20261216T173000Z"
    assert (last["energy_kwh"], counts(last["quality"])) == (None, (2, 0, 0, 2, 0, 0, 0))


def test_demand_of_some_buildings_is_partial(world):
    world.remove("x", "demand", [-1])
    data = world.overview()
    current = data["current_demand"]["current"]
    assert (current["value"], current["complete"]) == (10, False)
    assert counts(current["quality"]) == (2, 1, 1, 1, 0, 0, 0)
    assert building(data, "x")["demand"]["value"] is None
    assert building(data, "y")["demand"]["value"] == 10


def test_an_incomplete_hour_cannot_be_the_peak(world):
    """Y is missing in the hour in which X used 50 kW, so only 50 is known about it."""
    world.remove("y", "demand", [-20])
    peak = world.overview()["peak_demand"]
    assert peak["current"]["value"] == 55  # 10 + 45, from a complete hour
    assert peak["current"]["interval_start"] == "2026-12-16T03:30:00Z"  # hour -15
    assert (peak["current"]["complete"], peak["current"]["complete_hours"]) == (False, 23)
    assert peak["current"]["lower_bound"] == 55
    assert peak["change"]["reasons"] == ["current_partial"]
    world.change("x", "demand", [-20], 80)
    peak = world.overview()["peak_demand"]["current"]
    assert (peak["value"], peak["lower_bound"]) == (55, 80)  # the real peak was at least 80


def test_a_peak_needs_one_complete_hour(world):
    world.remove("y", "demand", range(-24, 0))
    peak = world.overview()["peak_demand"]["current"]
    assert (peak["value"], peak["interval_start"], peak["lower_bound"]) == (None, None, 50)
    assert peak["reasons"] == ["incomplete_readings", "no_complete_hour"]


def test_every_quality_is_counted_and_only_valid_readings_used(world):
    world.change("x", "energy", [-24], None, "missing")
    world.change("x", "energy", [-23], 999, "invalid")
    world.change("x", "energy", [-22, -21], 500, "suspect")
    world.remove("x", "energy", [-20])
    data = world.overview()
    energy = data["energy"]["current"]
    assert energy["value"] == 62  # 72 less five hours of 2 kWh
    assert counts(energy["quality"]) == (48, 47, 43, 1, 1, 2, 1)
    assert energy["quality"]["coverage"] == pytest.approx(43 / 48)
    assert data["cost"]["current"]["value"] == "620.00"
    assert data["cost"]["current"]["priced"] == 43
    assert [p["energy_kwh"] for p in data["series"]["current"][:6]] == [1, 1, 1, 1, 1, 3]
    assert [counts(p["quality"]) for p in data["series"]["current"][:6]] == [
        (2, 2, 1, 0, 1, 0, 0),
        (2, 2, 1, 0, 0, 0, 1),
        (2, 2, 1, 0, 0, 1, 0),
        (2, 2, 1, 0, 0, 1, 0),
        (2, 1, 1, 1, 0, 0, 0),
        (2, 2, 2, 0, 0, 0, 0),
    ]
    item = building(data, "x")
    assert counts(item["energy"]["quality"]) == (24, 23, 19, 1, 1, 2, 1)
    assert item["share_percent"] == pytest.approx(38 / 62 * 100)
    assert (item["energy"]["complete"], item["share_reason"]) == (False, None)


def test_without_any_previous_reading(world):
    for code in ("x", "y"):
        world.remove(code, "energy", range(-48, -24))
        world.remove(code, "demand", range(-48, -24))
    data = world.overview()
    for metric in ("energy", "peak_demand", "cost", "current_demand"):
        assert data[metric]["previous"]["value"] is None, metric
        assert data[metric]["previous"]["reasons"] == ["no_valid_readings"], metric
        assert data[metric]["change"]["reasons"] == ["previous_unavailable"], metric
    assert data["cost"]["previous"]["currency"] is None
    assert data["cost"]["previous"]["tariff_coverage"] is None
    assert [p["energy_kwh"] for p in data["series"]["previous"]] == [None] * 24
    assert data["energy"]["current"]["value"] == 72


def test_a_silent_building_makes_shares_unknown(world):
    world.remove("y", "energy", range(-24, 0))
    data = world.overview()
    assert (data["energy"]["current"]["value"], data["energy"]["current"]["complete"]) == (
        48,
        False,
    )
    x, y = building(data, "x"), building(data, "y")
    assert (x["share_percent"], x["share_reason"]) == (None, "building_without_data")
    assert (y["share_percent"], y["share_reason"]) == (None, "no_valid_readings")
    assert (x["status"], y["status"]) == ("normal", "unknown")


# Zero


def test_zero_is_a_measurement(world):
    for code in ("x", "y"):
        world.change(code, "energy", range(-24, 0), 0)
        world.change(code, "demand", range(-24, 0), 0)
    data = world.overview()
    energy = data["energy"]
    assert (energy["current"]["value"], energy["current"]["complete"]) == (0, True)
    assert (energy["change"]["absolute"], energy["change"]["percent"]) == (-48, -100)
    assert data["cost"]["current"]["value"] == "0.00"
    assert data["peak_demand"]["current"]["value"] == 0
    assert data["current_demand"]["current"]["value"] == 0
    assert {b["share_reason"] for b in data["buildings"]} == {"total_not_positive"}
    assert {b["status"] for b in data["buildings"]} == {"normal"}


def test_a_zero_baseline_has_no_percentage(world):
    for code in ("x", "y"):
        world.change(code, "energy", range(-48, -24), 0)
    data = world.overview()
    assert data["energy"]["change"] == {
        "comparable": True,
        "absolute": 72,
        "percent": None,
        "reasons": ["zero_baseline"],
    }
    assert data["cost"]["change"]["absolute"] == "720.00"
    assert data["cost"]["change"]["percent"] is None


# What is counted


def test_submeters_archived_and_later_readings_are_left_out(world):
    world.meter("x", world.x, "energy", "submeter")
    world.read("x", "energy", range(-24, 0), 700, role="submeter")
    world.read("x", "energy", range(3), 700)  # after the snapshot
    world.building("old", status="archived")
    world.read("old", "energy", range(-24, 0), 700)
    data = world.overview()
    assert (data["energy"]["current"]["value"], data["energy"]["current"]["complete"]) == (72, True)
    old = building(data, "old")
    assert (old["asset_status"], old["energy"]["value"]) == ("archived", None)
    assert old["energy"]["reasons"] == ["no_active_stream"]
    assert building(data, "x")["share_percent"] == pytest.approx(200 / 3)


def test_an_active_building_without_a_meter_makes_totals_partial(world):
    unmetered = world.building("z", kinds=("demand",))
    data = world.overview()
    energy = data["energy"]["current"]
    assert (energy["value"], energy["reasons"]) == (72, ["unmetered_building"])
    assert data["energy"]["change"]["comparable"] is False
    assert data["series"]["current"][0]["complete"] is False
    assert data["peak_demand"]["current"]["value"] is None  # z should have had demand readings
    assert building(data, "x")["share_reason"] == "building_without_data"
    alone = world.overview(building_id=unmetered)["energy"]["current"]
    assert (alone["value"], alone["reasons"]) == (None, ["no_active_stream", "unmetered_building"])


def test_an_archived_meter_is_not_used(world):
    world.sql(
        "UPDATE meters SET status = 'archived'"
        f" WHERE id = '{world.streams['y', 'energy', 'total']}'"
    )
    energy = world.overview()["energy"]["current"]
    assert (energy["value"], energy["reasons"]) == (48, ["unmetered_building"])
    assert energy["quality"]["expected"] == 24


def test_a_campus_without_buildings(world):
    data = world.overview(campus=world.add_campus())
    assert data["buildings"] == [] and data["provenance"] == [] and data["tariffs"]["periods"] == []
    assert data["energy"]["current"]["value"] is None
    assert data["energy"]["current"]["quality"]["coverage"] is None
    assert len(data["series"]["current"]) == 24
    assert data["alerts"]["current_total"] == 0


# Cost


def at(hour):
    return SNAPSHOT + hour * HOUR


def replace_tariffs(world, *tariffs):
    world.sql(f"DELETE FROM tariffs WHERE organization_id = '{world.id}'")
    for tariff in tariffs:
        world.tariff(*tariff)


def test_without_a_tariff_the_cost_is_unknown_not_zero(world):
    replace_tariffs(world)
    data = world.overview()
    for name in ("current", "previous"):
        cost = data["cost"][name]
        assert (cost["value"], cost["currency"], cost["priced"]) == (None, None, 0)
        assert (cost["reasons"], cost["tariff_coverage"]) == (["no_tariff"], 0)
    assert data["energy"]["current"]["complete"] is True
    assert data["tariffs"] == {"periods": [], "truncated": False}


def test_a_tariff_for_part_of_the_window(world):
    """Only the last 6 of 24 hours have a price: 6 x 3 kWh x 10."""
    replace_tariffs(world, (10, at(-6)))
    cost = world.overview()["cost"]
    assert (cost["current"]["value"], cost["current"]["tariff_coverage"]) == ("180.00", 0.25)
    assert cost["current"]["reasons"] == ["no_tariff"]
    assert cost["change"]["reasons"] == ["current_partial", "previous_unavailable"]


def test_each_hour_uses_the_tariff_of_its_own_time(world):
    """18 x 3 kWh at 10 and 6 x 3 at 20. The new price starts exactly at the hour."""
    replace_tariffs(world, (10, None, at(-6)), (20, at(-6)))
    data = world.overview()
    assert (data["cost"]["current"]["value"], data["cost"]["current"]["complete"]) == (
        "900.00",
        True,
    )
    assert [t["rate_per_kwh"] for t in data["tariffs"]["periods"]] == ["20.00", "10.00"]


def test_a_price_change_inside_an_hour_leaves_that_hour_unpriced(world):
    """How much was used before the change is unknown, so neither price is right."""
    change = at(-6) + HOUR / 2
    replace_tariffs(world, (10, None, change), (20, change))
    cost = world.overview()["cost"]["current"]
    assert cost["value"] == "840.00"  # 18 x 3 x 10 and 5 x 3 x 20
    assert (cost["priced"], cost["reasons"]) == (46, ["tariff_changes_inside_interval"])


def test_two_currencies_are_never_added(world):
    replace_tariffs(world, (10, None, at(-6)), (1, at(-6), None, "EUR"))
    cost = world.overview()["cost"]
    assert (cost["current"]["value"], cost["current"]["reasons"]) == (None, ["mixed_currencies"])
    assert (cost["previous"]["value"], cost["previous"]["currency"]) == ("480.00", "INR")
    replace_tariffs(world, (10, None, at(-24)), (1, at(-24), None, "EUR"))
    cost = world.overview()["cost"]
    assert (cost["current"]["value"], cost["current"]["currency"]) == ("72.00", "EUR")
    assert cost["change"]["reasons"] == ["different_currency"]


def test_costs_are_exact(world):
    """Floating point, or rounding each hour, would lose these digits."""
    for code in ("x", "y"):
        world.change(code, "energy", range(-24, 0), "0.000001")
    world.change("x", "energy", [-1], "123456789012.000001")
    replace_tariffs(world, ("0.000007", None))
    # 123456789012.000001 x 0.000007 = 864197.523084000007, plus 47 x 0.000000000007
    assert world.overview()["cost"]["current"]["value"] == "864197.523084000336"


# Clock changes


def test_a_week_with_a_25_hour_day(make_world):
    """In Berlin the clocks went back on 25 October 2026."""
    world = make_world("Europe/Berlin", datetime(2026, 10, 27, 23, tzinfo=UTC))
    world.building("x")
    world.read("x", "energy", range(-169 - 168, 0), 1)
    data = world.overview("7d")
    assert [p["energy_kwh"] for p in data["series"]["current"]] == [24, 24, 24, 24, 25, 24, 24]
    assert [p["quality"]["expected"] for p in data["series"]["current"]] == [24] * 4 + [25, 24, 24]
    assert (data["current_window"]["duration_hours"], data["energy"]["current"]["value"]) == (
        169,
        169,
    )
    assert data["current_window"]["local_start"] == "2026-10-21T00:00:00+02:00"
    assert data["current_window"]["local_end"] == "2026-10-28T00:00:00+01:00"
    assert (data["previous_window"]["duration_hours"], data["energy"]["previous"]["value"]) == (
        168,
        168,
    )
    assert data["energy"]["current"]["complete"] and data["energy"]["previous"]["complete"]
    assert data["energy"]["change"]["reasons"] == ["unequal_duration"]


# Alerts (ADR-003)


def test_alerts_are_counted_by_when_they_occurred(world):
    minute = timedelta(minutes=1)
    first = world.alert(world.x, 2 * minute)
    second = world.alert(world.y, 2 * minute, "acknowledged")
    third = world.alert(world.x, 50 * minute, "resolved", SNAPSHOT - minute)
    edge = world.alert(world.x, 24 * HOUR)  # the first instant of the window
    world.alert(world.x, 24 * HOUR + minute)  # the previous one
    world.alert(world.x, -minute)  # after the snapshot
    data = world.overview()
    alerts = data["alerts"]
    assert (alerts["current_total"], alerts["current_open"]) == (4, 2)
    assert (alerts["previous_total"], alerts["previous_open"]) == (1, None)
    assert alerts["change"] == {"absolute": 3, "percent": 300, "reasons": []}
    assert alerts["reasons"] == ["status_history_not_stored"]
    oldest, newest = alerts["markers"]
    assert oldest["interval_id"] == data["series"]["current"][0]["interval_id"]
    assert [a["id"] for a in oldest["alerts"]] == [edge]
    assert newest["interval_id"] == data["series"]["current"][-1]["interval_id"]
    assert (newest["total"], newest["open"]) == (3, 1)  # three in the same hour
    ids = [a["id"] for a in newest["alerts"]]
    assert ids == [*sorted([first, second], reverse=True), third]
    assert [building(data, c)["open_alerts"] for c in "xy"] == [2, 0]
    assert [building(data, c)["status"] for c in "xy"] == ["attention", "normal"]
    alone = world.overview(building_id=world.y)["alerts"]
    assert (alone["current_total"], alone["current_open"]) == (1, 0)


def test_an_alert_in_an_hour_without_readings_is_still_shown(world):
    for code in ("x", "y"):
        world.remove(code, "energy", [-3])
    world.alert(world.x, 2.5 * HOUR)
    data = world.overview()
    (marker,) = data["alerts"]["markers"]
    point = next(p for p in data["series"]["current"] if p["interval_id"] == marker["interval_id"])
    assert point["energy_kwh"] is None
    assert marker["total"] == 1
    (day,) = world.overview("7d")["alerts"]["markers"]
    assert day["interval_id"] == "day-20261215T183000Z"


def test_an_alert_resolved_after_the_snapshot_makes_the_open_count_unknown(world):
    """It was not resolved yet at the snapshot, but it may have been acknowledged."""
    world.alert(world.x, HOUR, "resolved", SNAPSHOT + HOUR)
    world.alert(world.y, HOUR)
    data = world.overview()
    assert (data["alerts"]["current_total"], data["alerts"]["current_open"]) == (2, None)
    assert data["alerts"]["reasons"] == ["resolved_after_snapshot", "status_history_not_stored"]
    assert [building(data, c)["open_alerts"] for c in "xy"] == [None, 1]
    assert [building(data, c)["status"] for c in "xy"] == ["unknown", "attention"]


def test_alerts_stay_hidden_without_their_capability(world, client_for):
    world.alert(world.x, HOUR, title="Private title")
    world.client = client_for(
        world.id,
        database="twinops_test",
        local_capabilities=frozenset(Capability.__args__) - {"alerts:read"},
    )
    seen = []
    engine = world.client.app.state.database.engine
    event.listen(engine, "before_cursor_execute", lambda *args: seen.append(args[2]))
    data = world.overview()
    assert not any("alerts" in statement for statement in seen)
    assert data["alerts"] == {
        "current_total": None,
        "current_open": None,
        "previous_total": None,
        "previous_open": None,
        "change": None,
        "reasons": ["capability_required"],
        "markers": None,
        "markers_truncated": False,
    }
    assert {(b["open_alerts"], b["status"]) for b in data["buildings"]} == {(None, "unknown")}
    assert "Private title" not in str(data)


def test_many_alerts_are_all_counted_but_not_all_listed(world):
    row = {"building_id": world.x, "type": "t", "severity": "low", "title": "T", "status": "open"}
    row |= {"description": "D", "occurred_at": SNAPSHOT - HOUR / 2}
    world.add(models.Alert, *[row] * 130)
    alerts = world.overview()["alerts"]
    (marker,) = alerts["markers"]
    assert (alerts["current_total"], marker["total"], len(marker["alerts"])) == (130, 130, 100)
    assert alerts["markers_truncated"] is True


# Requests, failures and cost


def test_a_building_of_another_campus_is_not_found(world):
    elsewhere = world.building("e", campus=world.add_campus())
    path = f"campuses/{world.campus}/energy/overview"
    bodies = [
        assert_problem(
            world.client,
            f"{path}?building_id={i}",
            404,
            "RESOURCE_NOT_FOUND",
            headers={"X-Request-ID": "same-request"},
        )
        for i in (elsewhere, uuid.uuid4(), dataset.build()[1].rows[models.Building][0]["id"])
    ]
    assert bodies[0] == bodies[1] == bodies[2]


@pytest.mark.parametrize(
    "query",
    ["period=1d", "period=", "period=24H", "building_id=x", "start=2026-12-16", "period=7d&days=7"],
)
def test_only_the_approved_parameters(world, query):
    path = f"campuses/{world.campus}/energy/overview?{query}"
    assert_problem(world.client, path, 422, "VALIDATION_ERROR")


def test_the_default_period_is_24_hours(world):
    data = get(world.client, f"campuses/{world.campus}/energy/overview")["data"]
    assert data == world.overview("24h")


def test_without_a_snapshot_there_is_no_report(world, monkeypatch):
    """The organization has readings, but no agreed time. The clock must not stand in."""
    monkeypatch.setattr(reference, "DATASETS", reference.DATASETS[:1])
    path = f"campuses/{world.campus}/energy/overview"
    assert_problem(world.client, path, 503, "REPORTING_SNAPSHOT_UNAVAILABLE")
    assert_problem(world.client, "alerts", 503, "REPORTING_SNAPSHOT_UNAVAILABLE")
    world.alert(world.x, HOUR)
    listed = get(world.client, "alerts?start=2026-12-01T00:00:00Z&end=2027-01-01T00:00:00Z")
    assert listed["meta"]["pagination"]["total"] == 1  # this range needs no snapshot


def test_the_number_of_queries_does_not_grow(world):
    engine, seen = world.client.app.state.database.engine, []
    event.listen(engine, "before_cursor_execute", lambda *args: seen.append(args[2]))
    world.overview("24h")
    before = len(seen)
    for number in range(12):
        code = f"n{number}"
        world.building(code)
        world.read(code, "energy", range(-24, 0), 1)
        world.tariff(1, at(-24) + number * HOUR, at(-23) + number * HOUR, campus=world.add_campus())
    seen.clear()
    data = world.overview("30d")
    assert len(seen) == before
    assert len(data["buildings"]) == 14


def test_a_slow_database_is_a_safe_503(world, connect_as):
    path = f"campuses/{world.campus}/energy/overview"
    with connect_as("migrator").engine.connect() as holder:
        holder.execute(text("LOCK TABLE energy_readings IN ACCESS EXCLUSIVE MODE"))
        body = assert_problem(world.client, path, 503, "DATABASE_UNAVAILABLE")
        assert "data" not in body and "energy_readings" not in str(body)
        get(world.client, "alerts")  # does not need the locked table
        assert world.client.app.state.database.engine.pool.checkedout() == 0
    assert world.overview()["energy"]["current"]["value"] == 72


def test_one_response_shows_one_moment(world):
    """A reading arrives after the totals were read. The peak, read later, must not show it."""
    engine, added = world.client.app.state.database.engine, []
    world.remove("x", "demand", [-2])

    def arrive(connection, cursor, statement, *_):
        if "GROUPING SETS" in statement and "energy_readings" in statement and not added:
            added.append(True)
            world.read("x", "demand", [-2], 900)

    event.listen(engine, "after_cursor_execute", arrive)
    peak = world.overview()["peak_demand"]["current"]
    assert added and (peak["value"], peak["quality"]["absent"]) == (60, 1)
    assert world.overview()["peak_demand"]["current"]["value"] == 910
