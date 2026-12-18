import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CHAR,
    BigInteger,
    CheckConstraint,
    ForeignKey,
    Identity,
    Index,
    Numeric,
    PrimaryKeyConstraint,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import ExcludeConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.orm import (
    Base,
    CreatedAt,
    Id,
    exact_amount,
    not_blank,
    one_of,
    supported_times,
    tenant_key,
    tenant_reference,
)


class DataSource(Base):
    """Where data came from. Whether a reading can be trusted is its quality, not its source."""

    __tablename__ = "data_sources"
    __table_args__ = (
        tenant_key("data_sources"),
        CheckConstraint(not_blank("name"), "name"),
        CheckConstraint(
            one_of(
                "source_type",
                "historical_observed",
                "replayed",
                "synthetic",
                "simulated",
                "imputed",
                "predicted",
                "physical_live",
            ),
            "source_type",
        ),
        supported_times("created_at"),
    )

    id: Mapped[Id]
    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="RESTRICT")
    )
    name: Mapped[str] = mapped_column(String(200))
    source_type: Mapped[str] = mapped_column(String(30))
    reference: Mapped[str | None] = mapped_column(String(500))
    attribution: Mapped[str | None] = mapped_column(String(500))
    licence: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[CreatedAt]


class IngestionBatch(Base):
    """One load of data. A trigger requires a seed and generator version for synthetic data."""

    __tablename__ = "ingestion_batches"
    __table_args__ = (
        tenant_key("ingestion_batches"),
        tenant_reference("data_source_id", to="data_sources"),
        UniqueConstraint(
            "organization_id",
            "data_source_id",
            "generator_version",
            "seed",
            "content_sha256",
            name="uq_ingestion_batches_identity",
            postgresql_nulls_not_distinct=True,  # two unseeded loads of one file still collide
        ),
        CheckConstraint("content_sha256 ~ '^[0-9a-f]{64}$'", "content_sha256"),
        CheckConstraint("generator_version ~ '[A-Za-z0-9]'", "generator_version"),
        CheckConstraint("row_count >= 0", "row_count"),
        CheckConstraint(one_of("status", "running", "completed", "failed"), "status"),
        CheckConstraint("(status = 'running') = (completed_at IS NULL)", "completion"),
        CheckConstraint("isfinite(started_at)", "started_at"),
        CheckConstraint("completed_at >= started_at AND isfinite(completed_at)", "chronology"),
        supported_times("started_at", "completed_at"),
    )

    id: Mapped[Id]
    organization_id: Mapped[uuid.UUID]
    data_source_id: Mapped[uuid.UUID]
    generator_version: Mapped[str | None] = mapped_column(String(50))
    seed: Mapped[int | None] = mapped_column(BigInteger)
    content_sha256: Mapped[str] = mapped_column(CHAR(64))
    status: Mapped[str] = mapped_column(String(20))
    row_count: Mapped[int] = mapped_column(BigInteger)
    started_at: Mapped[datetime]
    completed_at: Mapped[datetime | None]


class EnergyReading(Base):
    """A measured interval [start, end). A trigger checks its length and alignment."""

    __tablename__ = "energy_readings"
    __table_args__ = (
        # Nothing refers to a reading, so one key serves as both primary and tenant key.
        PrimaryKeyConstraint("organization_id", "id"),
        tenant_reference("meter_id", to="meters"),
        tenant_reference("ingestion_batch_id", to="ingestion_batches"),
        # Also the index for reading one meter over a time range.
        UniqueConstraint(
            "organization_id", "meter_id", "interval_start", name="uq_energy_readings_start"
        ),
        ExcludeConstraint(
            ("organization_id", "="),
            ("meter_id", "="),
            (text("tstzrange(interval_start, interval_end)"), "&&"),
            name="ex_energy_readings_overlap",
            using="gist",
        ),
        Index("ix_energy_readings_batch", "organization_id", "ingestion_batch_id"),
        CheckConstraint(
            "interval_end > interval_start AND isfinite(interval_start) AND isfinite(interval_end)",
            "interval",
        ),
        CheckConstraint(exact_amount("value", digits=18, places=6), "value"),
        CheckConstraint(one_of("quality", "valid", "missing", "suspect", "invalid"), "quality"),
        CheckConstraint("quality <> 'valid' OR value IS NOT NULL", "valid_has_value"),
        CheckConstraint("quality <> 'missing' OR value IS NULL", "missing_has_no_value"),
        supported_times("interval_start", "interval_end", "ingested_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True))
    organization_id: Mapped[uuid.UUID]
    meter_id: Mapped[uuid.UUID]
    interval_start: Mapped[datetime]
    interval_end: Mapped[datetime]
    value: Mapped[Decimal | None] = mapped_column(Numeric)  # NUMERIC(18,6) by exact_amount
    quality: Mapped[str] = mapped_column(String(10))
    ingestion_batch_id: Mapped[uuid.UUID]
    ingested_at: Mapped[CreatedAt]


class Tariff(Base):
    """A flat price per kWh for [effective_from, effective_to). An open end means ongoing."""

    __tablename__ = "tariffs"
    __table_args__ = (
        tenant_key("tariffs"),
        tenant_reference("campus_id", to="campuses"),
        # Also the index for finding the tariff that applies at a given time.
        ExcludeConstraint(
            ("organization_id", "="),
            ("campus_id", "="),
            ("resource", "="),
            (text("tstzrange(effective_from, effective_to)"), "&&"),
            name="ex_tariffs_overlap",
            using="gist",
        ),
        CheckConstraint(one_of("resource", "electricity"), "resource"),
        CheckConstraint("currency ~ '^[A-Z]{3}$'", "currency"),
        CheckConstraint(exact_amount("rate", digits=12, places=6), "rate"),
        CheckConstraint("isfinite(effective_from)", "effective_from"),
        CheckConstraint(
            "effective_to > effective_from AND isfinite(effective_to)", "effective_range"
        ),
        supported_times("effective_from", "effective_to", "created_at"),
    )

    id: Mapped[Id]
    organization_id: Mapped[uuid.UUID]
    campus_id: Mapped[uuid.UUID]
    resource: Mapped[str] = mapped_column(String(20))
    currency: Mapped[str] = mapped_column(CHAR(3))
    rate: Mapped[Decimal] = mapped_column(Numeric)  # NUMERIC(12,6) by exact_amount
    effective_from: Mapped[datetime]
    effective_to: Mapped[datetime | None]
    created_at: Mapped[CreatedAt]
