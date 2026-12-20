"""Puts the energy overview together: windows, then sums from SQL, then calculations."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.errors import not_found
from app.modules.alerts import repository as alert_repository
from app.modules.assets.service import require_building, require_campus
from app.modules.energy import calculations as calc
from app.modules.energy import repository, schemas
from app.modules.energy.reference import require_snapshot
from app.modules.energy.windows import (
    Bin,
    Period,
    Window,
    demand_hours,
    reporting_windows,
)
from app.schemas import SnapshotMeta
from app.security import Identity

MAX_TARIFFS = 100
MAX_MARKED_ALERTS = 100

Found = tuple[Decimal | None, calc.Counts]  # a sum, and the readings behind it


@dataclass(frozen=True)
class Kind:
    """The streams of one kind, energy or demand, and whether an active building has none."""

    meters: dict[UUID, UUID]  # stream -> building
    unmetered: bool


@dataclass(frozen=True)
class Report:
    """What every part of one overview needs to know."""

    session: Session
    organization_id: UUID
    campus_id: UUID
    zone: ZoneInfo
    snapshot: datetime
    period: Period
    buildings: Sequence[repository.BuildingStreams]
    current: Window
    previous: Window
    energy: Kind
    demand: Kind

    @property
    def bins(self) -> tuple[Bin, ...]:
        return self.previous.bins + self.current.bins

    @property
    def edges(self) -> list[datetime]:
        return [part.start for part in self.bins] + [self.current.end]

    @property
    def half(self) -> int:
        """Where the current window begins in `bins`."""
        return len(self.previous.bins)

    @property
    def same_duration(self) -> bool:
        return self.current.hours == self.previous.hours

    @property
    def readings(self) -> repository.Readings:
        borders = (self.previous.start, self.current.start, self.current.end)
        return repository.Readings(self.session, self.organization_id, *borders)


def streams_of(buildings: Sequence[repository.BuildingStreams]) -> tuple[Kind, Kind]:
    active = [building for building in buildings if building.status == "active"]
    energy = {b.energy: b.id for b in active if b.energy}
    demand = {b.demand: b.id for b in active if b.demand}
    return Kind(energy, len(energy) < len(active)), Kind(demand, len(demand) < len(active))


def found_in(group: repository.ReadingGroup | None, expected: int) -> Found:
    if group is None:
        return None, calc.Counts(expected)
    return group.amount, calc.Counts(
        expected, group.observed, group.valid, group.missing, group.suspect, group.invalid
    )


def combined(parts: Sequence[Found]) -> Found:
    amount = calc.add(amount for amount, _ in parts)
    return amount, sum((counts for _, counts in parts), calc.Counts())


def demand_in(rows: Sequence[repository.DemandRow], streams: int) -> Found:
    """The demand of several streams in the same hour."""
    kinds = [row.quality for row in rows]
    counts = (kinds.count(quality) for quality in ("valid", "missing", "suspect", "invalid"))
    amount = calc.add(row.value for row in rows if row.quality == "valid")
    return amount, calc.Counts(streams, len(rows), *counts)


# From calculated values to the response


def number(value: Decimal | None) -> float | None:
    return None if value is None else float(value)


def result(amount: calc.Amount, counts: calc.Counts) -> dict[str, Any]:
    quality = schemas.Quality.model_validate(counts)
    return {"complete": not amount.partial, "reasons": amount.reasons, "quality": quality}


def amount_of(amount: calc.Amount, counts: calc.Counts) -> schemas.Amount:
    return schemas.Amount(value=number(amount.value), **result(amount, counts))


def change_of(change: calc.Change) -> schemas.Change:
    return schemas.Change(
        comparable=change.absolute is not None,
        absolute=number(change.absolute),
        percent=number(change.percent),
        reasons=change.reasons,
    )


def interval_of(part: Bin | Window, zone: ZoneInfo) -> dict[str, Any]:
    return {
        "start": part.start,
        "end": part.end,
        "local_start": part.start.astimezone(zone).isoformat(),
        "local_end": part.end.astimezone(zone).isoformat(),
        "duration_hours": part.hours,
    }


def window_of(window: Window, zone: ZoneInfo) -> schemas.ReportingWindow:
    return schemas.ReportingWindow(
        granularity=window.granularity, intervals=len(window.bins), **interval_of(window, zone)
    )


def series_of(report: Report, window: Window, found: Sequence[Found]) -> list[schemas.SeriesPoint]:
    points = []
    for part, (value, counts) in zip(window.bins, found, strict=True):
        amount = calc.total(value, counts, report.energy.unmetered)
        points.append(
            schemas.SeriesPoint(
                interval_id=window.interval_id(part.start),
                start=part.start,
                end=part.end,
                local_start=part.start.astimezone(report.zone).isoformat(),
                energy_kwh=number(amount.value),
                complete=not amount.partial,
                quality=schemas.Quality.model_validate(counts),
            )
        )
    return points


def demand_metric(report: Report) -> tuple[schemas.DemandMetric, dict[UUID, schemas.Amount]]:
    """The demand in scope, and of every building in the last completed hour."""
    hours = demand_hours(report.snapshot, report.zone, report.period)
    meters = report.demand.meters
    starts = [hour.start for hour in hours]
    rows = repository.demand_at(report.session, report.organization_id, meters, starts)
    shown, amounts = [], []
    for hour in hours:
        at = [row for row in rows if row.interval_start == hour.start]
        value, counts = demand_in(at, len(meters))
        amount = calc.total(value, counts, report.demand.unmetered)
        interval = schemas.Interval(**interval_of(hour, report.zone))
        shown.append(
            schemas.DemandAmount(
                value=number(amount.value), interval=interval, **result(amount, counts)
            )
        )
        amounts.append(amount)
    each = {}
    for meter, building in meters.items():
        own = [r for r in rows if r.meter_id == meter and r.interval_start == starts[0]]
        value, counts = demand_in(own, 1)
        each[building] = amount_of(calc.total(value, counts), counts)
    change = change_of(calc.change(amounts[0], amounts[1], same_duration=True))
    return schemas.DemandMetric(current=shown[0], previous=shown[1], change=change), each


def peak_metric(report: Report, current: calc.Counts, previous: calc.Counts) -> schemas.PeakMetric:
    rows = report.readings.peaks(report.demand.meters)
    windows = ((True, report.current, current), (False, report.previous, previous))
    shown, peaks = [], []
    for is_current, window, counts in windows:
        row = rows.get(is_current) or repository.PeakRow(is_current, None, None, None, 0)
        peak = calc.peak(
            row.highest_complete,
            row.highest_seen,
            row.complete_hours,
            counts,
            report.demand.unmetered,
        )
        peaks.append(peak)
        shown.append(
            schemas.PeakAmount(
                value=number(peak.value),
                interval_start=row.highest_complete_at,
                lower_bound=number(peak.lower_bound),
                complete_hours=row.complete_hours,
                expected_hours=window.hours,
                **result(peak, counts),
            )
        )
    change = change_of(calc.change(peaks[0], peaks[1], report.same_duration))
    return schemas.PeakMetric(current=shown[0], previous=shown[1], change=change)


def cost_metric(report: Report, current: calc.Counts, previous: calc.Counts) -> schemas.CostMetric:
    windows = report.readings.costs(report.energy.meters, report.campus_id)
    shown, costs = [], []
    for groups, counts in zip(windows, (current, previous), strict=True):
        cost = calc.cost(groups, counts, report.energy.unmetered)
        costs.append(cost)
        shown.append(
            schemas.CostAmount(
                value=calc.money(cost.value),
                currency=cost.currency,
                priced=cost.priced,
                tariff_coverage=cost.priced / counts.valid if counts.valid else None,
                **result(cost, counts),
            )
        )
    change = calc.change(costs[0], costs[1], report.same_duration)
    return schemas.CostMetric(
        current=shown[0],
        previous=shown[1],
        change=schemas.CostChange(
            comparable=change.absolute is not None,
            absolute=calc.money(change.absolute),
            percent=number(change.percent),
            reasons=change.reasons,
        ),
    )


NO_ALERTS = schemas.AlertOverview(
    current_total=None,
    current_open=None,
    previous_total=None,
    previous_open=None,
    change=None,
    reasons=["capability_required"],
    markers=None,
    markers_truncated=False,
)


def still_open(groups: Iterable[alert_repository.AlertGroup]) -> int | None:
    """How many were open at the snapshot.

    An alert resolved after it was unresolved then, but whether it was open or acknowledged is
    not stored. One such alert makes the number unknown.
    """
    groups = list(groups)
    return None if any(g.resolved_later for g in groups) else sum(g.open for g in groups)


def alert_overview(report: Report) -> tuple[schemas.AlertOverview, dict[UUID, int | None]]:
    """Alerts by interval, and how many are open in each building."""
    buildings = [building.id for building in report.buildings]
    by_slot, by_building = alert_repository.count_alerts(
        report.session,
        report.organization_id,
        buildings,
        report.edges,
        report.half,
        report.snapshot,
    )
    newest = alert_repository.latest_between(
        report.session,
        report.organization_id,
        buildings,
        report.current.start,
        report.current.end,
        MAX_MARKED_ALERTS + 1,
    )
    details: dict[datetime, list[schemas.MarkedAlert]] = {}
    for alert in newest[:MAX_MARKED_ALERTS]:
        part = next(p for p in report.current.bins if p.start <= alert.occurred_at < p.end)
        details.setdefault(part.start, []).append(schemas.MarkedAlert.model_validate(alert))

    current = {slot: group for slot, group in by_slot.items() if slot >= report.half}
    markers = [
        schemas.AlertMarker(
            interval_id=report.current.interval_id(report.edges[slot]),
            total=group.total,
            open=still_open([group]),
            alerts=details.get(report.edges[slot], []),
        )
        for slot, group in sorted(current.items())
    ]
    total = sum(group.total for group in current.values())
    before = sum(group.total for group in by_slot.values()) - total
    change = calc.change(
        calc.Amount(Decimal(total)), calc.Amount(Decimal(before)), report.same_duration
    )
    current_open = still_open(current.values())
    unclear = ["resolved_after_snapshot"] if current_open is None else []
    overview = schemas.AlertOverview(
        current_total=total,
        current_open=current_open,
        previous_total=before,
        previous_open=None,
        change=schemas.AlertChange(
            absolute=None if change.absolute is None else int(change.absolute),
            percent=number(change.percent),
            reasons=change.reasons,
        ),
        reasons=[*unclear, "status_history_not_stored"],
        markers=markers,
        markers_truncated=len(newest) > MAX_MARKED_ALERTS,
    )
    open_alerts = {
        building: still_open([by_building[building]] if building in by_building else [])
        for building in buildings
    }
    return overview, open_alerts


def building_usage(
    report: Report,
    energy: dict[UUID, Found],
    demand: dict[UUID, schemas.Amount],
    scope: calc.Amount,
    open_alerts: dict[UUID, int | None],
) -> list[schemas.BuildingUsage]:
    nothing: Found = (None, calc.Counts())  # no stream, so nothing was expected
    found = {building.id: energy.get(building.id, nothing) for building in report.buildings}
    silent = any(b.status == "active" and not found[b.id][1].valid for b in report.buildings)
    shown = []
    for building in report.buildings:
        value, counts = found[building.id]
        amount = calc.total(value, counts)
        share, reason = calc.share(amount, scope, silent)
        alerts = open_alerts.get(building.id)
        if alerts:
            status = "attention"
        elif alerts is None or amount.value is None:
            status = "unknown"
        else:
            status = "normal"
        shown.append(
            schemas.BuildingUsage(
                building_id=building.id,
                code=building.code,
                name=building.name,
                asset_status=building.status,
                energy=amount_of(amount, counts),
                demand=demand.get(building.id) or amount_of(calc.total(*nothing), nothing[1]),
                share_percent=number(share),
                share_reason=reason,
                open_alerts=alerts,
                status=status,
            )
        )
    return shown


def tariffs_of(report: Report) -> schemas.Tariffs:
    rows = repository.tariffs_between(
        report.session,
        report.organization_id,
        report.campus_id,
        report.previous.start,
        report.current.end,
        MAX_TARIFFS + 1,
    )
    periods = [
        schemas.TariffPeriod(
            effective_from=row.effective_from,
            effective_to=row.effective_to,
            currency=row.currency,
            rate_per_kwh=calc.money(row.rate),
        )
        for row in rows[:MAX_TARIFFS]
    ]
    return schemas.Tariffs(periods=periods, truncated=len(rows) > MAX_TARIFFS)


def start_report(
    session: Session, organization_id: UUID, campus_id: UUID, query: schemas.OverviewQuery
) -> tuple[Report, schemas.Scope]:
    campus = require_campus(session, organization_id, campus_id)
    if query.building_id:
        building = require_building(session, organization_id, query.building_id)
        if building.campus_id != campus_id:
            raise not_found()
    snapshot = require_snapshot(session, organization_id)
    zone = ZoneInfo(campus.timezone)
    current, previous = reporting_windows(snapshot, zone, query.period)
    buildings = repository.building_streams(session, organization_id, campus_id, query.building_id)
    energy, demand = streams_of(buildings)
    report = Report(
        session=session,
        organization_id=organization_id,
        campus_id=campus_id,
        zone=zone,
        snapshot=snapshot,
        period=query.period,
        buildings=buildings,
        current=current,
        previous=previous,
        energy=energy,
        demand=demand,
    )
    scope = schemas.Scope(
        organization_id=organization_id,
        campus_id=campus_id,
        campus_name=campus.name,
        timezone=campus.timezone,
        building_id=query.building_id,
    )
    return report, scope


def get_overview(
    session: Session, identity: Identity, campus_id: UUID, query: schemas.OverviewQuery
) -> schemas.EnergyOverviewResponse:
    organization_id = identity.organization_id
    report, scope = start_report(session, organization_id, campus_id, query)
    energy, demand, half = report.energy, report.demand, report.half
    current, previous = report.current, report.previous

    by_slot, by_meter = report.readings.totals(energy.meters, demand.meters, report.edges)

    def intervals(kind: Kind, is_energy: bool) -> list[Found]:
        """One entry for every calendar interval, so a gap cannot disappear."""
        return [
            found_in(by_slot.get((is_energy, slot)), part.hours * len(kind.meters))
            for slot, part in enumerate(report.bins)
        ]

    energy_found, demand_found = intervals(energy, True), intervals(demand, False)
    now, now_counts = combined(energy_found[half:])
    before, before_counts = combined(energy_found[:half])
    energy_now = calc.total(now, now_counts, energy.unmetered)
    energy_before = calc.total(before, before_counts, energy.unmetered)
    each_energy = {
        building: found_in(by_meter.get(meter), current.hours)
        for meter, building in energy.meters.items()
    }
    demand_shown, each_demand = demand_metric(report)
    alerts, open_alerts = NO_ALERTS, {}
    if "alerts:read" in identity.capabilities:  # otherwise the alerts are not even read
        alerts, open_alerts = alert_overview(report)

    overview = schemas.EnergyOverview(
        scope=scope,
        period=query.period,
        current_window=window_of(current, report.zone),
        previous_window=window_of(previous, report.zone),
        energy=schemas.EnergyMetric(
            current=amount_of(energy_now, now_counts),
            previous=amount_of(energy_before, before_counts),
            change=change_of(calc.change(energy_now, energy_before, report.same_duration)),
        ),
        current_demand=demand_shown,
        peak_demand=peak_metric(
            report, combined(demand_found[half:])[1], combined(demand_found[:half])[1]
        ),
        cost=cost_metric(report, now_counts, before_counts),
        series=schemas.Series(
            current=series_of(report, current, energy_found[half:]),
            previous=series_of(report, previous, energy_found[:half]),
        ),
        buildings=building_usage(report, each_energy, each_demand, energy_now, open_alerts),
        alerts=alerts,
        tariffs=tariffs_of(report),
        provenance=report.readings.provenance([*energy.meters, *demand.meters]),
    )
    sources = repository.source_types(session, organization_id)
    return schemas.EnergyOverviewResponse(
        data=overview, meta=SnapshotMeta(source=sources, snapshot_at=report.snapshot)
    )
