"""Who is asking, what they may read, and a database session limited to their organization.

This is a local development identity, not authentication. It comes only from the server's own
settings. Nothing in a request can choose or change the organization.
"""

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Capability, Settings
from app.errors import ApiError
from app.modules.organizations.models import Organization


@dataclass(frozen=True)
class Identity:
    principal: str
    organization_id: UUID
    capabilities: frozenset[Capability]


def local_identity(settings: Settings) -> Identity:
    if settings.local_principal is None or settings.local_organization_id is None:
        raise ApiError(401, "IDENTITY_REQUIRED", "No identity is configured")
    return Identity(
        settings.local_principal, settings.local_organization_id, settings.local_capabilities
    )


class Requires:
    """A dependency that returns who is asking, or refuses them if they lack the capability."""

    def __init__(self, capability: Capability) -> None:
        self.capability = capability

    def __call__(self, request: Request) -> Identity:
        identity = local_identity(request.app.state.settings)
        if self.capability not in identity.capabilities:
            raise ApiError(403, "CAPABILITY_REQUIRED", "This identity may not read this resource")
        return identity


def tenant_session(request: Request) -> Iterator[Session]:
    state = request.app.state
    organization_id = local_identity(state.settings).organization_id
    with state.database.tenant_transaction(organization_id) as session:
        known = select(Organization.id).where(Organization.id == organization_id)
        if session.scalar(known) is None:
            raise ApiError(401, "IDENTITY_INVALID", "The configured identity is not valid")
        yield session


# "function" scope ends the transaction before the response is sent, not after.
TenantSession = Annotated[Session, Depends(tenant_session, scope="function")]
