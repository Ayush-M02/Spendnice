"""The registry's own rules (DATA_MODEL.md §3)."""

from collections import Counter

from spendnice.modules.categories import CATEGORIES, CATEGORIES_BY_ID, TransactionType


def test_ids_are_unique() -> None:
    assert len(CATEGORIES_BY_ID) == len(CATEGORIES) == 19


def test_counts_by_type() -> None:
    assert Counter(category.type for category in CATEGORIES) == {
        TransactionType.EXPENSE: 10,
        TransactionType.INCOME: 5,
        TransactionType.TRANSFER: 4,
    }


def test_only_expenses_have_colours_and_count_as_essential() -> None:
    for category in CATEGORIES:
        is_expense = category.type is TransactionType.EXPENSE
        assert (category.color_token == f"cat-{category.id}") is is_expense
        assert category.is_essential is False or is_expense


def test_essentials_match_the_spec() -> None:
    essentials = {category.id for category in CATEGORIES if category.is_essential}
    assert essentials == {"rent", "groc", "trans", "util", "health", "edu"}


def test_the_order_is_fixed() -> None:
    assert [category.id for category in CATEGORIES][:10] == [
        "rent", "food", "groc", "shop", "trans", "util", "ent", "health", "edu", "oth",
    ]  # fmt: skip
    assert [category.sort_order for category in CATEGORIES] == list(range(1, 20))
