"""Bounded, stable pages. Unknown query parameters are refused instead of ignored."""

from collections.abc import Sequence
from typing import Annotated, Any, TypeVar

from fastapi import Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import Select, func, select
from sqlalchemy.orm import InstrumentedAttribute, Session
from sqlalchemy.sql.elements import ColumnElement

from app.schemas import Pagination

T = TypeVar("T")


class NoQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Page(NoQuery):
    limit: int = Field(default=25, ge=1, le=100)
    offset: int = Field(default=0, ge=0, le=10_000)


PageQuery = Annotated[Page, Query()]


def no_query(_: Annotated[NoQuery, Query()]) -> None:
    """For endpoints that take no query parameters."""


def fetch_page(
    session: Session,
    query: Select[tuple[T]],
    order: Sequence[InstrumentedAttribute[Any] | ColumnElement[Any]],
    page: Page,
) -> tuple[Sequence[T], Pagination]:
    """The order has to end with a unique column, or rows could move between pages."""
    total = session.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = session.scalars(query.order_by(*order).limit(page.limit).offset(page.offset)).all()
    return rows, Pagination(limit=page.limit, offset=page.offset, returned=len(rows), total=total)
