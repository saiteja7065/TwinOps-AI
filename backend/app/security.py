"""Who is asking, and a database session limited to their organization.

This is a local development identity, not authentication. It comes only from the server's own
settings. Nothing in a request can choose or change the organization.
"""

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.config import Settings
from app.errors import ApiError


@dataclass(frozen=True)
class Identity:
    principal: str
    organization_id: UUID


def local_identity(settings: Settings) -> Identity:
    if settings.local_principal is None or settings.local_organization_id is None:
        raise ApiError(401, "IDENTITY_REQUIRED", "No identity is configured")
    return Identity(settings.local_principal, settings.local_organization_id)


def tenant_session(request: Request) -> Iterator[Session]:
    state = request.app.state
    identity = local_identity(state.settings)
    with state.database.tenant_transaction(identity.organization_id) as session:
        yield session


# "function" scope ends the transaction before the response is sent, not after.
TenantSession = Annotated[Session, Depends(tenant_session, scope="function")]
