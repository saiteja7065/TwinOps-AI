"""Which hours and days a report covers. No database and no clock: only a snapshot and a timezone.

Every interval includes its start and excludes its end. Instants are UTC; days follow the campus.
"""

from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from itertools import pairwise
from typing import Literal
from zoneinfo import ZoneInfo

Period = Literal["24h", "7d", "30d"]
Granularity = Literal["hour", "day"]
HOUR = timedelta(hours=1)
DAYS: dict[Period, int] = {"24h": 1, "7d": 7, "30d": 30}


@dataclass(frozen=True)
class Bin:
    """One point of a chart."""

    start: datetime
    end: datetime

    @property
    def hours(self) -> int:
        """23 or 25 on the day the clocks change, so never assume 24."""
        return (self.end - self.start) // HOUR


@dataclass(frozen=True)
class Window:
    granularity: Granularity
    bins: tuple[Bin, ...]

    @property
    def start(self) -> datetime:
        return self.bins[0].start

    @property
    def end(self) -> datetime:
        return self.bins[-1].end

    @property
    def hours(self) -> int:
        return (self.end - self.start) // HOUR

    def interval_id(self, start: datetime) -> str:
        """Names an interval by when it starts, so it never depends on a position in a list."""
        return f"{self.granularity}-{start:%Y%m%dT%H%M%SZ}"


def last_full_hour(snapshot: datetime, zone: ZoneInfo) -> datetime:
    """The end of the last hour completed on the campus clock. India's hours start at :30 UTC."""
    local = snapshot.astimezone(zone)
    past = timedelta(minutes=local.minute, seconds=local.second, microseconds=local.microsecond)
    return snapshot.astimezone(UTC) - past


def midnight(day: date, zone: ZoneInfo) -> datetime:
    """The first instant of a local day, also where clocks change at midnight."""
    return datetime.combine(day, time(), zone).astimezone(UTC)


def reporting_windows(snapshot: datetime, zone: ZoneInfo, period: Period) -> tuple[Window, Window]:
    """The current window and the one just before it, both built by the same rule.

    24h counts elapsed hours. 7d and 30d count whole local days, which may have 23 or 25 hours.
    """
    if period == "24h":
        end = last_full_hour(snapshot, zone)
        edges = [end - hours * HOUR for hours in range(48, -1, -1)]
    else:
        today = snapshot.astimezone(zone).date()  # not finished, so not included
        count = 2 * DAYS[period]
        edges = [midnight(today - timedelta(days=ago), zone) for ago in range(count, -1, -1)]
    bins = tuple(Bin(start, end) for start, end in pairwise(edges))
    half = len(bins) // 2
    granularity: Granularity = "hour" if period == "24h" else "day"
    return Window(granularity, bins[half:]), Window(granularity, bins[:half])


def demand_hours(snapshot: datetime, zone: ZoneInfo, period: Period) -> tuple[Bin, Bin]:
    """The last full hour, and the hour to compare it with: the same time one period earlier."""
    start = last_full_hour(snapshot, zone) - HOUR
    if period == "24h":
        earlier = start - 24 * HOUR
    else:
        local = start.astimezone(zone)
        day = local.date() - timedelta(days=DAYS[period])
        earlier = datetime.combine(day, local.timetz()).astimezone(UTC)
    return Bin(start, start + HOUR), Bin(earlier, earlier + HOUR)
