import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.orm import (
    Base,
    CreatedAt,
    Id,
    not_blank,
    one_of,
    supported_times,
    tenant_key,
    tenant_reference,
)


class Alert(Base):
    __tablename__ = "alerts"
    __table_args__ = (
        tenant_key("alerts"),
        tenant_reference("building_id", to="buildings"),
        # Not checked when meter_id is null, which is why the building key above also exists.
        tenant_reference("building_id", "meter_id", to="meters", target=("building_id", "id")),
        tenant_reference("ingestion_batch_id", to="ingestion_batches"),
        Index("ix_alerts_recent", "organization_id", text("occurred_at DESC"), text("id DESC")),
        Index(
            "ix_alerts_building_recent",
            "organization_id",
            "building_id",
            text("occurred_at DESC"),
            text("id DESC"),
        ),
        # These two let PostgreSQL check quickly whether a meter or batch is still in use.
        Index("ix_alerts_meter", "organization_id", "building_id", "meter_id"),
        Index("ix_alerts_batch", "organization_id", "ingestion_batch_id"),
        CheckConstraint(not_blank("type"), "type"),
        CheckConstraint(one_of("severity", "low", "medium", "high"), "severity"),
        CheckConstraint(one_of("status", "open", "acknowledged", "resolved"), "status"),
        CheckConstraint(not_blank("title"), "title"),
        CheckConstraint("isfinite(occurred_at)", "occurred_at"),
        CheckConstraint("(status = 'resolved') = (resolved_at IS NOT NULL)", "resolution"),
        CheckConstraint("resolved_at >= occurred_at AND isfinite(resolved_at)", "chronology"),
        supported_times("occurred_at", "resolved_at", "created_at"),
    )

    id: Mapped[Id]
    organization_id: Mapped[uuid.UUID]
    building_id: Mapped[uuid.UUID]
    meter_id: Mapped[uuid.UUID | None]
    type: Mapped[str] = mapped_column(String(50))
    severity: Mapped[str] = mapped_column(String(10))
    status: Mapped[str] = mapped_column(String(20), server_default="open")
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(String(4000))
    occurred_at: Mapped[datetime]
    resolved_at: Mapped[datetime | None]
    ingestion_batch_id: Mapped[uuid.UUID | None]
    created_at: Mapped[CreatedAt]
