from decimal import Decimal

import pytest
from hypothesis import given
from hypothesis import strategies as st

from spendnice.core.limits import MAX_TRANSACTION_PAISE
from spendnice.core.money import (
    format_inr,
    mul_ratio,
    paise_to_rupees,
    parse_inr,
    percent_of,
    round_half_up,
)

PAISE = st.integers(min_value=0, max_value=10**12)


@pytest.mark.parametrize(
    ("text", "paise"),
    [
        ("0", 0),
        ("450", 45_000),
        ("450.5", 45_050),
        ("1,50,000.50", 1_50_000_50),
        ("150,000.50", 1_50_000_50),
        ("1,00,00,000", 1_00_00_000_00),
        (" ₹ 99.01 ", 9_901),
        ("0.07", 7),
    ],
)
def test_parses_rupees_into_paise(text: str, paise: int) -> None:
    assert parse_inr(text) == paise


@pytest.mark.parametrize(
    "text",
    ["", "-1", "+1", "1.234", "1.", ".5", "NaN", "Infinity", "1e3", "1,5,0", "1,50", "१२", "5 0"],
)
def test_rejects_malformed_amounts(text: str) -> None:
    with pytest.raises(ValueError, match="not a valid rupee amount"):
        parse_inr(text)


@given(PAISE)
def test_parsing_reverses_plain_formatting(paise: int) -> None:
    assert parse_inr(f"{paise // 100}.{paise % 100:02d}") == paise


@pytest.mark.parametrize(("value", "expected"), [("2.5", 3), ("-2.5", -3), ("2.49", 2), ("3.5", 4)])
def test_rounds_halves_away_from_zero(value: str, expected: int) -> None:
    assert round_half_up(Decimal(value)) == expected


@given(st.integers(-(10**15), 10**15), st.integers(0, 1000), st.integers(1, 1000))
def test_ratio_matches_exact_decimal_rounding(amount: int, top: int, bottom: int) -> None:
    result = mul_ratio(amount, top, bottom)
    assert abs(result * bottom - amount * top) * 2 <= bottom
    assert mul_ratio(-amount, top, bottom) == -result


def test_ratio_needs_a_positive_denominator() -> None:
    with pytest.raises(ValueError, match="denominator"):
        mul_ratio(100, 1, 0)


@given(PAISE)
def test_whole_is_one_hundred_percent(paise: int) -> None:
    assert percent_of(paise, 100) == paise


def test_paise_to_rupees_keeps_two_decimals() -> None:
    assert str(paise_to_rupees(5)) == "0.05"
    assert str(paise_to_rupees(100)) == "1.00"
    assert str(paise_to_rupees(1_50_000_50)) == "150000.50"


@given(st.integers(min_value=1, max_value=MAX_TRANSACTION_PAISE))
def test_paise_to_rupees_round_trips_through_parse_inr(paise: int) -> None:
    assert parse_inr(str(paise_to_rupees(paise))) == paise


@pytest.mark.parametrize(
    ("paise", "text"),
    [
        (0, "₹0"),
        (45_000, "₹450"),
        (15_000_000, "₹1,50,000"),
        (1_000_000_000, "₹1,00,00,000"),
        (123_450, "₹1,234.50"),
        (7, "₹0.07"),
        (-45_000, "\u2212₹450"),
        (99_999_00, "₹99,999"),
    ],
)
def test_format_inr_matches_the_web(paise: int, text: str) -> None:
    assert format_inr(paise) == text


@given(st.integers(min_value=0, max_value=10**15))
def test_format_inr_reads_back(paise: int) -> None:
    assert parse_inr(format_inr(paise)) == paise
