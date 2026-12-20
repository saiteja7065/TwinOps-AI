"""What the generator builds, before any database is involved."""

import hashlib
import json
import re
from collections import Counter
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.models import Alert, Base, Building, Campus, EnergyReading, IngestionBatch, Meter
from app.modules.energy.reference import DATASETS, SYNTHETIC_1
from app.modules.twin.geometry import MANIFEST, SitePlans, load_site_plans
from seeding import __main__ as command
from seeding import dataset
from seeding.settings import SeedSettings
from tests.conftest import BACKEND

FRONTEND = json.loads((BACKEND / "tests/data/frontend_fixtures.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def built():
    return dataset.build()


def test_content_matches_the_recorded_hash_every_time(built):
    assert dataset.dataset_sha256(built) == dataset.DATASET_SHA256
    assert dataset.dataset_sha256(dataset.build()) == dataset.DATASET_SHA256


def test_hash_ignores_row_order_and_notices_any_change(built):
    demo, isolation = built
    reordered = {model: rows[::-1] for model, rows in demo.rows.items()}
    other_order = dataset.OrganizationData(demo.id, demo.name, reordered)
    assert dataset.dataset_sha256([isolation, other_order]) == dataset.DATASET_SHA256

    first, *rest = demo.rows[EnergyReading]
    changed = first | {"value": first["value"] + dataset.MICRO}
    rows = demo.rows | {EnergyReading: [changed, *rest]}
    one_digit = dataset.OrganizationData(demo.id, demo.name, rows)
    assert dataset.dataset_sha256([one_digit, isolation]) != dataset.DATASET_SHA256


def test_equal_amounts_hash_equally():
    row = dict.fromkeys(dataset.content_columns(EnergyReading))
    texts = {
        dataset.canonical(EnergyReading, row | {"value": Decimal(value)})
        for value in ("8.5", "8.500000", "85E-1")
    }
    assert len(texts) == 1


def test_every_column_is_either_generated_or_known_to_vary(built):
    for organization in built:
        for model, rows in organization.rows.items():
            assert all(set(row) == set(dataset.content_columns(model)) for row in rows)
    assert {model.__table__.name for model in built[0].rows} == set(Base.metadata.tables)


def test_one_value_calculated_by_hand(built):
    """Administration, 16 December, midnight: 102 x 0.12 x (1 + 0.08 x sin(100 x 3)).

    sin(300) = -0.999755840, so the wave is 0.920019533 and the load is 12.24 x 0.920019533.
    """
    assert dataset.demo_load("d", days_ago=0, hour=0) == Decimal("11.261039")


def test_rounding_cannot_differ_between_computers(built):
    """Each value is far enough from a rounding boundary to survive a tiny sin() difference."""
    for building in dataset.BUILDINGS:
        for days_ago in range(dataset.DEMO_DAYS):
            for hour in range(24):
                exact = dataset.exact_demo_load(building, days_ago, hour)
                distance = abs(Decimal(exact) * 10**6 % 1 - Decimal("0.5"))
                assert distance > Decimal("1e-7")  # 1e-13 kWh; sin() errors reach about 1e-14


def test_batches_describe_their_rows(built):
    for organization in built:
        rows = [*organization.rows[EnergyReading], *organization.rows[Alert]]
        members = Counter(row["ingestion_batch_id"] for row in rows)
        batches = organization.rows[IngestionBatch]
        assert members == {batch["id"]: batch["row_count"] for batch in batches}
        assert len({batch["content_sha256"] for batch in batches}) == 2


def test_the_api_recognizes_exactly_the_generated_batches(built):
    """The API never imports the generator, so this is what keeps the two in agreement."""
    assert {
        organization.id: {
            (
                row["id"],
                row["generator_version"],
                row["seed"],
                row["content_sha256"],
                row["row_count"],
            )
            for row in organization.rows[IngestionBatch]
        }
        for organization in built
    } == {
        organization_id: {
            (id, SYNTHETIC_1.generator_version, seed, sha256, rows) for id, sha256, rows in batches
        }
        for organization_id, (seed, batches) in SYNTHETIC_1.batches.items()
    }
    assert len({dataset.generator_version for dataset in DATASETS}) == len(DATASETS)


def test_the_snapshot_is_one_instant_in_utc_and_in_india(built):
    midnight = datetime.fromisoformat("2026-12-17T00:00:00+05:30")
    assert dataset.SNAPSHOT == SYNTHETIC_1.snapshot_at == midnight
    assert SYNTHETIC_1.snapshot_at.isoformat() == "2026-12-16T18:30:00+00:00"
    assert SYNTHETIC_1.snapshot_at.utcoffset() == timedelta(0)
    for days, start in {1: 15, 7: 9}.items():  # the windows R0.1B.6 will count back from it
        start_utc = datetime(2026, 12, start, 18, 30, tzinfo=UTC)
        assert SYNTHETIC_1.snapshot_at - timedelta(days=days) == start_utc
    for organization in built:
        ends = [row["interval_end"] for row in organization.rows[EnergyReading]]
        assert max(ends) == midnight


def test_settings_template_names_the_demo_organization(built):
    template = (BACKEND / ".env.example").read_text(encoding="utf-8")
    assert f"TWINOPS_LOCAL_ORGANIZATION_ID={built[0].id}" in template


def test_names_come_from_the_accepted_frontend(built):
    rows = built[0].rows
    campuses = {row["id"]: row for row in rows[Campus]}
    found = {
        (campuses[row["campus_id"]]["code"], row["code"], row["name"]) for row in rows[Building]
    }
    assert found == {
        (campus["id"], building["id"], building["name"])
        for campus in FRONTEND["campuses"]
        for building in campus["buildings"]
    }
    texts = {(row["title"], row["description"], row["severity"]) for row in rows[Alert]}
    assert texts == {
        (alert["title"], alert["detail"], alert["severity"].lower()) for alert in FRONTEND["alerts"]
    }


def test_the_recorded_frontend_results_are_current():
    """If the frontend demo changes, run scripts/export_frontend_fixtures.mjs and review."""
    for name, recorded in FRONTEND["sources"].items():
        text = (BACKEND.parent / "frontend/src/demo" / name).read_text(encoding="utf-8")
        assert hashlib.sha256(text.encode()).hexdigest() == recorded


# Geometry


def test_site_plans_cover_every_building_on_its_own_campus(built):
    expected = {
        (row["campus_id"], row["id"])
        for organization in built
        for row in organization.rows[Building]
    }
    plans = load_site_plans()
    assert plans.illustrative
    found = [
        (plan.campus_id, part.building_id) for plan in plans.campuses for part in plan.components
    ]
    assert len(found) == 9 and set(found) == expected


def test_site_plans_equal_the_accepted_frontend():
    plans = {plan.campus_id: plan for plan in load_site_plans().campuses}
    for code, drawn in FRONTEND["plans"].items():
        plan = plans[dataset.stable_id("twinops-demo", "campus", code)]
        assert (plan.width, plan.depth) == (drawn["width"], drawn["depth"])
        assert [(p.x, p.y, p.width, p.depth) for p in plan.paths] == [
            (p["x"], p["y"], p["w"], p["d"]) for p in drawn["paths"]
        ]
        assert {
            part.building_id: [
                (v.x, v.y, v.width, v.depth, v.base_storeys, v.storeys) for v in part.volumes
            ]
            for part in plan.components
        } == {
            dataset.stable_id("twinops-demo", "building", building): [
                (v["x"], v["y"], v["w"], v["d"], v.get("base", 0), v["floors"]) for v in volumes
            ]
            for building, volumes in drawn["buildings"].items()
        }


@pytest.mark.parametrize(
    "damage",
    [
        lambda m: m.update(illustrative=False),
        lambda m: m.update(model_url="https://example.com/model.glb"),
        lambda m: m["campuses"].append(m["campuses"][0]),
        lambda m: m["campuses"][0]["components"].append(m["campuses"][1]["components"][0]),
        lambda m: m["campuses"][0]["components"][0]["volumes"].clear(),
        lambda m: m["campuses"][0]["components"][0]["volumes"][0].update(width=217),
        lambda m: m["campuses"][0]["components"][0]["volumes"][0].update(x=-1),
        lambda m: m["campuses"][0]["components"][0]["volumes"][0].update(storeys=0),
    ],
    ids=["real", "url", "campus", "building", "empty", "outside", "negative", "flat"],
)
def test_damaged_site_plans_are_refused(damage):
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    SitePlans.model_validate(manifest, strict=False)
    damage(manifest)
    with pytest.raises(ValidationError):
        SitePlans.model_validate(manifest, strict=False)


# The command


def seed_settings(**changes):
    return SeedSettings(_env_file=None, **{"db_password": "unit-test-password"} | changes)


@pytest.mark.parametrize(
    "change", [{"db_user": "twinops_runtime"}, {"db_host": "10.0.0.1"}, {"db_pool_size": 2}]
)
def test_loader_settings_accept_only_the_local_seed_role(change):
    seed_settings()
    with pytest.raises(ValidationError):
        seed_settings(**change)


def test_command_names_an_invalid_setting_and_hides_its_value(monkeypatch, capsys):
    monkeypatch.setenv("TWINOPS_SEED_DB_PASSWORD", "short-secret")
    assert command.main([]) == 1
    error = capsys.readouterr().err
    assert "db_password" in error and "short-secret" not in error


def test_command_refuses_content_that_differs_from_the_recorded_hash(monkeypatch, capsys):
    monkeypatch.setattr(command, "SeedSettings", seed_settings)
    monkeypatch.setattr(command, "DATASET_SHA256", "0" * 64)
    assert command.main([]) == 1
    assert "different content" in capsys.readouterr().err


def test_the_api_never_imports_the_loader():
    for path in (BACKEND / "app").rglob("*.py"):
        assert not re.search(r"^\s*(from|import) seeding", path.read_text(encoding="utf-8"), re.M)


def test_both_streams_hold_the_same_number(built):
    """x kW on average for one hour is x kWh."""
    for organization in built:
        kinds = {row["id"]: (row["building_id"], row["unit"]) for row in organization.rows[Meter]}
        values = {"kWh": {}, "kW": {}}
        for row in organization.rows[EnergyReading]:
            building, unit = kinds[row["meter_id"]]
            values[unit][building, row["interval_start"]] = row["value"]
        assert values["kWh"] == values["kW"] and len(values["kWh"]) in (11520, 24)
