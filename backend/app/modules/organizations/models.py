from sqlalchemy import CheckConstraint, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.orm import Base, CreatedAt, Id, not_blank, one_of, supported_times


class Organization(Base):
    """A tenant. Its own id plays the part organization_id plays in every other table."""

    __tablename__ = "organizations"
    __table_args__ = (
        UniqueConstraint("slug", name="uq_organizations_slug"),
        CheckConstraint(not_blank("name"), "name"),
        CheckConstraint("slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$'", "slug"),
        CheckConstraint(one_of("status", "active", "archived"), "status"),
        supported_times("created_at", "updated_at"),
    )

    id: Mapped[Id]
    name: Mapped[str] = mapped_column(String(200))
    slug: Mapped[str] = mapped_column(String(63))
    status: Mapped[str] = mapped_column(String(20), server_default="active")
    created_at: Mapped[CreatedAt]
    updated_at: Mapped[CreatedAt]
