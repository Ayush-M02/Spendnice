"""The figures shown when a slice of the donut is selected."""

from collections.abc import Mapping
from dataclasses import dataclass

from spendnice.core.money import Paise
from spendnice.modules.wallet.domain.kpis import share_tenths


@dataclass(frozen=True, slots=True)
class CategoryFigures:
    amount_paise: Paise
    share_tenths: int
    # None when nothing was spent on it in the earlier days, so there is nothing to compare.
    change_paise: Paise | None


def category_figures(
    category_id: str, *, spent: Mapping[str, Paise], spent_earlier: Mapping[str, Paise]
) -> CategoryFigures:
    """Return one category's figures from what was spent on every category."""
    amount = spent.get(category_id, 0)
    earlier = spent_earlier.get(category_id, 0)
    return CategoryFigures(
        amount_paise=amount,
        share_tenths=share_tenths(amount, sum(spent.values())),
        change_paise=amount - earlier if earlier else None,
    )
