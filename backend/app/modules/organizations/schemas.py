from typing import Literal
from uuid import UUID

from app.config import Capability
from app.schemas import ResponseModel, SnapshotMeta


class Organization(ResponseModel):
    id: UUID
    name: str
    slug: str
    status: Literal["active", "archived"]


class LocalIdentity(ResponseModel):
    principal: str
    kind: Literal["local_development"] = "local_development"


class Context(ResponseModel):
    identity: LocalIdentity
    organization: Organization
    capabilities: list[Capability]


class ContextResponse(ResponseModel):
    data: Context
    meta: SnapshotMeta
