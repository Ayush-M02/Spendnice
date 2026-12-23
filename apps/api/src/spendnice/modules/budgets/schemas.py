"""Request and response shapes for budgets."""

import datetime as dt

from pydantic import BaseModel, ConfigDict, Field

from spendnice.core.validators import Month, RupeeAmount, TransactionDate
from spendnice.modules.budgets.domain.amount import BudgetPeriod


class BudgetMonthQuery(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    month: Month | None = Field(default=None, description="The month. The current one if left out.")


class _Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class OverallBudgetUpdate(_Input):
    """The amount is rupee text such as "40,000", more than ₹0."""

    amount: RupeeAmount
    period: BudgetPeriod
    # The same rules as a transaction's date: given, and not before 01 Sep 2026. It may be in
    # the future: the budget before it stays in force until then. A first budget with an
    # earlier start date also covers the months between it and the save.
    start_date: TransactionDate


class CategoryPeriodUpdate(_Input):
    """The period every category budget's amount is for. Changing it keeps the amounts.

    Like every budget change, it applies from the month it is saved in; earlier months keep
    the period they had."""

    period: BudgetPeriod


class CategoryBudgetUpdate(_Input):
    amount: RupeeAmount


class _Response(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class UsageDetails(_Response):
    # The budget for the month: a weekly amount counts once for every 7 days of the month.
    budget_paise: int
    spent_paise: int
    # Negative when over budget: "Over" is `-left_paise`.
    left_paise: int
    # Whole percent, rounded half up. Over 100 when over budget.
    used_percent: int
    is_over: bool


class CategoryBudgetSaved(_Response):
    category_id: str
    amount_paise: int


class BudgetSettingsDetails(_Response):
    """The latest save of each, for the forms. Without an overall budget, its amount and start
    date are null. A save is dated today: it never changes an earlier month."""

    overall_amount_paise: int | None
    overall_period: BudgetPeriod
    overall_start_date: dt.date | None
    category_period: BudgetPeriod
    # Registry order. "Add category budget" offers the expense categories not listed here.
    category_budgets: list[CategoryBudgetSaved]


class CategoryBudgetDetails(_Response):
    category_id: str
    # As entered, for the month's category period.
    amount_paise: int
    usage: UsageDetails


class AllocationDetails(_Response):
    allocated_paise: int
    # What the overall budget leaves for categories without their own budget: negative when
    # the category budgets add up to more. Null without an overall budget.
    remaining_paise: int | None
    is_over_allocated: bool


class SpendingAverage(_Response):
    category_id: str
    # A month's share, to the nearest rupee.
    average_paise: int


class SpendingAverages(_Response):
    """Average spending a month on each expense category, for "You spent about ₹X a month"."""

    date_from: dt.date
    date_to: dt.date
    categories: list[SpendingAverage]


class MonthDetails(_Response):
    month: dt.date
    date_to: dt.date
    # The month is not over: `date_to` is today.
    is_partial: bool
    # The first day of the months either side; null where the arrow is disabled.
    earlier_month: dt.date | None
    later_month: dt.date | None


class BudgetOverview(BaseModel):
    """Everything the Budget page's two tabs show for one month."""

    month: MonthDetails
    settings: BudgetSettingsDetails
    # Total expenses in the month. Transfers are not expenses.
    spent_paise: int
    # The month's own budgets, as saved by its end. Null without an overall budget then.
    overall: UsageDetails | None
    # The period the month's category amounts are for ("Budget / week").
    category_period: BudgetPeriod
    # Largest monthly budget first.
    categories: list[CategoryBudgetDetails]
    allocation: AllocationDetails
    # Null when no whole month since 01 Sep 2026 has ended.
    averages: SpendingAverages | None


class MonthVsActual(_Response):
    month: dt.date
    is_partial: bool
    spent_paise: int
    # Against the month's own budget. Null if it had none.
    overall: UsageDetails | None


class BudgetVsActual(BaseModel):
    # Up to 6 months ending with the chosen one, oldest first, none before Sep 2026.
    months: list[MonthVsActual]
    # The chosen month's category budgets, most used first.
    categories: list[CategoryBudgetDetails]
