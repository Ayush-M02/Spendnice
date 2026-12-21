"""The Wallet View's money figures."""

from hypothesis import given
from hypothesis import strategies as st

from spendnice.modules.categories import CATEGORIES_BY_ID, TransactionType
from spendnice.modules.wallet.domain.category_detail import CategoryFigures, category_figures
from spendnice.modules.wallet.domain.kpis import (
    SAVINGS_CATEGORY_ID,
    CategorySpend,
    Flow,
    change_tenths,
    flow_of,
    kpis,
    spend_by_category,
)

amounts = st.integers(min_value=0, max_value=10**14)
flows = st.builds(Flow, income=amounts, expenses=amounts, saved=amounts)


def test_the_savings_category_is_a_transfer_in_the_registry() -> None:
    assert CATEGORIES_BY_ID[SAVINGS_CATEGORY_ID].type is TransactionType.TRANSFER


def test_only_transfers_to_savings_change_the_figures() -> None:
    totals = [
        ("income", "salary", 60_000_00),
        ("income", "refund", 1_299_00),
        ("expense", "food", 450_50),
        ("expense", "rent", 12_000_00),
        ("transfer", "xsave", 15_000_00),
        ("transfer", "xcard", 8_420_00),
        ("transfer", "xcash", 2_000_00),
        ("transfer", "xself", 5_000_00),
    ]
    assert flow_of(totals) == Flow(income=61_299_00, expenses=12_450_50, saved=15_000_00)


def test_the_balance_carries_on_from_before_the_period() -> None:
    result = kpis(
        before=Flow(income=60_000_00, expenses=20_000_00, saved=10_000_00),
        during=Flow(income=60_000_00, expenses=25_000_00, saved=15_000_00),
    )
    assert result.starting_amount_paise == 30_000_00
    assert result.total_expenses_paise == 25_000_00
    assert result.available_balance_paise == 50_000_00
    assert result.spend_split.available_paise == 50_000_00


def test_an_overspent_balance_is_negative_but_its_bar_is_empty() -> None:
    result = kpis(before=Flow(0, 0, 0), during=Flow(income=100, expenses=250, saved=0))
    assert result.available_balance_paise == -150
    assert result.spend_split.available_paise == 0


@given(before=flows, during=flows)
def test_the_tooltip_formula_always_adds_up(before: Flow, during: Flow) -> None:
    result = kpis(before=before, during=during)
    assert result.available_balance_paise == (
        result.starting_amount_paise
        + result.income_paise
        - result.total_expenses_paise
        - result.saved_paise
    )
    assert result.spend_split.available_paise >= 0


def test_changes_are_tenths_of_a_percent() -> None:
    assert change_tenths(112_50, 100_00) == 125
    assert change_tenths(50_00, 100_00) == -500
    assert change_tenths(1, 3) == -667
    # From a debt towards zero is up.
    assert change_tenths(-50_00, -100_00) == 500
    assert change_tenths(100_00, 0) is None


def test_categories_keep_the_fixed_order_and_skip_those_without_spending() -> None:
    spent = {"food": 250, "groc": 0, "rent": 125, "oth": 625}
    assert spend_by_category(spent, order=("rent", "food", "groc", "oth")) == [
        CategorySpend("rent", 125, 125),
        CategorySpend("food", 250, 250),
        CategorySpend("oth", 625, 625),
    ]
    assert spend_by_category({}, order=("rent",)) == []


def test_a_category_is_measured_against_all_spending() -> None:
    spent = {"food": 300, "rent": 700}
    assert category_figures("food", spent=spent, spent_earlier={"food": 400}) == (
        CategoryFigures(amount_paise=300, share_tenths=300, change_paise=-100)
    )


def test_a_category_with_nothing_to_compare() -> None:
    assert category_figures("food", spent={"food": 300}, spent_earlier={"rent": 5}) == (
        CategoryFigures(amount_paise=300, share_tenths=1000, change_paise=None)
    )
    assert category_figures("food", spent={}, spent_earlier={}) == CategoryFigures(0, 0, None)
