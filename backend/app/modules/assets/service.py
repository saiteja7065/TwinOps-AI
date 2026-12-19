from uuid import UUID

from sqlalchemy.orm import Session

from app.errors import not_found
from app.models import Building, Campus
from app.modules.assets import repository, schemas
from app.modules.energy.repository import source_types
from app.pagination import Page
from app.schemas import DomainMeta, PageMeta, Pagination


def require_campus(session: Session, organization_id: UUID, campus_id: UUID) -> Campus:
    if campus := repository.find_campus(session, organization_id, campus_id):
        return campus
    raise not_found()


def require_building(session: Session, organization_id: UUID, building_id: UUID) -> Building:
    if building := repository.find_building(session, organization_id, building_id):
        return building
    raise not_found()


def item_meta(session: Session, organization_id: UUID) -> DomainMeta:
    return DomainMeta(source=source_types(session, organization_id))


def page_meta(session: Session, organization_id: UUID, pagination: Pagination) -> PageMeta:
    return PageMeta(source=source_types(session, organization_id), pagination=pagination)


def get_campus(session: Session, organization_id: UUID, campus_id: UUID) -> schemas.CampusResponse:
    campus = require_campus(session, organization_id, campus_id)
    return schemas.CampusResponse(data=campus, meta=item_meta(session, organization_id))


def get_building(
    session: Session, organization_id: UUID, building_id: UUID
) -> schemas.BuildingResponse:
    building = require_building(session, organization_id, building_id)
    return schemas.BuildingResponse(data=building, meta=item_meta(session, organization_id))


def list_campuses(
    session: Session, organization_id: UUID, page: Page
) -> schemas.CampusListResponse:
    rows, pagination = repository.list_campuses(session, organization_id, page)
    return schemas.CampusListResponse(
        data=rows, meta=page_meta(session, organization_id, pagination)
    )


def list_buildings(
    session: Session, organization_id: UUID, campus_id: UUID, page: Page
) -> schemas.BuildingListResponse:
    require_campus(session, organization_id, campus_id)
    rows, pagination = repository.list_buildings(session, organization_id, campus_id, page)
    return schemas.BuildingListResponse(
        data=rows, meta=page_meta(session, organization_id, pagination)
    )


def list_meters(
    session: Session, organization_id: UUID, building_id: UUID, page: Page
) -> schemas.MeterListResponse:
    require_building(session, organization_id, building_id)
    rows, pagination = repository.list_meters(session, organization_id, building_id, page)
    return schemas.MeterListResponse(
        data=rows, meta=page_meta(session, organization_id, pagination)
    )
