from sqlalchemy.orm import Session

from app.modules.energy.reference import reporting_snapshot
from app.modules.energy.repository import source_types
from app.modules.organizations import repository, schemas
from app.schemas import SnapshotMeta
from app.security import Identity


def get_context(session: Session, identity: Identity) -> schemas.ContextResponse:
    organization = repository.get_organization(session, identity.organization_id)
    return schemas.ContextResponse(
        data=schemas.Context(
            identity=schemas.LocalIdentity(principal=identity.principal),
            organization=schemas.Organization.model_validate(organization),
            capabilities=sorted(identity.capabilities),
        ),
        meta=SnapshotMeta(
            source=source_types(session, organization.id),
            snapshot_at=reporting_snapshot(session, organization.id),
        ),
    )
