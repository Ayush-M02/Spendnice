"""Request and response shapes for the Wallet View."""

import datetime as dt
import re
from typing import Annotated

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, WithJsonSchema

from spendnice.core.errors import FieldMessage
from spendnice.modules.transactions import TransactionDetails
from spendnice.modules.wallet.domain.period import PeriodChoice, PeriodMode

_MONTH_PATTERN = r"^[0-9]{4}-(0[1-9]|1[0-2])$"


def _month(value: object) -> object:
    if not isinstance(value, str) or re.fullmatch(_MONTH_PATTERN, value) is None:
        raise ValueError(FieldMessage.DATE_MISSING)
    return f"{value}-01"


# "2026-12", as the first day of that month.
type Month = Annotated[
    dt.date,
    BeforeValidator(_month),
    WithJsonSchema({"type": "string", "pattern": _MONTH_PATTERN, "examples": ["2026-12"]}),
]


class PeriodQuery(BaseModel):
    """The same parameters as the page's URL. Those the mode does not use are ignored."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    mode: PeriodMode = PeriodMode.MONTH
    m: Month | None = Field(default=None, description="The month. The current one if left out.")
    date_from: dt.date | None = Field(
        default=None,
        alias="from",
        description="Any day of the week (this week if left out), or a custom period's first day.",
    )
    date_to: dt.date | None = Field(
        default=None, alias="to", description="A custom period's last day."
    )

    def choice(self) -> PeriodChoice:
        return PeriodChoice(
            mode=self.mode, month=self.m, date_from=self.date_from, date_to=self.date_to
        )


class _Response(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class DateRangeDetails(_Response):
    date_from: dt.date
    date_to: dt.date


class PeriodDetails(DateRangeDetails):
    mode: PeriodMode
    # The month or week is not over: `date_to` is today.
    is_partial: bool
    # Where the arrows go: the first day of that month or week. Null disables the arrow.
    earlier_from: dt.date | None
    later_from: dt.date | None


class SpendSplitDetails(_Response):
    spent_paise: int
    saved_paise: int
    # Never below zero, unlike the balance.
    available_paise: int


class KpiDetails(_Response):
    # Starting amount + income - expenses - saved = available balance.
    starting_amount_paise: int
    income_paise: int
    total_expenses_paise: int
    saved_paise: int
    available_balance_paise: int
    spend_split: SpendSplitDetails


class CategorySpendDetails(_Response):
    category_id: str
    amount_paise: int
    # Tenths of a percent of all spending: 125 is 12.5%.
    share_tenths: int


class ComparisonDetails(DateRangeDetails):
    """The earlier days compared with. Changes are in tenths of a percent: 125 is up 12.5%.

    A change is null when the earlier figure was zero.
    """

    starting_amount_change_tenths: int | None
    total_expenses_change_tenths: int | None


class WalletSummary(BaseModel):
    # The user's own today, and the limits for a custom period's dates.
    today: dt.date
    # Null until something is recorded, which is when the page shows its empty state.
    first_transaction_date: dt.date | None
    transactions_recorded: int
    period: PeriodDetails
    kpis: KpiDetails
    # Null when nothing was recorded that early.
    comparison: ComparisonDetails | None
    # Those with spending, in the fixed category order.
    categories: list[CategorySpendDetails]


class CategoryDetail(BaseModel):
    category_id: str
    period: PeriodDetails
    amount_paise: int
    # Tenths of a percent of all spending: 125 is 12.5%.
    share_tenths: int
    # Null when nothing was spent on it in those earlier days.
    change_paise: int | None
    compared_with: DateRangeDetails
    transaction_count: int
    # The newest few. The Transactions card lists them all.
    transactions: list[TransactionDetails]
