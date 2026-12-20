"""The arithmetic of the energy overview, on Decimals and without a database.

None always means unknown. It is never replaced with zero, an older value or an estimate.
"""

from collections.abc import Iterable
from dataclasses import astuple, dataclass
from decimal import Decimal, localcontext
from typing import Literal

DataReason = Literal[
    "no_active_stream",
    "unmetered_building",
    "no_valid_readings",
    "incomplete_readings",
    "no_complete_hour",
    "no_tariff",
    "tariff_changes_inside_interval",
    "mixed_currencies",
]
ChangeReason = Literal[
    "current_unavailable",
    "previous_unavailable",
    "current_partial",
    "previous_partial",
    "unequal_duration",
    "different_currency",
    "zero_baseline",
]
ShareReason = Literal["no_valid_readings", "building_without_data", "total_not_positive"]


@dataclass(frozen=True)
class Counts:
    """What should be there against what is. Expected comes from the calendar, never from rows."""

    expected: int = 0
    observed: int = 0
    valid: int = 0
    missing: int = 0
    suspect: int = 0
    invalid: int = 0

    def __add__(self, other: "Counts") -> "Counts":
        mine, theirs = astuple(self), astuple(other)
        return Counts(*(a + b for a, b in zip(mine, theirs, strict=True)))

    @property
    def absent(self) -> int:
        """Expected readings without any row. A row that says "missing" is not one of these."""
        return self.expected - self.observed

    @property
    def coverage(self) -> float | None:
        return self.valid / self.expected if self.expected else None

    @property
    def complete(self) -> bool:
        return 0 < self.expected == self.valid


@dataclass(frozen=True)
class Amount:
    """A total, and whether it is all of it."""

    value: Decimal | None
    reasons: tuple[DataReason, ...] = ()  # why some or all of it is missing

    @property
    def partial(self) -> bool:
        return bool(self.reasons)


@dataclass(frozen=True)
class Peak(Amount):
    """`value` uses complete hours only. `lower_bound` is the most seen in any hour at all."""

    lower_bound: Decimal | None = None


@dataclass(frozen=True)
class Cost(Amount):
    currency: str | None = None
    priced: int = 0


@dataclass(frozen=True)
class PricedGroup:
    """Valid readings that share a currency. Without a currency, no tariff covers them."""

    currency: str | None
    intervals: int
    amount: Decimal | None
    spanning: int  # of the unpriced ones, those in which a tariff starts or ends


@dataclass(frozen=True)
class Change:
    absolute: Decimal | None
    percent: Decimal | None
    reasons: tuple[ChangeReason, ...] = ()


def gaps(counts: Counts, unmetered: bool) -> tuple[DataReason, ...]:
    reasons: list[DataReason] = []
    if not counts.expected:
        reasons.append("no_active_stream")
    elif not counts.valid:
        reasons.append("no_valid_readings")
    elif not counts.complete:
        reasons.append("incomplete_readings")
    if unmetered:
        reasons.append("unmetered_building")
    return tuple(reasons)


def total(value: Decimal | None, counts: Counts, unmetered: bool = False) -> Amount:
    """A sum of valid readings. Zero is a measurement; no valid reading is unknown."""
    return Amount(value if counts.valid else None, gaps(counts, unmetered))


def peak(
    highest_complete: Decimal | None,
    highest_seen: Decimal | None,
    complete_hours: int,
    counts: Counts,
    unmetered: bool = False,
) -> Peak:
    """The highest hour in which every stream was valid.

    An hour with a gap cannot be the answer, but demand is never negative, so the real peak is at
    least as high as anything seen in it.
    """
    reasons = gaps(counts, unmetered)
    if counts.valid and not complete_hours:
        reasons = (*reasons, "no_complete_hour")
    return Peak(highest_complete, reasons, highest_seen)


def cost(groups: Iterable[PricedGroup], counts: Counts, unmetered: bool = False) -> Cost:
    """Adds up interval costs. Money in two currencies is never added together."""
    groups = list(groups)
    reasons = list(gaps(counts, unmetered))
    priced = [group for group in groups if group.currency is not None]
    unpriced = [group for group in groups if group.currency is None]
    spanning = sum(group.spanning for group in unpriced)
    if spanning:
        reasons.append("tariff_changes_inside_interval")
    if sum(group.intervals for group in unpriced) > spanning:
        reasons.append("no_tariff")
    intervals = sum(group.intervals for group in priced)
    if len(priced) > 1:
        return Cost(None, (*reasons, "mixed_currencies"), None, intervals)
    if not priced:
        return Cost(None, tuple(reasons), None, 0)
    return Cost(priced[0].amount, tuple(reasons), priced[0].currency, intervals)


def change(current: Amount, previous: Amount, same_duration: bool) -> Change:
    """Compares like with like, or says why it cannot.

    A partial total is smaller than the real one, so even the plain difference would mislead.
    """
    reasons: list[ChangeReason] = []
    if current.value is None:
        reasons.append("current_unavailable")
    elif current.partial:
        reasons.append("current_partial")
    if previous.value is None:
        reasons.append("previous_unavailable")
    elif previous.partial:
        reasons.append("previous_partial")
    if not same_duration:
        reasons.append("unequal_duration")
    if (
        isinstance(current, Cost)
        and isinstance(previous, Cost)
        and None not in (current.currency, previous.currency)
        and current.currency != previous.currency
    ):
        reasons.append("different_currency")
    if reasons or current.value is None or previous.value is None:
        return Change(None, None, tuple(reasons))
    with localcontext(prec=60):  # the usual 28 digits could round a large cost
        difference = current.value - previous.value
        if not previous.value:
            return Change(difference, None, ("zero_baseline",))
        return Change(difference, difference / previous.value * 100)


def share(
    building: Amount, scope: Amount, others_without_data: bool
) -> tuple[Decimal | None, ShareReason | None]:
    """Percent of the energy in the scope, from unrounded amounts.

    If one building has no data at all, everyone else's share would look too large.
    """
    if building.value is None:
        return None, "no_valid_readings"
    if others_without_data:
        return None, "building_without_data"
    if not scope.value:
        return None, "total_not_positive"
    return building.value / scope.value * 100, None


def add(values: Iterable[Decimal | None]) -> Decimal | None:
    known = [value for value in values if value is not None]
    with localcontext(prec=60):
        return sum(known, Decimal(0)) if known else None


def money(amount: Decimal | None) -> str | None:
    """Every digit, with at least two decimals. Rounding belongs to whoever displays it."""
    if amount is None:
        return None
    whole, _, decimals = f"{amount:f}".partition(".")
    return f"{whole}.{decimals.rstrip('0').ljust(2, '0')}"
