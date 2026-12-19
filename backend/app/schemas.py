"""The response envelopes and the error body shared by every endpoint."""

from datetime import datetime
from typing import Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field

from app.logs import request_id_var

T = TypeVar("T")

SourceType = Literal[
    "historical_observed",
    "replayed",
    "synthetic",
    "simulated",
    "imputed",
    "predicted",
    "physical_live",
]


class ResponseModel(BaseModel):
    """Reads its values from database rows. A field with a default is still always sent."""

    model_config = ConfigDict(
        from_attributes=True, json_schema_serialization_defaults_required=True
    )


class Meta(ResponseModel):
    request_id: str | None = Field(default_factory=request_id_var.get)
    schema_version: Literal["1.0"] = "1.0"


class Envelope(ResponseModel, Generic[T]):
    data: T
    meta: Meta = Field(default_factory=Meta)


class DomainMeta(Meta):
    source: list[SourceType] = Field(
        description="Every kind of data source recorded for the organization, in alphabetical order"
    )


class DomainEnvelope(ResponseModel, Generic[T]):
    data: T
    meta: DomainMeta


class SnapshotMeta(DomainMeta):
    snapshot_at: datetime | None = Field(
        description=(
            "Fixed end of the reporting period, in UTC, set by the organization's reference"
            " dataset. Missing, late or bad readings never move it. Null without such a dataset"
        )
    )


class Pagination(ResponseModel):
    limit: int
    offset: int
    returned: int = Field(description="Items on this page")
    total: int = Field(description="Items on all pages")


class PageMeta(DomainMeta):
    pagination: Pagination


class PageEnvelope(ResponseModel, Generic[T]):
    data: list[T]
    meta: PageMeta


class FieldError(BaseModel):
    field: str
    code: str


class Problem(BaseModel):
    """Every error. Fields that do not apply are left out."""

    type: str = "about:blank"
    title: str
    status: int
    detail: str
    code: str = Field(description="Stable, for programs to check")
    request_id: str | None
    instance: str | None = Field(
        default=None, description="The route, never the path that was sent"
    )
    errors: list[FieldError] | None = Field(default=None, description="At most 20")
