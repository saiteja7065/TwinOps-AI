"""The illustrative site plans. The backend owns this file; it is not a database table."""

import uuid
from functools import cache
from pathlib import Path
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

MANIFEST = Path(__file__).with_name("site_plans.json")

Length = Annotated[float, Field(gt=0, le=1000, allow_inf_nan=False)]
Offset = Annotated[float, Field(ge=0, le=1000, allow_inf_nan=False)]


class Strict(BaseModel):
    model_config = ConfigDict(
        extra="forbid", frozen=True, json_schema_serialization_defaults_required=True
    )


class Area(Strict):
    """A rectangle, placed by its north-west corner."""

    x: Offset
    y: Offset
    width: Length
    depth: Length


class Volume(Area):
    """A box. Heights count storeys, because no real height was ever measured."""

    base_storeys: Annotated[float, Field(ge=0, le=100, allow_inf_nan=False)] = 0
    storeys: Annotated[float, Field(gt=0, le=100, allow_inf_nan=False)]


class Component(Strict):
    building_id: uuid.UUID
    volumes: tuple[Volume, ...] = Field(min_length=1)


class SitePlan(Strict):
    campus_id: uuid.UUID
    width: Length
    depth: Length
    paths: tuple[Area, ...]
    components: tuple[Component, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def everything_fits(self) -> Self:
        volumes = (volume for component in self.components for volume in component.volumes)
        for area in (*self.paths, *volumes):
            if area.x + area.width > self.width or area.y + area.depth > self.depth:
                raise ValueError("an area reaches outside its site")
        return self


class SitePlans(Strict):
    geometry_version: str = Field(min_length=1, max_length=50)
    illustrative: Literal[True]
    unit: Literal["metre"]
    coordinates: str
    campuses: tuple[SitePlan, ...]

    @model_validator(mode="after")
    def each_asset_appears_once(self) -> Self:
        campuses = [plan.campus_id for plan in self.campuses]
        buildings = [part.building_id for plan in self.campuses for part in plan.components]
        if len(set(campuses)) != len(campuses) or len(set(buildings)) != len(buildings):
            raise ValueError("a campus or building appears twice")
        return self


@cache
def load_site_plans() -> SitePlans:
    return SitePlans.model_validate_json(MANIFEST.read_bytes())
