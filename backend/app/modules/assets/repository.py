"""Every query names the organization. Row-level security is a second barrier, not the only one."""

from collections.abc import Collection, Sequence
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Building, Campus, Meter
from app.pagination import Page, fetch_page
from app.schemas import Pagination


def find_campus(session: Session, organization_id: UUID, campus_id: UUID) -> Campus | None:
    own = Campus.organization_id == organization_id
    return session.scalar(select(Campus).where(own, Campus.id == campus_id))


def find_building(session: Session, organization_id: UUID, building_id: UUID) -> Building | None:
    own = Building.organization_id == organization_id
    return session.scalar(select(Building).where(own, Building.id == building_id))


def list_campuses(
    session: Session, organization_id: UUID, page: Page
) -> tuple[Sequence[Campus], Pagination]:
    query = select(Campus).where(Campus.organization_id == organization_id)
    return fetch_page(session, query, (Campus.code, Campus.id), page)


def list_buildings(
    session: Session, organization_id: UUID, campus_id: UUID, page: Page
) -> tuple[Sequence[Building], Pagination]:
    own = Building.organization_id == organization_id
    query = select(Building).where(own, Building.campus_id == campus_id)
    return fetch_page(session, query, (Building.code, Building.id), page)


def list_meters(
    session: Session, organization_id: UUID, building_id: UUID, page: Page
) -> tuple[Sequence[Meter], Pagination]:
    own = Meter.organization_id == organization_id
    query = select(Meter).where(own, Meter.building_id == building_id)
    return fetch_page(session, query, (Meter.external_key, Meter.id), page)


def match_buildings(
    session: Session, organization_id: UUID, campus_id: UUID, wanted: Collection[UUID], limit: int
) -> tuple[set[UUID], Sequence[UUID], int]:
    """Which wanted buildings are on this campus, the first of the others, and the campus total."""
    on_campus = (Building.organization_id == organization_id, Building.campus_id == campus_id)
    found = select(Building.id).where(*on_campus, Building.id.in_(wanted))
    others = select(Building.id).where(*on_campus, Building.id.not_in(wanted))
    total = select(func.count()).select_from(Building).where(*on_campus)
    return (
        set(session.scalars(found)),
        session.scalars(others.order_by(Building.code, Building.id).limit(limit)).all(),
        session.scalar(total) or 0,
    )
