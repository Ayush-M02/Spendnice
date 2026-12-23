"""Request and response shapes for budget alerts."""

import datetime as dt

from pydantic import BaseModel, ConfigDict, Field

from spendnice.core.validators import Month
from spendnice.modules.alerts.domain.engine import AlertState


class AlertMonthQuery(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    month: Month | None = Field(default=None, description="The month. The current one if left out.")


class AlertDetails(BaseModel):
    """One budget's alert. The web builds the facts line from the figures."""

    # None for the overall budget.
    category_id: str | None
    state: AlertState
    # The month ended at `near`: the text is the "Close call!" one.
    closed_near_miss: bool
    humorous: str
    serious: str
    # The month's budget (a weekly amount counts once for every 7 days) and spending.
    budget_paise: int
    spent_paise: int
    # Negative when over budget.
    left_paise: int
    used_percent: int
    # Spent more than the budget: the red "crossed the limit" banner.
    is_over: bool
    # Over its own budget in this many of the months compared (up to the 3 before this one,
    # none before Sep 2026; a month without this budget counts as not over).
    months_over: int
    months_compared: int
    # Pace only: when spending at this rate reaches the budget.
    projected_cross: dt.date | None


class AlertsOverview(BaseModel):
    month: dt.date
    alerts_enabled: bool
    humour_enabled: bool
    # Alerts that are not `ok`: the bell's count and the Budget badge. 0 when alerts are off.
    attention_count: int
    # repeat, over, near, pace, ok; then the overall budget, then categories in registry order.
    # Empty when alerts are off.
    alerts: list[AlertDetails]
