"""What a transaction write just set off (DATA_MODEL.md §4.5)."""

from collections.abc import Mapping
from typing import Final

from spendnice.core.money import Paise, format_inr
from spendnice.modules.alerts.domain.engine import Level


def risen(before: Mapping[str, Level], after: Mapping[str, Level]) -> list[str]:
    """Return the budgets whose spending rose to near or over, in the order of `after`.

    Levels, not states: a budget that was already `repeat` at 85% still reports going over.
    """
    return [
        key
        for key, now in after.items()
        if now is not Level.UNDER and now > before.get(key, Level.UNDER)
    ]


def is_large_expense(before: Paise | None, after: Paise | None, *, threshold: Paise) -> bool:
    """A write made an expense of at least the threshold that was not one before.

    `before` and `after` are the transaction's amount while it was a live expense, or None.
    """
    return after is not None and after >= threshold and (before is None or before < threshold)


OVERALL_TITLES: Final = {
    Level.NEAR: "Overall budget at {p}%",
    Level.OVER: "You just crossed your overall budget",
}
CATEGORY_TITLES: Final = {
    Level.NEAR: "{name} budget at {p}%",
    Level.OVER: "{name} just crossed its budget",
}


def breach_title(name: str | None, level: Level, used_percent: int) -> str:
    """The toast's heading. `name` is the category's, or None for the overall budget."""
    if level is Level.UNDER:
        raise ValueError("only near or over is a breach")
    if name is None:
        return OVERALL_TITLES[level].format(p=used_percent)
    return CATEGORY_TITLES[level].format(name=name, p=used_percent)


def large_expense_copy(amount: Paise, category: str, threshold: Paise) -> tuple[str, str]:
    """The large expense toast's heading and text."""
    return (
        f"Large expense: {format_inr(amount)}",
        f"{format_inr(amount)} on {category}. You asked to hear about any single expense of"
        f" {format_inr(threshold)} or more.",
    )
