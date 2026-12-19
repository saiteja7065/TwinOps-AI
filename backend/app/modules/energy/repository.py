"""Where the stored data came from, and how recent it is."""

from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select, true
from sqlalchemy.orm import Session

from app.models import DataSource, EnergyReading, Meter


def source_types(session: Session, organization_id: UUID) -> Sequence[str]:
    query = select(DataSource.source_type).where(DataSource.organization_id == organization_id)
    return session.scalars(query.distinct().order_by(DataSource.source_type)).all()


def newest_interval_end(session: Session, organization_id: UUID) -> datetime | None:
    """Looks up the last interval of each meter in the index, instead of reading every row."""
    last = (
        select(EnergyReading.interval_end)
        .where(EnergyReading.organization_id == organization_id, EnergyReading.meter_id == Meter.id)
        .order_by(EnergyReading.interval_start.desc())
        .limit(1)
        .lateral()
    )
    query = select(func.max(last.c.interval_end)).select_from(Meter).join(last, true())
    return session.scalar(query.where(Meter.organization_id == organization_id))
