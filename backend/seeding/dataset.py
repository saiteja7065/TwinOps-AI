"""The synthetic reference dataset. The same version always builds exactly the same rows.

Nothing here was measured. The demo organization reproduces the formula behind the accepted
frontend's demo mode. The isolation organization exists so that tests can prove that one
organization never sees another's data.
"""

import hashlib
import json
import math
import random
import uuid
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal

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
from app.modules.energy.reference import SYNTHETIC_1
from app.modules.twin.geometry import load_site_plans

# The API knows this dataset by its version, seeds and hashes, and takes its snapshot from there.
# If any generated value changes, add a new version there, use it here and update this hash.
GENERATOR_VERSION = SYNTHETIC_1.generator_version
DATASET_SHA256 = "ba9d8513570342a00f27e8b9f86ff693a342811d5a7af7d9e6b06d5f90c204f3"

NAMESPACE = uuid.UUID("6f1d0c1e-5b0a-4f57-9a55-2f7c3c1f8d10")
TIMEZONE = "Asia/Kolkata"
HOUR = timedelta(hours=1)
SNAPSHOT = SYNTHETIC_1.snapshot_at  # midnight in India, not included
DEMO_DAYS = 60
MICRO = Decimal("0.000001")

Row = dict[str, object]
Rows = dict[type[Base], list[Row]]

# Set by the database or by the loader, so they differ between two loads of the same content.
LOAD_COLUMNS = {
    "organizations": {"created_at", "updated_at"},
    "campuses": {"created_at", "updated_at"},
    "buildings": {"created_at", "updated_at"},
    "meters": {"created_at", "updated_at"},
    "data_sources": {"created_at"},
    "ingestion_batches": {"started_at", "completed_at"},
    "tariffs": {"created_at"},
    "energy_readings": {"id", "ingested_at"},
    "alerts": {"created_at"},
}


@dataclass(frozen=True)
class OrganizationData:
    id: uuid.UUID
    name: str
    rows: Rows  # parents come before the rows that refer to them


def stable_id(*path: str) -> uuid.UUID:
    return uuid.uuid5(NAMESPACE, "/".join(path))


def content_columns(model: type[Base]) -> list[str]:
    skipped = LOAD_COLUMNS[model.__tablename__]
    return [column.name for column in model.__table__.columns if column.name not in skipped]


def canonical(model: type[Base], row: Row) -> str:
    """One row as text: fixed column order, UTC times and amounts with six decimal places."""

    def plain(value: object) -> object:
        if isinstance(value, Decimal):
            return f"{value:.6f}"
        if isinstance(value, datetime):
            return value.astimezone(UTC).isoformat()
        return str(value) if isinstance(value, uuid.UUID) else value

    values = [plain(row[name]) for name in content_columns(model)]
    return json.dumps([model.__tablename__, *values], ensure_ascii=True)


def sha256(lines: Iterable[str]) -> str:
    return hashlib.sha256("\n".join(sorted(lines)).encode()).hexdigest()


def dataset_sha256(organizations: Iterable[OrganizationData]) -> str:
    """One hash for every row and the site plans."""
    lines = [load_site_plans().model_dump_json()]
    for organization in organizations:
        for model, rows in organization.rows.items():
            lines += [canonical(model, row) for row in rows]
    return sha256(lines)


# The demo organization. Codes and numbers come from frontend/src/demo.

