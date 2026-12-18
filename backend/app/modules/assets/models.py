import uuid
from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Index, Numeric, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from app.orm import (
    Base,
    CreatedAt,
    Id,
    finite,
    not_blank,
    one_of,
    supported_times,
    tenant_key,
    tenant_reference,
)


class Campus(Base):
    """A trigger checks timezone against PostgreSQL's own list of IANA zones."""

    __tablename__ = "campuses"
    __table_args__ = (
        tenant_key("campuses"),
        UniqueConstraint("organization_id", "code", name="uq_campuses_code"),
        CheckConstraint(not_blank("name"), "name"),
        CheckConstraint(not_blank("code"), "code"),
        CheckConstraint(one_of("status", "active", "archived"), "status"),
        supported_times("created_at", "updated_at"),
    )

    id: Mapped[Id]
    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="RESTRICT")
    )
    name: Mapped[str] = mapped_column(String(200))
    code: Mapped[str] = mapped_column(String(50))
    timezone: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(20), server_default="active")
    created_at: Mapped[CreatedAt]
    updated_at: Mapped[CreatedAt]


class Building(Base):
    __tablename__ = "buildings"
    __table_args__ = (
        tenant_key("buildings"),
        tenant_reference("campus_id", to="campuses"),
        # Also the index for listing a campus's buildings in code order.
        UniqueConstraint("organization_id", "campus_id", "code", name="uq_buildings_code"),
        CheckConstraint(not_blank("name"), "name"),
        CheckConstraint(not_blank("code"), "code"),
        CheckConstraint(not_blank("building_type"), "building_type"),
        CheckConstraint(f"area_m2 > 0 AND {finite('area_m2')}", "area_m2"),
        CheckConstraint("floor_count > 0", "floor_count"),
        CheckConstraint(one_of("status", "active", "archived"), "status"),
        supported_times("created_at", "updated_at"),
    )

    id: Mapped[Id]
    organization_id: Mapped[uuid.UUID]
    campus_id: Mapped[uuid.UUID]
    name: Mapped[str] = mapped_column(String(200))
    code: Mapped[str] = mapped_column(String(50))
    building_type: Mapped[str] = mapped_column(String(50))
    area_m2: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    floor_count: Mapped[int | None]
    status: Mapped[str] = mapped_column(String(20), server_default="active")
    created_at: Mapped[CreatedAt]
    updated_at: Mapped[CreatedAt]


class Meter(Base):
    """One measurement stream. Energy and demand from one device are two rows."""

    __tablename__ = "meters"
    __table_args__ = (
        tenant_key("meters"),
        tenant_reference("building_id", to="buildings"),
        # Alerts point here, which is how a meter is proven to be in the alert's building.
        UniqueConstraint("organization_id", "building_id", "id", name="uq_meters_building"),
        UniqueConstraint("organization_id", "external_key", name="uq_meters_external_key"),
        # Two totals for one building would be added together and double the result.
        Index(
            "uq_meters_one_total",
            "organization_id",
            "building_id",
            "resource",
            "measurement_kind",
            unique=True,
            postgresql_where=text("aggregation_role = 'total'"),
        ),
        CheckConstraint(not_blank("name"), "name"),
        CheckConstraint(not_blank("external_key"), "external_key"),
        CheckConstraint(one_of("resource", "electricity"), "resource"),
        CheckConstraint(
            "(measurement_kind = 'interval_energy' AND unit = 'kWh')"
            " OR (measurement_kind = 'average_demand' AND unit = 'kW')",
            "kind_unit",
        ),
        CheckConstraint("interval_seconds = 3600", "interval_seconds"),
        CheckConstraint(one_of("aggregation_role", "total", "submeter"), "aggregation_role"),
        CheckConstraint(one_of("status", "active", "archived"), "status"),
        supported_times("created_at", "updated_at"),
    )

    id: Mapped[Id]
    organization_id: Mapped[uuid.UUID]
    building_id: Mapped[uuid.UUID]
    name: Mapped[str] = mapped_column(String(200))
    external_key: Mapped[str] = mapped_column(String(100))
    resource: Mapped[str] = mapped_column(String(20))
    measurement_kind: Mapped[str] = mapped_column(String(20))
    unit: Mapped[str] = mapped_column(String(10))
    interval_seconds: Mapped[int]
    aggregation_role: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20), server_default="active")
    created_at: Mapped[CreatedAt]
    updated_at: Mapped[CreatedAt]
