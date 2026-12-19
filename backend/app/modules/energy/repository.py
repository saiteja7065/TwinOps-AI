"""Where the stored data came from."""

from collections.abc import Sequence
from typing import NamedTuple
from uuid import UUID

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.models import DataSource, IngestionBatch


class BatchRecord(NamedTuple):
    """How one load of data identifies itself."""

    generator_version: str | None
    seed: int | None
    content_sha256: str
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
            IngestionBatch.generator_version,
            IngestionBatch.seed,
            IngestionBatch.content_sha256,
            IngestionBatch.status,
            DataSource.source_type,
        )
        .join(DataSource, and_(*source))
        .where(IngestionBatch.organization_id == organization_id)
    )
    return [BatchRecord(*row) for row in session.execute(query)]