CAMPUSES = {"main": "Main Campus", "north": "North Campus"}
BUILDINGS = {
    # code: campus, name, type, share of the campus load
    "a": ("main", "Engineering Block", "engineering", 0.39),
    "b": ("main", "Central Library", "library", 0.28),
    "c": ("main", "Science Centre", "laboratory", 0.21),
    "d": ("main", "Administration", "administration", 0.12),
    "e": ("north", "Research Centre", "research", 0.31),
    "f": ("north", "Design Studio", "studio", 0.22),
    "g": ("north", "Student Centre", "student_centre", 0.17),
    "h": ("north", "Lecture Hall", "lecture_hall", 0.09),
}
# Average kW for each local hour. The day before the last has a profile of its own.
# fmt: off
TYPICAL_DAY = (
    102, 92, 98, 84, 88, 107, 136, 185, 248, 266, 251, 285,
    310, 276, 252, 298, 334, 316, 278, 214, 188, 164, 151, 143,
)
DAY_BEFORE_LAST = (
    95, 102, 92, 98, 91, 115, 128, 164, 194, 219, 212, 260,
    239, 214, 227, 259, 270, 246, 215, 206, 156, 143, 139, 131,
)
# fmt: on
# The frontend counts alert ages back from its displayed time, 16 December 23:59 IST.
DISPLAYED_AT = SNAPSHOT - timedelta(minutes=1)
ALERTS = (
    # key, building, hours before DISPLAYED_AT, severity, still open, type, title, description
    (
        "01", "a", "0.2", "high", True, "power_spike", "Unusual power spike",
        "The lab circuit exceeded its synthetic demand threshold of 85 kW. Check the equipment"
        " schedule before investigating further.",
    ),
    (
        "02", "b", "0.7", "medium", True, "after_hours_operation", "HVAC running after hours",
        "Cooling continued past the scheduled closing time in the east reading room.",
    ),
    (
        "03", "c", "2", "low", False, "meter_connection", "Meter connection restored",
        "The ground floor meter resumed reporting after a 15-minute gap. Missing readings have"
        " not been estimated.",
    ),
    (
        "04", "a", "5", "medium", True, "standby_load", "High standby load",
        "The workshop circuit drew 12 kW while the lab was unoccupied.",
    ),
    (
        "05", "d", "33", "low", False, "load_normal", "Load returned to normal",
        "Demand fell below the demonstration threshold during the afternoon.",
    ),
    (
        "06", "e", "1", "high", True, "cooling_demand", "High cooling demand",
        "Cooling demand exceeded the synthetic schedule in the materials lab.",
    ),
    (
        "07", "h", "27", "low", False, "lighting_schedule", "Lighting schedule restored",
        "The lighting timer returned to the expected schedule.",
    ),
)  # fmt: skip


def exact_demo_load(building: str, days_ago: int, hour: int) -> float:
    profile = DAY_BEFORE_LAST if days_ago == 1 else TYPICAL_DAY
    factor = 1.0
    if days_ago >= 2:
        factor = 0.93 + 0.13 * math.cos(days_ago * 2.4) - (0.18 if days_ago % 7 == 3 else 0)
    wave = 1 + 0.08 * math.sin(ord(building) * 3 + hour * 0.7 + days_ago)
    return profile[hour] * BUILDINGS[building][3] * factor * wave


def demo_load(building: str, days_ago: int, hour: int) -> Decimal:
    """Average kW in one local hour. Over one hour, the same number is the energy in kWh."""
    return Decimal(exact_demo_load(building, days_ago, hour)).quantize(MICRO)


