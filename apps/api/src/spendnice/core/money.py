"""Money parsing and integer maths. Amounts are always whole paise (DATA_MODEL.md §1)."""

import re
from decimal import ROUND_HALF_UP, Decimal

type Paise = int

PAISE_PER_RUPEE = 100

# Plain digits, Indian grouping (1,50,000) or western grouping (150,000), as banks use both.
# Digits are spelled out because \d also matches non-ASCII numerals.
_INR = re.compile(
    r"(?:₹\s*)?"
    r"(?P<rupees>[0-9]+|[0-9]{1,2}(?:,[0-9]{2})*,[0-9]{3}|[0-9]{1,3}(?:,[0-9]{3})+)"
    r"(?:\.(?P<paise>[0-9]{1,2}))?"
)


def parse_inr(text: str) -> Paise:
    """Parse a rupee amount such as "1,50,000.50" into paise; raise ValueError if malformed."""
    match = _INR.fullmatch(text.strip())
    if match is None:
        raise ValueError("not a valid rupee amount")
    rupees = int(match["rupees"].replace(",", ""))
    paise = int((match["paise"] or "").ljust(2, "0"))
    return rupees * PAISE_PER_RUPEE + paise


def paise_to_rupees(paise: Paise) -> Decimal:
    """Return an exact rupee amount with two decimals, for exports: 45050 → 450.50."""
    return Decimal(paise).scaleb(-2)


def round_half_up(value: Decimal) -> int:
    """Round to the nearest integer, with halves going away from zero."""
    return int(value.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def mul_ratio(amount: Paise, numerator: int, denominator: int) -> Paise:
    """Multiply an amount by numerator/denominator, rounding half up."""
    if denominator <= 0:
        raise ValueError("denominator must be positive")
    product = amount * numerator
    # Integer arithmetic keeps this exact for any size; Decimal would round to 28 digits.
    magnitude = (2 * abs(product) + denominator) // (2 * denominator)
    return magnitude if product >= 0 else -magnitude


def percent_of(amount: Paise, percent: int) -> Paise:
    """Return a whole-number percentage of an amount, rounding half up."""
    return mul_ratio(amount, percent, 100)


_MINUS = "\u2212"


def format_inr(paise: Paise) -> str:
    """Format as the web's formatINR does, for copy the API writes: ₹1,50,000, ₹1,234.50."""
    rupees, rest = divmod(abs(paise), PAISE_PER_RUPEE)
    digits = str(rupees)
    # Indian grouping: the last three digits, then pairs.
    head, tail = digits[:-3], digits[-3:]
    pairs: list[str] = []
    while head:
        pairs.insert(0, head[-2:])
        head = head[:-2]
    text = "₹" + ",".join([*pairs, tail])
    if rest:
        text += f".{rest:02d}"
    return _MINUS + text if paise < 0 else text
