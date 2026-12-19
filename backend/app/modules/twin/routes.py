from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends

from app.config import API_PREFIX
from app.modules.twin import service
from app.modules.twin.schemas import DigitalTwinResponse
from app.pagination import no_query
from app.security import Identity, Requires, TenantSession

router = APIRouter(prefix=API_PREFIX, tags=["digital twin"])


@router.get("/campuses/{campus_id}/digital-twin", dependencies=[Depends(no_query)])
def get_digital_twin(
    identity: Annotated[Identity, Depends(Requires("digital_twin:read"))],
    session: TenantSession,
    campus_id: UUID,
) -> DigitalTwinResponse:
    """Illustrative shapes for one campus, and the buildings that have none."""
    return service.get_digital_twin(session, identity.organization_id, campus_id)