class Builder:
    """Collects the rows of one organization and fills in what they have in common."""

    def __init__(self, slug: str, name: str, seed: int) -> None:
        self.slug, self.name, self.seed = slug, name, seed
        self.id = self.key("organization")
        self.rows: Rows = {
            model: []
            for model in (
                Organization,
                Campus,
                Building,
                Meter,
                DataSource,
                IngestionBatch,
                Tariff,
                EnergyReading,
                Alert,
            )
        }
        row: Row = {"id": self.id, "name": name, "slug": slug, "status": "active"}
        self.rows[Organization].append(row)
        self.source = self.key("source")
        self.add(
            DataSource,
            id=self.source,
            name=f"{name}: synthetic generator",
            source_type="synthetic",
            reference="backend/seeding/dataset.py",
            attribution="Invented for the TwinOps AI prototype. Not a measurement.",
            licence=None,
        )

    def key(self, *path: str) -> uuid.UUID:
        return stable_id(self.slug, *path)

    def batch(self, kind: str) -> uuid.UUID:
        return self.key("batch", GENERATOR_VERSION, kind)

    def add(self, model: type[Base], **values: object) -> None:
        self.rows[model].append({"organization_id": self.id} | values)

    def campus(self, code: str, name: str, rate: str, first_hour: datetime) -> None:
        campus = self.key("campus", code)
        self.add(Campus, id=campus, name=name, code=code, timezone=TIMEZONE, status="active")
        self.add(
            Tariff,
            id=self.key("tariff", code),
            campus_id=campus,
            resource="electricity",
            currency="INR",
            rate=Decimal(rate),
            effective_from=first_hour,
            effective_to=None,
        )

    def building(self, campus: str, code: str, name: str, building_type: str) -> None:
        building = self.key("building", code)
        self.add(
            Building,
            id=building,
            campus_id=self.key("campus", campus),
            name=name,
            code=code,
            building_type=building_type,
            area_m2=None,  # unknown: nobody measured an invented building
            floor_count=None,
            status="active",
        )
        for stream, kind, unit in (
            ("energy", "interval_energy", "kWh"),
            ("demand", "average_demand", "kW"),
        ):
            self.add(
                Meter,
                id=self.key("meter", code, stream),
                building_id=building,
                name=f"{name}: total {stream}",
                external_key=f"{code}-{stream}",
                resource="electricity",
                measurement_kind=kind,
                unit=unit,
                interval_seconds=3600,
                aggregation_role="total",
                status="active",
            )

    def hour(self, building: str, start: datetime, value: Decimal) -> None:
        """Both streams of one hour. An average of x kW for one hour is exactly x kWh."""
        for stream in ("energy", "demand"):
            self.add(
                EnergyReading,
                meter_id=self.key("meter", building, stream),
                interval_start=start,
                interval_end=start + HOUR,
                value=value,
                quality="valid",
                ingestion_batch_id=self.batch("readings"),
            )

    def alert(
        self,
        key: str,
        building: str,
        occurred_at: datetime,
        severity: str,
        still_open: bool,
        alert_type: str,
        title: str,
        description: str,
        meter: str | None = None,
    ) -> None:
        self.add(
            Alert,
            id=self.key("alert", key),
            building_id=self.key("building", building),
            meter_id=self.key("meter", building, meter) if meter else None,
            type=alert_type,
            severity=severity,
            status="open" if still_open else "resolved",
            title=title,
            description=description,
            occurred_at=occurred_at,
            resolved_at=None if still_open else occurred_at,
            ingestion_batch_id=self.batch("alerts"),
        )

    def finish(self) -> OrganizationData:
        for kind, model in (("readings", EnergyReading), ("alerts", Alert)):
            rows = self.rows[model]
            self.add(
                IngestionBatch,
                id=self.batch(kind),
                data_source_id=self.source,
                generator_version=GENERATOR_VERSION,
                seed=self.seed,
                content_sha256=sha256(canonical(model, row) for row in rows),
                status="completed",
                row_count=len(rows),
            )
        return OrganizationData(self.id, self.name, self.rows)


def build_demo() -> OrganizationData:
    # The formula contains no random numbers, so this seed identifies the batch and no more.
    builder = Builder("twinops-demo", "TwinOps Demo (synthetic)", seed=20261216)
    first_hour = SNAPSHOT - DEMO_DAYS * 24 * HOUR
    for code, name in CAMPUSES.items():
        builder.campus(code, name, rate="8.5", first_hour=first_hour)
    for code, (campus, name, building_type, _) in BUILDINGS.items():
        builder.building(campus, code, name, building_type)
        for index in range(DEMO_DAYS * 24):
            day, hour = divmod(index, 24)  # India has no clock changes, so every day has 24 hours
            builder.hour(
                code, first_hour + index * HOUR, demo_load(code, DEMO_DAYS - 1 - day, hour)
            )
    for key, building, age, *details in ALERTS:
        # Only this alert is about the whole building. The others name circuits without a meter.
        meter = "demand" if key == "05" else None
        occurred_at = DISPLAYED_AT - timedelta(minutes=int(Decimal(age) * 60))
        builder.alert(key, building, occurred_at, *details, meter=meter)
    return builder.finish()


def build_isolation() -> OrganizationData:
    """One building and one day, around 1,000 kWh an hour so that any leak is obvious."""
    builder = Builder("isolation-test", "Isolation Test (synthetic)", seed=4242)
    numbers = random.Random(builder.seed)  # noqa: S311 - repeatable on purpose, not a secret
    first_hour = SNAPSHOT - 24 * HOUR
    builder.campus("isolation", "Isolation Campus", rate="99", first_hour=first_hour)
    builder.building("isolation", "z", "Isolation Building", "test")
    for hour in range(24):
        value = Decimal(1000 + numbers.random()).quantize(MICRO)
        builder.hour("z", first_hour + hour * HOUR, value)
    builder.alert(
        "01",
        "z",
        DISPLAYED_AT,
        "low",
        True,
        "isolation_test",
        "Isolation test alert",
        "Must never be visible to another organization.",
        meter="energy",
    )
    return builder.finish()


def build() -> tuple[OrganizationData, ...]:
    return build_demo(), build_isolation()
