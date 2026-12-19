"""Combines the site plan file with the buildings that are really on the campus."""

import logging
from uuid import UUID

from sqlalchemy.orm import Session

from app.modules.assets.repository import match_buildings
from app.modules.assets.service import item_meta, require_campus
from app.modules.twin.geometry import load_site_plans
from app.modules.twin.schemas import DigitalTwin, DigitalTwinResponse, Site

logger = logging.getLogger("app.twin")

MAX_LISTED = 100


def get_digital_twin(
    session: Session, organization_id: UUID, campus_id: UUID
) -> DigitalTwinResponse:
    """The database decides which buildings exist. The file only knows what they look like.

    A drawing without a building on this campus is left out and logged. A building without a
    drawing is listed, so that a client can show it some other way.
    """
    require_campus(session, organization_id, campus_id)
    plans = load_site_plans()
    plan = next((plan for plan in plans.campuses if plan.campus_id == campus_id), None)
    components = plan.components if plan else ()
    drawn, undrawn, total = match_buildings(
        session, organization_id, campus_id, [part.building_id for part in components], MAX_LISTED
    )
    if len(drawn) != len(components):
        logger.warning("drawing without a building", extra={"code": "GEOMETRY_MISMATCH"})
    twin = DigitalTwin(
        campus_id=campus_id,
        geometry_version=plans.geometry_version,
        coordinates=plans.coordinates,
        site=Site.model_validate(plan) if plan else None,
        components=tuple(part for part in components if part.building_id in drawn),
        building_count=total,
        buildings_without_geometry_count=total - len(drawn),
        buildings_without_geometry=undrawn,
    )
    return DigitalTwinResponse(data=twin, meta=item_meta(session, organization_id))
