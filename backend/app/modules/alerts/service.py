from collections.abc import Sequence
from datetime import datetime, timedelta
from uuid import UUID

from fastapi.exceptions import RequestValidationError
from sqlalchemy.orm import Session

from app import models
from app.errors import not_found
from app.modules.alerts import repository, schemas
from app.modules.assets.service import item_meta, require_building, require_campus
from app.modules.energy.reference import require_snapshot
from app.modules.energy.repository import source_types

DEFAULT_RANGE = timedelta(days=30)
MAX_RANGE = timedelta(days=90)


def described(
    session: Session, organization_id: UUID, alerts: Sequence[models.Alert]
) -> list[schemas.Alert]:
    """Adds what an alert row does not hold itself: its campus and where it came from."""
    origins = repository.origins(session, organization_id, [alert.id for alert in alerts])
    return [
        schemas.Alert(
            id=alert.id,
            campus_id=origins[alert.id].campus_id,
            building_id=alert.building_id,
            meter_id=alert.meter_id,
            type=alert.type,
            severity=alert.severity,
            status=alert.status,
            title=alert.title,
            description=alert.description,
            occurred_at=alert.occurred_at,
            resolved_at=alert.resolved_at,
            source_type=origins[alert.id].source_type,
        )
        for alert in alerts
    ]


def search_range(
    session: Session, organization_id: UUID, query: schemas.AlertQuery
) -> tuple[datetime, datetime]:
    """The snapshot is only needed, and only read, when the request names no end."""
    end = query.end or require_snapshot(session, organization_id)
    start = query.start or end - DEFAULT_RANGE
    if start >= end:
        raise RequestValidationError([{"loc": ("query", "start"), "type": "range_empty"}])
    if end - start > MAX_RANGE:
        raise RequestValidationError([{"loc": ("query", "start"), "type": "range_too_long"}])
    return start, end


def list_alerts(
    session: Session, organization_id: UUID, query: schemas.AlertQuery
) -> schemas.AlertListResponse:
    start, end = search_range(session, organization_id, query)
    if query.campus_id:
        require_campus(session, organization_id, query.campus_id)
    if query.building_id:
        building = require_building(session, organization_id, query.building_id)
        if query.campus_id and building.campus_id != query.campus_id:
            raise not_found()
    rows, pagination = repository.list_alerts(session, organization_id, query, start, end)
    return schemas.AlertListResponse(
        data=described(session, organization_id, rows),
        meta=schemas.AlertListMeta(
            source=source_types(session, organization_id),
            pagination=pagination,
            start=start,
            end=end,
        ),
    )


def get_alert(session: Session, organization_id: UUID, alert_id: UUID) -> schemas.AlertResponse:
    alert = repository.find_alert(session, organization_id, alert_id)
    if not alert:
        raise not_found()
    (shown,) = described(session, organization_id, [alert])
    return schemas.AlertResponse(data=shown, meta=item_meta(session, organization_id))
