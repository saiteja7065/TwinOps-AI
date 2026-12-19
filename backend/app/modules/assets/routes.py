from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends

from app.config import API_PREFIX
from app.modules.assets import schemas, service
from app.pagination import PageQuery, no_query
from app.security import Identity, Requires, TenantSession

router = APIRouter(prefix=API_PREFIX, tags=["assets"])

# Declared before the session, so a refused request never reaches the database.
CampusReader = Annotated[Identity, Depends(Requires("campuses:read"))]
BuildingReader = Annotated[Identity, Depends(Requires("buildings:read"))]
MeterReader = Annotated[Identity, Depends(Requires("meters:read"))]


@router.get("/campuses")
def list_campuses(
    identity: CampusReader, session: TenantSession, page: PageQuery
) -> schemas.CampusListResponse:
    """The organization's campuses, by code."""
    return service.list_campuses(session, identity.organization_id, page)


@router.get("/campuses/{campus_id}", dependencies=[Depends(no_query)])
def get_campus(
    identity: CampusReader, session: TenantSession, campus_id: UUID
) -> schemas.CampusResponse:
    """One campus and its timezone."""
    return service.get_campus(session, identity.organization_id, campus_id)


@router.get("/campuses/{campus_id}/buildings")
def list_buildings(
    identity: BuildingReader, session: TenantSession, campus_id: UUID, page: PageQuery
) -> schemas.BuildingListResponse:
    """The buildings on one campus, by code."""
    return service.list_buildings(session, identity.organization_id, campus_id, page)


@router.get("/buildings/{building_id}", dependencies=[Depends(no_query)])
def get_building(
    identity: BuildingReader, session: TenantSession, building_id: UUID
) -> schemas.BuildingResponse:
    """One building."""
    return service.get_building(session, identity.organization_id, building_id)


@router.get("/buildings/{building_id}/meters")
def list_meters(
    identity: MeterReader, session: TenantSession, building_id: UUID, page: PageQuery
) -> schemas.MeterListResponse:
    """What is measured in one building, by external key. It contains no readings."""
    return service.list_meters(session, identity.organization_id, building_id, page)
