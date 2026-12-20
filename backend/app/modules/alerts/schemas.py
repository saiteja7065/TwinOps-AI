import re
from datetime import UTC, datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import AfterValidator, AwareDatetime, BeforeValidator, Field

from app.pagination import Page
from app.schemas import DomainEnvelope, PageMeta, ResponseModel, SourceType

Severity = Literal["low", "medium", "high"]
Status = Literal["open", "acknowledged", "resolved"]


def iso_text(value: Any) -> Any:
    """Pydantic would also read a plain number as seconds since 1970."""
    if isinstance(value, str) and not re.match(r"\d{4}-\d{2}-\d{2}[Tt ]", value):
        raise ValueError("use ISO 8601 with a timezone")
    return value


def utc_in_range(value: datetime) -> datetime:
    """Stays far from the limits of datetime, where adding a range or timezone would fail."""
    if not 2000 <= value.year < 2100:
        raise ValueError("the year must be from 2000 to 2099")
    return value.astimezone(UTC)


Instant = Annotated[AwareDatetime, BeforeValidator(iso_text), AfterValidator(utc_in_range)]


class AlertQuery(Page):
    campus_id: UUID | None = None
    building_id: UUID | None = None
    status: Status | None = None
    severity: Severity | None = None
    start: Instant | None = Field(
        default=None, description="Included. 30 days before end if left out"
    )
    end: Instant | None = Field(
        default=None,
        description="Excluded. The reporting snapshot if left out. At most 90 days after start",
    )


class Alert(ResponseModel):
    id: UUID
    campus_id: UUID
    building_id: UUID
    meter_id: UUID | None = Field(description="Null if it is not about one measurement stream")
    type: str
    severity: Severity
    status: Status = Field(description="As stored now. Earlier statuses are not kept")
    title: str
    description: str = Field(
        description="Text of the alert. A number in it is not a measurement of this system"
    )
    occurred_at: datetime
    resolved_at: datetime | None
    source_type: SourceType | None = Field(description="Where it came from. Null if not recorded")


class AlertResponse(DomainEnvelope[Alert]):
    pass


class AlertListMeta(PageMeta):
    start: datetime = Field(description="Start of the range that was searched, included")
    end: datetime = Field(description="End of the range that was searched, excluded")


class AlertListResponse(ResponseModel):
    data: list[Alert]
    meta: AlertListMeta
