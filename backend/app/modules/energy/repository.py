"""Where the stored data came from, and the sums behind the energy overview.

PostgreSQL adds up readings, so a request returns a few hundred groups and never single rows.
Every table in every query is limited to the organization. All values are bound parameters.
"""

from collections.abc import Collection, Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any, NamedTuple
from uuid import UUID

from sqlalchemy import and_, select, text
from sqlalchemy.orm import Session

from app.models import DataSource, IngestionBatch, Tariff
from app.modules.energy.calculations import PricedGroup


class BatchRecord(NamedTuple):
    """How one load of data identifies itself."""

    id: UUID
    generator_version: str | None
    seed: int | None
    content_sha256: str
    row_count: int
    status: str
    source_type: str


def source_types(session: Session, organization_id: UUID) -> Sequence[str]:
    query = select(DataSource.source_type).where(DataSource.organization_id == organization_id)
    return session.scalars(query.distinct().order_by(DataSource.source_type)).all()


def batch_records(session: Session, organization_id: UUID) -> list[BatchRecord]:
    source = (
        DataSource.organization_id == organization_id,
        DataSource.id == IngestionBatch.data_source_id,
    )
    query = (
        select(
            IngestionBatch.id,
            IngestionBatch.generator_version,
            IngestionBatch.seed,
            IngestionBatch.content_sha256,
            IngestionBatch.row_count,
            IngestionBatch.status,
            DataSource.source_type,
        )
        .join(DataSource, and_(*source))
        .where(IngestionBatch.organization_id == organization_id)
    )
    return [BatchRecord(*row) for row in session.execute(query)]


class BuildingStreams(NamedTuple):
    """A building and its active total streams. Submeters are never read."""

    id: UUID
    code: str
    name: str
    status: str
    energy: UUID | None
    demand: UUID | None


STREAMS = text("""
    SELECT b.id, b.code, b.name, b.status, e.id AS energy, d.id AS demand
    FROM buildings b
    LEFT JOIN meters e ON e.organization_id = :organization_id AND e.building_id = b.id
        AND e.resource = 'electricity' AND e.measurement_kind = 'interval_energy'
        AND e.aggregation_role = 'total' AND e.status = 'active'
    LEFT JOIN meters d ON d.organization_id = :organization_id AND d.building_id = b.id
        AND d.resource = 'electricity' AND d.measurement_kind = 'average_demand'
        AND d.aggregation_role = 'total' AND d.status = 'active'
    WHERE b.organization_id = :organization_id AND b.campus_id = :campus_id
        AND (CAST(:building_id AS uuid) IS NULL OR b.id = :building_id)
    ORDER BY b.code, b.id
""")


def building_streams(
    session: Session, organization_id: UUID, campus_id: UUID, building_id: UUID | None
) -> list[BuildingStreams]:
    values = {
        "organization_id": organization_id,
        "campus_id": campus_id,
        "building_id": building_id,
    }
    return [BuildingStreams(*row) for row in session.execute(STREAMS, values)]


class ReadingGroup(NamedTuple):
    """All readings of one chart interval, or of one stream in the current window."""

    amount: Decimal | None
    observed: int
    valid: int
    missing: int
    suspect: int
    invalid: int


class PeakRow(NamedTuple):
    current: bool
    highest_complete: Decimal | None
    highest_complete_at: datetime | None
    highest_seen: Decimal | None
    complete_hours: int


class DemandRow(NamedTuple):
    meter_id: UUID
    interval_start: datetime
    value: Decimal | None
    quality: str


class ProvenanceRow(NamedTuple):
    source_type: str
    generator_version: str | None
    seed: int | None
    readings: int


