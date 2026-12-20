"""Every query names the organization. Row-level security is a second barrier, not the only one."""

from collections.abc import Collection, Sequence
from datetime import datetime
from typing import Any, NamedTuple
from uuid import UUID

from sqlalchemy import Row, Select, and_, select, text
from sqlalchemy.orm import Session

from app.models import Alert, Building, DataSource, IngestionBatch
from app.modules.alerts.schemas import AlertQuery
from app.pagination import fetch_page
from app.schemas import Pagination

NEWEST_FIRST = (Alert.occurred_at.desc(), Alert.id.desc())


class AlertGroup(NamedTuple):
    total: int
    open: int
    resolved_later: int


COUNTS = text("""
    SELECT slot, building_id, slot >= :first_current AS current, count(*),
        count(*) FILTER (WHERE status = 'open'),
        count(*) FILTER (WHERE resolved_at > :snapshot)
    FROM (
        SELECT a.building_id, a.status, a.resolved_at,
            width_bucket(a.occurred_at, CAST(:edges AS timestamptz[])) - 1 AS slot
        FROM alerts a
        WHERE a.organization_id = :organization_id AND a.building_id = ANY(:buildings)
            AND a.occurred_at >= :start AND a.occurred_at < :end
    ) AS found
    GROUP BY GROUPING SETS ((slot), (building_id, slot >= :first_current))
""")


def count_alerts(
    session: Session,
    organization_id: UUID,
    buildings: Collection[UUID],
    edges: Sequence[datetime],
    first_current: int,
    snapshot: datetime,
) -> tuple[dict[int, AlertGroup], dict[UUID, AlertGroup]]:
    """By interval, and by building from interval `first_current` on. Empty ones are left out."""
    values = {
        "organization_id": organization_id,
        "buildings": list(buildings),
        "edges": list(edges),
        "start": edges[0],
        "end": edges[-1],
        "first_current": first_current,
        "snapshot": snapshot,
    }
    by_slot, by_building = {}, {}
    for slot, building, current, *numbers in session.execute(COUNTS, values):
        if slot is not None:
            by_slot[slot] = AlertGroup(*numbers)
        elif current:
            by_building[building] = AlertGroup(*numbers)
    return by_slot, by_building


def occurred(organization_id: UUID, start: datetime, end: datetime) -> Select[tuple[Alert]]:
    return select(Alert).where(
        Alert.organization_id == organization_id,
        Alert.occurred_at >= start,
        Alert.occurred_at < end,
    )


def latest_between(
    session: Session,
    organization_id: UUID,
    buildings: Collection[UUID],
    start: datetime,
    end: datetime,
    limit: int,
) -> Sequence[Alert]:
    query = occurred(organization_id, start, end).where(Alert.building_id.in_(buildings))
    return session.scalars(query.order_by(*NEWEST_FIRST).limit(limit)).all()


def list_alerts(
    session: Session, organization_id: UUID, filters: AlertQuery, start: datetime, end: datetime
) -> tuple[Sequence[Alert], Pagination]:
    query = occurred(organization_id, start, end)
    if filters.campus_id:
        own = (Building.organization_id == organization_id, Building.campus_id == filters.campus_id)
        query = query.where(Alert.building_id.in_(select(Building.id).where(*own)))
    if filters.building_id:
        query = query.where(Alert.building_id == filters.building_id)
    if filters.status:
        query = query.where(Alert.status == filters.status)
    if filters.severity:
        query = query.where(Alert.severity == filters.severity)
    return fetch_page(session, query, NEWEST_FIRST, filters)


def find_alert(session: Session, organization_id: UUID, alert_id: UUID) -> Alert | None:
    own = Alert.organization_id == organization_id
    return session.scalar(select(Alert).where(own, Alert.id == alert_id))


def origins(
    session: Session, organization_id: UUID, alerts: Collection[UUID]
) -> dict[UUID, Row[Any]]:
    """The campus and the kind of source of each alert, in one query for a whole page."""
    building = and_(Building.organization_id == organization_id, Building.id == Alert.building_id)
    batch = and_(
        IngestionBatch.organization_id == organization_id,
        IngestionBatch.id == Alert.ingestion_batch_id,
    )
    source = and_(
        DataSource.organization_id == organization_id,
        DataSource.id == IngestionBatch.data_source_id,
    )
    query = (
        select(Alert.id, Building.campus_id, DataSource.source_type)
        .join(Building, building)
        .outerjoin(IngestionBatch, batch)
        .outerjoin(DataSource, source)
        .where(Alert.organization_id == organization_id, Alert.id.in_(alerts))
    )
    return {row.id: row for row in session.execute(query)}
