"""The Wallet View's money figures (DATA_MODEL.md §4.2)."""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Final

from spendnice.core.money import Paise, mul_ratio

# Money moved here leaves the balance. Every other transfer stays between the user's own pots.
SAVINGS_CATEGORY_ID: Final = "xsave"

_TENTHS_OF_A_PERCENT = 1000


@dataclass(frozen=True, slots=True)
class Flow:
    """What came in, went out and was put away over some days."""

    income: Paise
    expenses: Paise
    saved: Paise

    @property
    def net(self) -> Paise:
        return self.income - self.expenses - self.saved


@dataclass(frozen=True, slots=True)
class SpendSplit:
    """The bar under Available balance. It cannot show less than nothing."""

    spent_paise: Paise
    saved_paise: Paise
    available_paise: Paise


@dataclass(frozen=True, slots=True)
class Kpis:
    starting_amount_paise: Paise
    income_paise: Paise
    total_expenses_paise: Paise
    saved_paise: Paise
    available_balance_paise: Paise
    spend_split: SpendSplit


@dataclass(frozen=True, slots=True)
class CategorySpend:
    category_id: str
    amount_paise: Paise
    share_tenths: int


def flow_of(totals: Iterable[tuple[str, str, Paise]]) -> Flow:
    """Add up (type, category id, amount) totals."""
    income = expenses = saved = 0
    for type_, category_id, amount in totals:
        if type_ == "income":
            income += amount
        elif type_ == "expense":
            expenses += amount
        elif category_id == SAVINGS_CATEGORY_ID:
            saved += amount
    return Flow(income=income, expenses=expenses, saved=saved)


def kpis(*, before: Flow, during: Flow) -> Kpis:
    """Return the figures for a period, given everything recorded before it and during it."""
    available = before.net + during.net
    return Kpis(
        starting_amount_paise=before.net,
        income_paise=during.income,
        total_expenses_paise=during.expenses,
        saved_paise=during.saved,
        available_balance_paise=available,
        spend_split=SpendSplit(
            spent_paise=during.expenses,
            saved_paise=during.saved,
            available_paise=max(0, available),
        ),
    )


def change_tenths(now: Paise, earlier: Paise) -> int | None:
    """Return the change in tenths of a percent (125 is 12.5%), or None from nothing."""
    if earlier == 0:
        return None
    return mul_ratio(now - earlier, _TENTHS_OF_A_PERCENT, abs(earlier))


def share_tenths(part: Paise, whole: Paise) -> int:
    """Return a part of a total in tenths of a percent."""
    return mul_ratio(part, _TENTHS_OF_A_PERCENT, whole) if whole else 0


def spend_by_category(spent: Mapping[str, Paise], *, order: Sequence[str]) -> list[CategorySpend]:
    """Return the categories with spending, in the registry's fixed order and never by rank."""
    total = sum(spent.values())
    return [
        CategorySpend(id_, spent[id_], share_tenths(spent[id_], total))
        for id_ in order
        if spent.get(id_)
    ]