# width_bucket finds the interval of a reading by binary search in the borders, so there is no
# join with a table of intervals.
TOTALS = text("""
    SELECT energy, slot, meter_id, slot >= :middle_slot AS current,
        sum(value) FILTER (WHERE quality = 'valid'),
        count(*),
        count(*) FILTER (WHERE quality = 'valid'),
        count(*) FILTER (WHERE quality = 'missing'),
        count(*) FILTER (WHERE quality = 'suspect'),
        count(*) FILTER (WHERE quality = 'invalid')
    FROM (
        SELECT r.meter_id = ANY(:energy_meters) AS energy, r.meter_id, r.value, r.quality,
            width_bucket(r.interval_start, CAST(:edges AS timestamptz[])) - 1 AS slot
        FROM energy_readings r
        WHERE r.organization_id = :organization_id AND r.meter_id = ANY(:meters)
            AND r.interval_start >= :start AND r.interval_end <= :end
    ) AS readings
    GROUP BY GROUPING SETS ((energy, slot), (meter_id, slot >= :middle_slot))
""")
# Buildings are added up hour by hour first. Adding their separate peaks would be wrong.
PEAKS = text("""
    SELECT interval_start >= :middle AS current,
        max(total) FILTER (WHERE complete),
        (array_agg(interval_start ORDER BY total DESC, interval_start)
            FILTER (WHERE complete))[1],
        max(total),
        count(*) FILTER (WHERE complete)
    FROM (
        SELECT r.interval_start, sum(r.value) FILTER (WHERE r.quality = 'valid') AS total,
            count(*) FILTER (WHERE r.quality = 'valid') = :streams AS complete
        FROM energy_readings r
        WHERE r.organization_id = :organization_id AND r.meter_id = ANY(:meters)
            AND r.interval_start >= :start AND r.interval_end <= :end
        GROUP BY r.interval_start
    ) AS hours
    GROUP BY 1
""")
COSTS = text("""
    SELECT r.interval_start >= :middle AS current, t.currency, count(*), sum(r.value * t.rate),
        count(*) FILTER (WHERE t.id IS NULL AND EXISTS (
            SELECT FROM tariffs o WHERE o.organization_id = :organization_id
                AND o.campus_id = :campus_id AND o.resource = 'electricity'
                AND o.effective_from < r.interval_end
                AND (o.effective_to IS NULL OR o.effective_to > r.interval_start)
        ))
    FROM energy_readings r
    LEFT JOIN tariffs t ON t.organization_id = :organization_id AND t.campus_id = :campus_id
        AND t.resource = 'electricity' AND t.effective_from <= r.interval_start
        AND (t.effective_to IS NULL OR t.effective_to >= r.interval_end)
    WHERE r.organization_id = :organization_id AND r.meter_id = ANY(:meters)
        AND r.interval_start >= :start AND r.interval_end <= :end AND r.quality = 'valid'
    GROUP BY 1, 2 ORDER BY 1, 2
""")
DEMAND = text("""
    SELECT r.meter_id, r.interval_start, r.value, r.quality
    FROM energy_readings r
    WHERE r.organization_id = :organization_id AND r.meter_id = ANY(:meters)
        AND r.interval_start = ANY(:starts)
        AND r.interval_end = r.interval_start + interval '1 hour'
""")
PROVENANCE = text("""
    SELECT s.source_type, b.generator_version, b.seed, sum(used.readings)::bigint
    FROM (
        SELECT r.ingestion_batch_id, count(*) AS readings
        FROM energy_readings r
        WHERE r.organization_id = :organization_id AND r.meter_id = ANY(:meters)
            AND r.interval_start >= :start AND r.interval_end <= :end
        GROUP BY 1
    ) AS used
    JOIN ingestion_batches b
        ON b.organization_id = :organization_id AND b.id = used.ingestion_batch_id
    JOIN data_sources s ON s.organization_id = :organization_id AND s.id = b.data_source_id
    GROUP BY 1, 2, 3 ORDER BY 1, 2, 3
""")


@dataclass(frozen=True)
class Readings:
    """The readings of some streams in two windows that touch: [start, middle) and [middle, end)."""

    session: Session
    organization_id: UUID
    start: datetime
    middle: datetime
    end: datetime

    def _rows(self, query: Any, meters: Collection[UUID], **values: object) -> Sequence[Any]:
        bounds = {"start": self.start, "end": self.end, "meters": list(meters)}
        own = {"organization_id": self.organization_id}
        return self.session.execute(query, own | bounds | values).all()

    def totals(
        self, energy: Collection[UUID], demand: Collection[UUID], edges: Sequence[datetime]
    ) -> tuple[dict[tuple[bool, int], ReadingGroup], dict[UUID, ReadingGroup]]:
        """By (is energy, interval), and by stream for the current window. Empty ones are left out.

        An interval is its position in `edges`, the borders of all intervals from old to new.
        """
        rows = self._rows(
            TOTALS,
            [*energy, *demand],
            energy_meters=list(energy),
            edges=list(edges),
            middle_slot=edges.index(self.middle),
        )
        by_slot, by_meter = {}, {}
        for is_energy, slot, meter, current, *numbers in rows:
            if slot is not None:
                by_slot[is_energy, slot] = ReadingGroup(*numbers)
            elif current:
                by_meter[meter] = ReadingGroup(*numbers)
        return by_slot, by_meter

    def peaks(self, demand: Collection[UUID]) -> dict[bool, PeakRow]:
        rows = self._rows(PEAKS, demand, middle=self.middle, streams=len(demand))
        return {row[0]: PeakRow(*row) for row in rows}

    def costs(
        self, energy: Collection[UUID], campus_id: UUID
    ) -> tuple[list[PricedGroup], list[PricedGroup]]:
        """The current and the previous window, by currency."""
        rows = self._rows(COSTS, energy, middle=self.middle, campus_id=campus_id)
        found: dict[bool, list[PricedGroup]] = {True: [], False: []}
        for current, *group in rows:
            found[current].append(PricedGroup(*group))
        return found[True], found[False]

    def provenance(self, meters: Collection[UUID]) -> list[ProvenanceRow]:
        return [ProvenanceRow(*row) for row in self._rows(PROVENANCE, meters)]


def demand_at(
    session: Session, organization_id: UUID, meters: Collection[UUID], starts: Collection[datetime]
) -> list[DemandRow]:
    values = {"organization_id": organization_id, "meters": list(meters), "starts": list(starts)}
    return [DemandRow(*row) for row in session.execute(DEMAND, values)]


def tariffs_between(
    session: Session,
    organization_id: UUID,
    campus_id: UUID,
    start: datetime,
    end: datetime,
    limit: int,
) -> Sequence[Tariff]:
    query = select(Tariff).where(
        Tariff.organization_id == organization_id,
        Tariff.campus_id == campus_id,
        Tariff.resource == "electricity",
        Tariff.effective_from < end,
        Tariff.effective_to.is_(None) | (Tariff.effective_to > start),
    )
    return session.scalars(query.order_by(Tariff.effective_from.desc()).limit(limit)).all()
