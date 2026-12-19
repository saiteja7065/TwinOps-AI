from typing import Literal
from uuid import UUID

from pydantic import Field

from app.modules.twin.geometry import Area, Component
from app.schemas import DomainEnvelope, ResponseModel


class Site(ResponseModel):
    width: float
    depth: float
    paths: tuple[Area, ...]


class DigitalTwin(ResponseModel):
    """Invented shapes for drawing a campus. Nothing in them was surveyed."""

    campus_id: UUID
    geometry_version: str
    provenance: Literal["synthetic"] = "synthetic"
    illustrative: Literal[True] = True
    coordinates: str = Field(description="How to read x and y")
    unit: Literal["metre"] = "metre"
    height_unit: Literal["storey"] = "storey"
    site: Site | None = Field(description="Null if nobody has drawn this campus")
    components: tuple[Component, ...] = Field(description="The shapes of each drawn building")
    building_count: int = Field(description="All buildings on this campus, drawn or not")
    buildings_without_geometry_count: int
    buildings_without_geometry: list[UUID] = Field(
        description="By building code, at most 100. Page through the building list for the rest"
    )


class DigitalTwinResponse(DomainEnvelope[DigitalTwin]):
    pass
