"""Shared building blocks for the domain tables."""

import uuid
from datetime import datetime
from typing import Annotated

from sqlalchemy import DateTime, ForeignKeyConstraint, MetaData, UniqueConstraint, func, text
from sqlalchemy.orm import DeclarativeBase, mapped_column


class Base(DeclarativeBase):
    # Predictable names let error handling, tests and later migrations refer to a constraint.
    metadata = MetaData(
        naming_convention={
            "pk": "pk_%(table_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(referred_table_name)s",
        }
    )
    # Every datetime column is TIMESTAMPTZ: an exact instant, never a local clock reading.
    type_annotation_map = {datetime: DateTime(timezone=True)}  # noqa: RUF012


Id = Annotated[uuid.UUID, mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))]
CreatedAt = Annotated[datetime, mapped_column(server_default=func.now())]


def tenant_key(table: str) -> UniqueConstraint:
    """The target other tables point at, so that a reference always carries its tenant."""
    return UniqueConstraint("organization_id", "id", name=f"uq_{table}_tenant")


def tenant_reference(
    *columns: str, to: str, target: tuple[str, ...] = ("id",)
) -> ForeignKeyConstraint:
    """A foreign key that also compares organization_id. Parents in use cannot be deleted."""
    return ForeignKeyConstraint(
        ["organization_id", *columns],
        [f"{to}.organization_id", *(f"{to}.{column}" for column in target)],
        ondelete="RESTRICT",
    )


def not_blank(column: str) -> str:
    return f"btrim({column}) <> ''"


def one_of(column: str, *values: str) -> str:
    return f"{column} IN ({', '.join(repr(value) for value in values)})"


def finite(column: str) -> str:
    """PostgreSQL sorts NaN above infinity, so this rejects both."""
    return f"{column} < 'Infinity'::numeric"
