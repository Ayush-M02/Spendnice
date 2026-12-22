"""Request and response shapes for the emergency fund."""

import datetime as dt
from typing import Literal

from pydantic import BaseModel, ConfigDict

from spendnice.core.validators import SavingsAmount
from spendnice.modules.emergency_fund.domain.calc import FundGoal, FundStatus

type TargetMonths = Literal[3, 6, 9, 12]


class EmergencyFundUpdate(BaseModel):
    """All four inputs, as typed: rupee text such as "25,000". Zero is allowed."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    essentials: SavingsAmount
    target_months: TargetMonths
    current_savings: SavingsAmount
    monthly_contribution: SavingsAmount


class FundResultDetails(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    target_paise: int
    # Months covered, in tenths and rounded down: 20 is "2.0 of 6 months covered".
    coverage_tenths: int
    still_needed_paise: int
    # Null when there is no monthly contribution and the goal is not reached.
    months_to_goal: int | None
    # "Goal reached" shows "Reached", the month, or "—" (no essentials, no contribution, or
    # too far away to name).
    goal: FundGoal
    # The first day of the month the goal is reached. Set only when `goal` is "month".
    goal_month: dt.date | None
    status: FundStatus


class EmergencyFundDetails(BaseModel):
    """The saved inputs, or the defaults if nothing is saved yet, and their result."""

    essentials_paise: int
    target_months: int
    current_savings_paise: int
    monthly_contribution_paise: int
    result: FundResultDetails


class SuggestedEssentials(BaseModel):
    """The average a month of essential spending, to the nearest ₹500. Zero without any."""

    essentials_paise: int
    # The whole months it is worked out from.
    date_from: dt.date
    date_to: dt.date
