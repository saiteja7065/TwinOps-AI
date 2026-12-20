from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.config import API_PREFIX
from app.modules.energy import schemas, service
from app.security import Identity, Requires, TenantSession

router = APIRouter(prefix=API_PREFIX, tags=["energy"])

# Declared before the session, so a refused request never reaches the database.
EnergyReader = Annotated[Identity, Depends(Requires("energy:read"))]


@router.get("/campuses/{campus_id}/energy/overview")
def get_energy_overview(
    identity: EnergyReader,
    session: TenantSession,
    campus_id: UUID,
    query: Annotated[schemas.OverviewQuery, Query()],
) -> schemas.EnergyOverviewResponse:
    """Energy, demand, cost and alerts of a campus or one building, against the period before."""
    return service.get_overview(session, identity, campus_id, query)
