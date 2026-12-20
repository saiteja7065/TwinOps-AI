"""The arithmetic of the overview. Every expected number was worked out by hand."""

from dataclasses import replace
from decimal import Decimal

import pytest

from app.modules.energy.calculations import (
    Amount,
    Change,
    Cost,
    Counts,
    PricedGroup,
    add,
    change,
    cost,
    money,
    peak,
    share,
    total,
)

D = Decimal
FULL = Counts(expected=4, observed=4, valid=4)
GAPS = Counts(expected=10, observed=8, valid=5, missing=1, suspect=1, invalid=1)
NONE = Counts(expected=4)


def test_counts():
    assert (GAPS.absent, GAPS.coverage, GAPS.complete) == (2, 0.5, False)
    assert (FULL.absent, FULL.coverage, FULL.complete) == (0, 1.0, True)
    assert (NONE.absent, NONE.coverage, NONE.complete) == (4, 0.0, False)
    assert (Counts().coverage, Counts().complete) == (None, False)  # nothing was expected
    assert Counts(14, 12, 9, 1, 1, 1) == GAPS + FULL


def test_totals():
    assert total(D(7), FULL) == Amount(D(7))
    assert total(D(0), FULL) == Amount(D(0))  # zero was measured
    assert total(None, NONE) == Amount(None, ("no_valid_readings",))  # unknown is not zero
    assert total(D(7), GAPS) == Amount(D(7), ("incomplete_readings",))
    assert total(None, Counts()) == Amount(None, ("no_active_stream",))
    assert total(D(7), FULL, unmetered=True) == Amount(D(7), ("unmetered_building",))
    assert add([]) is None and add([None, None]) is None
    assert add([D("0.1"), None, D("0.2")]) == D("0.3")


def test_an_incomplete_hour_is_a_lower_bound_not_the_peak():
    assert peak(D(60), D(60), 24, FULL).reasons == ()
    partial = peak(D(60), D(75), 23, GAPS)
    assert (partial.value, partial.lower_bound) == (D(60), D(75))
    assert partial.reasons == ("incomplete_readings",)
    never = peak(None, D(75), 0, GAPS)
    assert (never.value, never.lower_bound) == (None, D(75))
    assert never.reasons == ("incomplete_readings", "no_complete_hour")
    assert peak(None, None, 0, NONE).reasons == ("no_valid_readings",)


def priced(amount, currency="INR", intervals=4):
    return PricedGroup(currency, intervals, D(amount), 0)


def test_costs():
    assert cost([priced("34.00")], FULL) == Cost(D("34.00"), (), "INR", 4)
    assert cost([priced("0")], FULL).value == 0
    no_tariff = cost([PricedGroup(None, 4, None, 0)], FULL)
    assert no_tariff == Cost(None, ("no_tariff",), None, 0)  # never zero
    some = cost([priced("17", intervals=2), PricedGroup(None, 2, None, 1)], FULL)
    assert some.reasons == ("tariff_changes_inside_interval", "no_tariff")
    assert (some.value, some.priced) == (D(17), 2)
    spanning = cost([priced("17", intervals=3), PricedGroup(None, 1, None, 1)], FULL)
    assert spanning.reasons == ("tariff_changes_inside_interval",)
    mixed = cost([priced(1, "EUR", 2), priced(1, "INR", 2)], FULL)
    assert mixed == Cost(None, ("mixed_currencies",), None, 4)
    assert cost([], NONE) == Cost(None, ("no_valid_readings",), None, 0)


def test_changes_between_complete_amounts():
    assert change(Amount(D(72)), Amount(D(48)), True) == Change(D(24), D(50))
    assert change(Amount(D(0)), Amount(D(48)), True) == Change(D(-48), D(-100))
    assert change(Amount(D(5)), Amount(D(0)), True) == Change(D(5), None, ("zero_baseline",))
    assert change(Amount(D(0)), Amount(D(0)), True) == Change(D(0), None, ("zero_baseline",))


@pytest.mark.parametrize(
    ("current", "previous", "same", "reasons"),
    [
        (Amount(None, ("no_valid_readings",)), Amount(D(1)), True, ("current_unavailable",)),
        (Amount(D(1)), Amount(None, ("no_valid_readings",)), True, ("previous_unavailable",)),
        (Amount(D(1), ("incomplete_readings",)), Amount(D(1)), True, ("current_partial",)),
        (Amount(D(1)), Amount(D(0), ("incomplete_readings",)), True, ("previous_partial",)),
        (Amount(D(1)), Amount(D(1)), False, ("unequal_duration",)),
        (Cost(D(1), (), "INR"), Cost(D(1), (), "EUR"), True, ("different_currency",)),
        (
            Amount(D(1), ("incomplete_readings",)),
            Amount(None, ("no_valid_readings",)),
            False,
            ("current_partial", "previous_unavailable", "unequal_duration"),
        ),
    ],
)
def test_unlike_things_are_not_compared(current, previous, same, reasons):
    assert change(current, previous, same) == Change(None, None, reasons)


def test_large_costs_keep_every_digit():
    """31 digits. Python's default of 28 would round them."""
    large = D("1234567890123456789.123456789012")
    assert change(Amount(large), Amount(D("0.000000000001")), True).absolute == D(
        "1234567890123456789.123456789011"
    )
    assert add([large, D("0.000000000001")]) == D("1234567890123456789.123456789013")


def test_shares():
    scope = Amount(D(72))
    assert share(Amount(D(18)), scope, False) == (D(25), None)
    assert share(Amount(D(0)), scope, False) == (D(0), None)
    assert share(Amount(None), scope, False) == (None, "no_valid_readings")
    assert share(Amount(D(18)), scope, True) == (None, "building_without_data")
    assert share(Amount(D(0)), Amount(D(0)), False) == (None, "total_not_positive")


@pytest.mark.parametrize(
    ("amount", "text"),
    [
        (None, None),
        (D(0), "0.00"),
        (D("720"), "720.00"),
        (D("8.500000"), "8.50"),
        (D("41378.012299500000"), "41378.0122995"),
        (D("0.000000000024"), "0.000000000024"),
        (D("-12.5"), "-12.50"),
        (D("1E+3"), "1000.00"),
    ],
)
def test_money_is_exact_text(amount, text):
    assert money(amount) == text


def test_gaps_in_every_single_count_make_a_total_partial():
    for problem in ("missing", "suspect", "invalid"):
        counts = replace(FULL, valid=3, **{problem: 1})
        assert total(D(1), counts).partial, problem
    assert total(D(1), Counts(expected=4, observed=3, valid=3)).partial
