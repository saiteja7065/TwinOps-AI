"""The API's answers for all 30 selections of the accepted frontend demo.

The demo computes in floating point, and the database stores six decimals, so a sum may differ
by half of the last digit for each reading in it. Nothing else may differ, except what
docs/api/energy-and-alerts-api.md lists under "Differences from the demo".
"""

import json
from decimal import Decimal

import pytest

from app.models import Building, Campus
from seeding import dataset
from tests.conftest import BACKEND
from tests.integration.conftest import get

pytestmark = pytest.mark.integration

FRONTEND = json.loads((BACKEND / "tests/data/frontend_fixtures.json").read_text(encoding="utf-8"))
DEMO = dataset.build()[0]
CAMPUSES = {row["code"]: row["id"] for row in DEMO.rows[Campus]}
BUILDINGS = {row["code"]: row["id"] for row in DEMO.rows[Building]}
HOURS = {"24h": 24, "7d": 168, "30d": 720}


def near(value, readings, rate=1.0):
    return pytest.approx(value, rel=1e-12, abs=readings * 0.5e-6 * rate + 1e-9)


@pytest.mark.parametrize(
    "selection",
    FRONTEND["selections"],
    ids=lambda s: f"{s['campus']}-{s['building']}-{s['period']}",
)
def test_the_api_agrees_with_the_demo(client_for, reference, selection):
    one = selection["building"] != "all"
    query = {"period": selection["period"]}
    query |= {"building_id": BUILDINGS[selection["building"]]} if one else {}
    path = f"campuses/{CAMPUSES[selection['campus']]}/energy/overview"
    body = get(client_for(DEMO.id), path, params=query)
    data = body["data"]
    buildings, hours = 1 if one else 4, HOURS[selection["period"]]
    assert body["meta"]["snapshot_at"] == data["current_window"]["end"] == "2026-12-16T18:30:00Z"

    for name in ("current", "previous"):
        shown = selection[name]
        energy, cost = data["energy"][name], data["cost"][name]
        assert energy["quality"]["valid"] == buildings * hours
        assert energy["value"] == near(shown["kWh"], buildings * hours)
        assert float(cost["value"]) == near(shown["cost"], buildings * hours, 8.5)
        assert (cost["currency"], cost["complete"]) == ("INR", True)
        points = data["series"][name]
        assert len(points) == len(selection["series"])
        for point, drawn in zip(points, selection["series"], strict=True):
            assert point["energy_kwh"] == near(drawn[name], buildings * hours / len(points))
        exact = sum(Decimal(str(point["energy_kwh"])) for point in points)
        assert float(exact) == pytest.approx(energy["value"], rel=1e-12)
    for point, drawn in zip(data["series"]["current"], selection["series"], strict=True):
        local = point["local_start"]
        if selection["period"] == "24h":
            assert drawn["label"] == local[11:16]
        else:
            months = {"10": "Oct", "11": "Nov", "12": "Dec"}
            assert drawn["label"] == f"{int(local[8:10])} {months[local[5:7]]}"

    current, previous = selection["current"], selection["previous"]
    assert data["current_demand"]["current"]["value"] == near(current["kW"], buildings)
    # The demo compares with the last hour of the previous window, which is the same hour here.
    assert data["current_demand"]["previous"]["value"] == near(previous["kW"], buildings)
    expected = (current["kWh"] - previous["kWh"]) / previous["kWh"] * 100
    assert data["energy"]["change"]["percent"] == pytest.approx(expected, abs=1e-4)

    usage = {item["code"]: item for item in data["buildings"]}
    assert set(usage) == {item["id"] for item in selection["usage"]}
    for item in selection["usage"]:
        shown = usage[item["id"]]
        assert shown["energy"]["value"] == near(item["kWh"], hours)
        share = item["kWh"] / current["kWh"] * 100
        assert shown["share_percent"] == pytest.approx(share, abs=1e-4)
        assert (shown["status"] == "attention") == item["attention"]
    assert sum(item["share_percent"] for item in usage.values()) == pytest.approx(100)

    # The demo lists every alert of the period and counts the open ones. ADR-003 returns both.
    alerts = data["alerts"]
    assert alerts["current_total"] == len(selection["alerts"])
    assert alerts["current_open"] == current["anomalies"]
    titles = {a["title"] for a in FRONTEND["alerts"] if a["id"] in selection["alerts"]}
    assert {a["title"] for marker in alerts["markers"] for a in marker["alerts"]} == titles
    assert alerts["previous_total"] == (
        {"a": 0, "b": 0, "c": 0, "d": 1, "e": 0, "f": 0, "g": 0, "h": 1, "all": 1}[
            selection["building"]
        ]
        if selection["period"] == "24h"
        else 0
    )


def test_main_campus_has_four_alerts_of_which_three_are_open(client_for, reference):
    alerts = get(client_for(DEMO.id), f"campuses/{CAMPUSES['main']}/energy/overview")["data"][
        "alerts"
    ]
    assert (alerts["current_total"], alerts["current_open"]) == (4, 3)


def test_the_peak_is_the_highest_point_of_the_demo_chart(client_for, reference):
    """One kWh in one hour is an average of one kW, so the 24-hour chart also shows demand."""
    for selection in FRONTEND["selections"]:
        if selection["building"] == "all" and selection["period"] == "24h":
            path = f"campuses/{CAMPUSES[selection['campus']]}/energy/overview"
            peak = get(client_for(DEMO.id), path)["data"]["peak_demand"]
            for name in ("current", "previous"):
                highest = max(point[name] for point in selection["series"])
                assert peak[name]["value"] == near(highest, 4)
