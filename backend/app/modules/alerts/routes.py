from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.config import API_PREFIX
from app.modules.alerts import schemas, service
from app.pagination import no_query
from app.security import Identity, Requires, TenantSession

router = APIRouter(prefix=API_PREFIX, tags=["alerts"])

# Declared before the session, so a refused request never reaches the database.
AlertReader = Annotated[Identity, Depends(Requires("alerts:read"))]


@router.get("/alerts")
def list_alerts(
    identity: AlertReader,
    session: TenantSession,
    query: Annotated[schemas.AlertQuery, Query()],
) -> schemas.AlertListResponse:
    """Alerts of the whole organization, newest first."""
    return service.list_alerts(session, identity.organization_id, query)


@router.get("/alerts/{alert_id}", dependencies=[Depends(no_query)])
def get_alert(
    identity: AlertReader, session: TenantSession, alert_id: UUID
) -> schemas.AlertResponse:
    """One alert."""
    return service.get_alert(session, identity.organization_id, alert_id)
