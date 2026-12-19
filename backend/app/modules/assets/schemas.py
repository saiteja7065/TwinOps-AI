from typing import Literal
from uuid import UUID

from pydantic import Field

from app.schemas import DomainEnvelope, PageEnvelope, ResponseModel

Status = Literal["active", "archived"]


class Campus(ResponseModel):
    id: UUID
    code: str
    name: str
    timezone: str = Field(description="IANA name. Local days and hours follow this clock")
    status: Status


class Building(ResponseModel):
    id: UUID
    campus_id: UUID
    code: str
    name: str
    building_type: str
    area_m2: float | None = Field(description="Floor area in square metres. Null if unknown")
    floor_count: int | None = Field(description="Null if unknown")
    status: Status


class Meter(ResponseModel):
    """One measurement stream. Energy and demand from one device are two meters."""

    id: UUID
    building_id: UUID
    external_key: str
    name: str
    resource: Literal["electricity"]
    measurement_kind: Literal["interval_energy", "average_demand"]
    unit: Literal["kWh", "kW"]
    interval_seconds: int
    aggregation_role: Literal["total", "submeter"]
    status: Status


class CampusResponse(DomainEnvelope[Campus]):
    pass


class CampusListResponse(PageEnvelope[Campus]):
    pass


class BuildingResponse(DomainEnvelope[Building]):
    pass


class BuildingListResponse(PageEnvelope[Building]):
    pass


class MeterListResponse(PageEnvelope[Meter]):
    pass
