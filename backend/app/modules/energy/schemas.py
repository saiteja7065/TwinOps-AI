from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field

from app.modules.alerts.schemas import Severity
from app.modules.alerts.schemas import Status as AlertStatus
from app.modules.energy.calculations import ChangeReason, DataReason, ShareReason
from app.modules.energy.windows import Granularity, Period
from app.pagination import NoQuery
from app.schemas import ResponseModel, SnapshotMeta, SourceType

AlertReason = Literal["capability_required", "resolved_after_snapshot", "status_history_not_stored"]


class OverviewQuery(NoQuery):
    period: Period = Field(
        default="24h",
        description="Last 24 completed hours, or last 7 or 30 completed local days",
    )
    building_id: UUID | None = Field(
        default=None, description="One building of this campus instead of all of them"
    )


class Scope(ResponseModel):
    organization_id: UUID
    campus_id: UUID
    campus_name: str
    timezone: str
    building_id: UUID | None = Field(description="Null for the whole campus")


class Interval(ResponseModel):
    """From start up to, but not including, end."""

    start: datetime
    end: datetime
    local_start: str = Field(description="The same instant as start, on the campus clock")
    local_end: str = Field(description="The same instant as end, on the campus clock")
    duration_hours: int = Field(description="Elapsed hours. A local day can have 23 or 25")


class ReportingWindow(Interval):
    granularity: Granularity
    intervals: int


class Quality(ResponseModel):
    """Expected counts calendar hours times streams, so it does not depend on stored rows."""

    expected: int
    observed: int = Field(description="Rows that exist, whatever their quality")
    valid: int = Field(description="The only readings used in a calculation")
    absent: int = Field(description="Expected, but there is no row")
    missing: int = Field(description="A row says that the value is missing")
    suspect: int
    invalid: int
    coverage: float | None = Field(description="valid / expected. Null if nothing is expected")


class Result(ResponseModel):
    complete: bool = Field(description="False if any of it is missing. Then reasons says why")
    reasons: list[DataReason]
    quality: Quality


class Amount(Result):
    value: float | None = Field(description="Sum of valid readings. Null if there are none")


class DemandAmount(Amount):
    interval: Interval


class PeakAmount(Result):
    value: float | None = Field(description="Highest hour in which every stream was valid")
    interval_start: datetime | None = Field(description="When that hour began")
    lower_bound: float | None = Field(
        description="Most demand seen in any hour, also incomplete ones. The peak is not below it"
    )
    complete_hours: int
    expected_hours: int


class CostAmount(Result):
    value: str | None = Field(description="Exact decimal. Covers the priced readings only")
    currency: str | None
    priced: int = Field(description="Valid readings with a tariff")
    tariff_coverage: float | None = Field(description="priced / valid readings")


class Change(ResponseModel):
    """Current minus previous. Given only when both are complete and equally long."""

    comparable: bool
    absolute: float | None
    percent: float | None = Field(description="Null if not comparable or if previous is zero")
    reasons: list[ChangeReason]


class CostChange(ResponseModel):
    comparable: bool
    absolute: str | None = Field(description="Exact decimal, in the currency of both costs")
    percent: float | None
    reasons: list[ChangeReason]


class EnergyMetric(ResponseModel):
    unit: Literal["kWh"] = "kWh"
    current: Amount
    previous: Amount
    change: Change


class DemandMetric(ResponseModel):
    """Average demand in the last completed hour before the snapshot, whatever the period."""

    unit: Literal["kW"] = "kW"
    current: DemandAmount
    previous: DemandAmount = Field(description="The same hour one period earlier")
    change: Change


class PeakMetric(ResponseModel):
    """Highest hourly average of all buildings added together, not the sum of their peaks."""

    unit: Literal["kW"] = "kW"
    current: PeakAmount
    previous: PeakAmount
    change: Change


class CostMetric(ResponseModel):
    current: CostAmount
    previous: CostAmount
    change: CostChange


class SeriesPoint(ResponseModel):
    interval_id: str = Field(description="Stable. Alert markers refer to it")
    start: datetime
    end: datetime
    local_start: str
    energy_kwh: float | None = Field(description="Null if no reading was valid. Never zero then")
    complete: bool
    quality: Quality


class Series(ResponseModel):
    """Every expected interval, also those without readings. Both lists are equally long."""

    current: list[SeriesPoint]
    previous: list[SeriesPoint]


class BuildingUsage(ResponseModel):
    building_id: UUID
    code: str
    name: str
    asset_status: Literal["active", "archived"]
    energy: Amount
    demand: Amount = Field(description="Last completed hour before the snapshot")
    share_percent: float | None = Field(description="Of the energy in scope. Not rounded")
    share_reason: ShareReason | None = Field(description="Why there is no share")
    open_alerts: int | None
    status: Literal["normal", "attention", "unknown"] = Field(
        description="Attention: has open alerts. Unknown: no valid energy, or alerts not known"
    )


class MarkedAlert(ResponseModel):
    id: UUID
    building_id: UUID
    severity: Severity
    status: AlertStatus
    title: str
    occurred_at: datetime


class AlertMarker(ResponseModel):
    interval_id: str
    total: int
    open: int | None
    alerts: list[MarkedAlert] = Field(description="Newest first")


class AlertChange(ResponseModel):
    absolute: int | None
    percent: float | None
    reasons: list[ChangeReason]


class AlertOverview(ResponseModel):
    """Alerts that occurred in the period. Null with a reason if they may not or cannot be told."""

    current_total: int | None
    current_open: int | None = Field(description="Of current_total, those open at the snapshot")
    previous_total: int | None
    previous_open: int | None = Field(description="Always null: past statuses are not stored")
    change: AlertChange | None = Field(description="Of the totals")
    reasons: list[AlertReason]
    markers: list[AlertMarker] | None = Field(description="Intervals with alerts, oldest first")
    markers_truncated: bool = Field(description="True if only the newest 100 alerts are listed")


class TariffPeriod(ResponseModel):
    effective_from: datetime
    effective_to: datetime | None = Field(description="Null if it has no planned end")
    currency: str
    rate_per_kwh: str = Field(description="Exact decimal")


class Tariffs(ResponseModel):
    periods: list[TariffPeriod] = Field(description="Valid in either window, newest first")
    truncated: bool = Field(description="True if there are more than the 100 listed")


class Provenance(ResponseModel):
    """Where the readings of both windows came from."""

    source_type: SourceType
    generator_version: str | None
    seed: int | None
    readings: int


class EnergyOverview(ResponseModel):
    scope: Scope
    period: Period
    current_window: ReportingWindow
    previous_window: ReportingWindow
    energy: EnergyMetric
    current_demand: DemandMetric
    peak_demand: PeakMetric
    cost: CostMetric
    series: Series
    buildings: list[BuildingUsage]
    alerts: AlertOverview
    tariffs: Tariffs
    provenance: list[Provenance]


class EnergyOverviewResponse(ResponseModel):
    data: EnergyOverview
    meta: SnapshotMeta
