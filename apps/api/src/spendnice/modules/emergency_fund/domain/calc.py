"""The calculator's result (DATA_MODEL.md §4.6)."""

import datetime as dt
from dataclasses import dataclass
from enum import StrEnum
from typing import Final

from spendnice.core.money import Paise

TARGET_MONTHS: Final = (3, 6, 9, 12)
DEFAULT_TARGET_MONTHS: Final = 6
_BUILDING_WELL_MONTHS: Final = 3


class FundStatus(StrEnum):
    FULLY_COVERED = "fully_covered"
    BUILDING_WELL = "building_well"
    BELOW_3_MONTHS = "below_3_months"


class FundGoal(StrEnum):
    """What "Goal reached" shows: "Reached", a month, or "—"."""

    REACHED = "reached"
    MONTH = "month"
    NEVER = "never"


@dataclass(frozen=True, slots=True)
class FundInputs:
    essentials_paise: Paise
    target_months: int
    current_savings_paise: Paise
    monthly_contribution_paise: Paise


DEFAULT_INPUTS: Final = FundInputs(0, DEFAULT_TARGET_MONTHS, 0, 0)


@dataclass(frozen=True, slots=True)
class FundResult:
    target_paise: Paise
    # Months of essentials saved, in tenths, rounded down: 20 is 2.0 months.
    coverage_tenths: int
    still_needed_paise: Paise
    # None when nothing is put away each month, so the goal is never reached.
    months_to_goal: int | None
    goal: FundGoal
    # The first day of the month the goal is reached; only when `goal` is MONTH.
    goal_month: dt.date | None
    status: FundStatus


def fund_result(inputs: FundInputs, *, today: dt.date) -> FundResult:
    """Work out the result for the calculator's four inputs."""
    essentials, saved = inputs.essentials_paise, inputs.current_savings_paise
    target = essentials * inputs.target_months
    still_needed = max(0, target - saved)
    months: int | None = 0
    if still_needed:
        monthly = inputs.monthly_contribution_paise
        months = -(-still_needed // monthly) if monthly else None
    goal_month = _months_after(today, months) if months else None
    goal = FundGoal.MONTH if goal_month else FundGoal.NEVER
    if still_needed == 0 and essentials:
        goal = FundGoal.REACHED
    return FundResult(
        target_paise=target,
        # Rounded down, so it never shows 6.0 of 6 months before the target is met.
        coverage_tenths=saved * 10 // essentials if essentials else 0,
        still_needed_paise=still_needed,
        months_to_goal=months,
        goal=goal,
        goal_month=goal_month,
        status=_status(inputs),
    )


def _status(inputs: FundInputs) -> FundStatus:
    # Compared exactly, not with the rounded coverage.
    essentials, saved = inputs.essentials_paise, inputs.current_savings_paise
    if essentials == 0:
        # No essentials means a coverage of 0 (§4.6).
        return FundStatus.BELOW_3_MONTHS
    if saved >= essentials * inputs.target_months:
        return FundStatus.FULLY_COVERED
    if saved >= essentials * _BUILDING_WELL_MONTHS:
        return FundStatus.BUILDING_WELL
    return FundStatus.BELOW_3_MONTHS


def _months_after(today: dt.date, months: int) -> dt.date | None:
    """Return the first day of the month `months` after this one, or None past year 9999."""
    year, month = divmod(today.month - 1 + months, 12)
    year += today.year
    return dt.date(year, month + 1, 1) if year <= dt.MAXYEAR else None
