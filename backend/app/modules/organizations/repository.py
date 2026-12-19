from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Organization


def get_organization(session: Session, organization_id: UUID) -> Organization:
    """The tenant session has already confirmed that it exists."""
    return session.scalars(select(Organization).where(Organization.id == organization_id)).one()
