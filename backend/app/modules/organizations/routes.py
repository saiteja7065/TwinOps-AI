from typing import Annotated

from fastapi import APIRouter, Depends

from app.config import API_PREFIX
from app.modules.organizations import service
from app.modules.organizations.schemas import ContextResponse
from app.pagination import no_query
from app.security import Identity, Requires, TenantSession

router = APIRouter(prefix=API_PREFIX, tags=["context"])


@router.get("/context", dependencies=[Depends(no_query)])
def get_context(
    identity: Annotated[Identity, Depends(Requires("context:read"))], session: TenantSession
) -> ContextResponse:
    """Who the server acts for, what that identity may read, and the fixed time its reports end."""
    return service.get_context(session, identity)
