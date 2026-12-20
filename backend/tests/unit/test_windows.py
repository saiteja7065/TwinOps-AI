"""Which hours a report covers. Every expected time is written out, not computed."""

from datetime import UTC, datetime
from zoneinfo import ZoneInfo

import pytest

from app.modules.energy.windows import demand_hours, last_full_hour, midnight, reporting_windows

INDIA, BERLIN, NEPAL = map(ZoneInfo, ("Asia/Kolkata", "Europe/Berlin", "Asia/Kathmandu"))
SNAPSHOT = datetime(2026, 12, 16, 18, 30, tzinfo=UTC)  # 17 December, midnight in India


def utc(text):
    return datetime.fromisoformat(text).replace(tzinfo=UTC)


@pytest.mark.parametrize(
    ("period", "start", "middle", "bins", "hours"),
    [
        ("24h", "2026-12-14 18:30", "2026-12-15 18:30", 24, 24),
        ("7d", "2026-12-02 18:30", "2026-12-09 18:30", 7, 168),
        ("30d", "2026-10-17 18:30", "2026-11-16 18:30", 30, 720),
    ],
)
def test_windows_of_the_sample_data(period, start, middle, bins, hours):
    current, previous = reporting_windows(SNAPSHOT, INDIA, period)
    assert (previous.start, previous.end) == (utc(start), utc(middle))
    assert (current.start, current.end) == (utc(middle), SNAPSHOT)
    for window in (current, previous):
        assert (len(window.bins), window.hours) == (bins, hours)
        assert all(a.end == b.start for a, b in zip(window.bins, window.bins[1:], strict=False))


def test_during_a_day_only_finished_hours_and_days_count():
    """15:47 in India. The day has not ended, and neither has the hour that began at 15:00."""
    now = utc("2026-12-16 10:17")
    day, _ = reporting_windows(now, INDIA, "24h")
    assert (day.start, day.end) == (utc("2026-12-15 09:30"), utc("2026-12-16 09:30"))
    week, _ = reporting_windows(now, INDIA, "7d")
    assert (week.start, week.end) == (utc("2026-12-08 18:30"), utc("2026-12-15 18:30"))
    latest, earlier = demand_hours(now, INDIA, "7d")
    assert (latest.start, latest.end) == (utc("2026-12-16 08:30"), utc("2026-12-16 09:30"))
    assert earlier.start == utc("2026-12-09 08:30")


@pytest.mark.parametrize(
    ("zone", "expected"),
    [(INDIA, "10:30"), (NEPAL, "10:15"), (BERLIN, "11:00"), (ZoneInfo("UTC"), "11:00")],
)
def test_hours_end_on_the_campus_clock(zone, expected):
    assert last_full_hour(utc("2026-12-16 11:14"), zone) == utc(f"2026-12-16 {expected}")


@pytest.mark.parametrize(
    ("snapshot", "day", "hours", "start"),
    [
        # Clocks go forward on 29 March 2026 and back on 25 October 2026.
        ("2026-03-31 22:00", 4, 23, "2026-03-28 23:00"),
        ("2026-10-27 23:00", 4, 25, "2026-10-24 22:00"),
    ],
)
def test_days_on_which_the_clocks_change(snapshot, day, hours, start):
    current, previous = reporting_windows(utc(snapshot), BERLIN, "7d")
    assert [part.hours for part in current.bins] == [24] * day + [hours] + [24] * (6 - day)
    assert current.bins[day].start == utc(start)
    assert (current.hours, previous.hours) == (144 + hours, 168)
    for window in (current, previous):
        assert {part.start.astimezone(BERLIN).hour for part in window.bins} == {0}


def test_24h_is_elapsed_time_also_when_the_clocks_change():
    current, previous = reporting_windows(utc("2026-10-25 12:00"), BERLIN, "24h")
    assert (current.start, current.hours, previous.hours) == (utc("2026-10-24 12:00"), 24, 24)
    # 02:00 to 03:00 happened twice. The two hours keep different names.
    names = [current.interval_id(part.start) for part in current.bins]
    assert len(set(names)) == 24
    assert {"hour-20261025T000000Z", "hour-20261025T010000Z"} < set(names)


def test_demand_is_compared_with_the_same_local_time():
    """13:00 to 14:00 in Berlin, before and after the clocks went back."""
    latest, earlier = demand_hours(utc("2026-10-27 13:00"), BERLIN, "7d")
    assert (latest.start, earlier.start) == (utc("2026-10-27 12:00"), utc("2026-10-20 11:00"))
    _, earlier = demand_hours(utc("2026-10-25 13:00"), BERLIN, "24h")
    assert earlier.start == utc("2026-10-24 12:00")  # 24 elapsed hours


def test_a_day_without_a_midnight_starts_at_its_first_instant():
    """In Beirut the clocks jumped from 00:00 to 01:00 on 29 March 2026."""
    beirut = ZoneInfo("Asia/Beirut")
    start = midnight(datetime(2026, 3, 29).date(), beirut)
    assert start == utc("2026-03-28 22:00")
    assert start.astimezone(beirut).hour == 1


def test_interval_names_follow_the_time_not_the_position():
    day, _ = reporting_windows(SNAPSHOT, INDIA, "24h")
    week, _ = reporting_windows(SNAPSHOT, INDIA, "7d")
    assert day.interval_id(day.bins[-1].start) == "hour-20261216T173000Z"
    assert week.interval_id(week.bins[-1].start) == "day-20261215T183000Z"
