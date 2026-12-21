"""Use cases for the Wallet View. Everything here only reads."""

import datetime as dt
import uuid
from collections.abc import Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from spendnice.core.errors import NotFoundError, ValidationError
from spendnice.core.limits import CATEGORY_DETAIL_TRANSACTIONS
from spendnice.core.money import Paise
from spendnice.modules import profile, transactions
from spendnice.modules.categories import CATEGORIES, CATEGORIES_BY_ID, TransactionType
from spendnice.modules.transactions import CategoryTotals, TransactionFilters
from spendnice.modules.wallet.domain.category_detail import category_figures
from spendnice.modules.wallet.domain.kpis import (
    Flow,
    change_tenths,
    flow_of,
    kpis,
    spend_by_category,
)
from spendnice.modules.wallet.domain.period import (
    Period,
    PeriodChoice,
    period_problem,
    previous_range,
    resolve_period,
)
from spendnice.modules.wallet.schemas import (
    CategoryDetail,
    CategorySpendDetails,
    ComparisonDetails,
    DateRangeDetails,
    KpiDetails,
    PeriodDetails,
    WalletSummary,
)

_CATEGORY_ORDER = tuple(category.id for category in CATEGORIES)


async def get_summary(
    session: AsyncSession, user_id: uuid.UUID, choice: PeriodChoice
) -> WalletSummary:
    """Return every figure on the Wallet View for one period."""
    async with session.begin():
        today = await profile.today_for_user(session, user_id)
        period = _resolve(choice, today=today)
        earlier = previous_range(period)
        # One query, so a write in between can never leave the figures disagreeing.
        totals = await transactions.sum_by_category(
            session,
            user_id,
            [
                _everything_before(period.date_from),
                (period.date_from, period.date_to),
                _everything_before(earlier.date_from),
                (earlier.date_from, earlier.date_to),
            ],
        )
    before, during, before_earlier, during_earlier = (_flow(totals, i) for i in range(4))
    first = min((row.first_date for row in totals), default=None)
    figures = kpis(before=before, during=during)
    comparison = None
    if first is not None and first <= earlier.date_to:
        comparison = ComparisonDetails(
            date_from=earlier.date_from,
            date_to=earlier.date_to,
            starting_amount_change_tenths=change_tenths(before.net, before_earlier.net),
            total_expenses_change_tenths=change_tenths(during.expenses, during_earlier.expenses),
        )
    return WalletSummary(
        today=today,
        first_transaction_date=first,
        transactions_recorded=sum(row.count for row in totals),
        period=PeriodDetails.model_validate(period),
        kpis=KpiDetails.model_validate(figures),
        comparison=comparison,
        categories=[
            CategorySpendDetails.model_validate(spend)
            for spend in spend_by_category(_spent(totals, 1), order=_CATEGORY_ORDER)
        ],
    )


async def get_category(
    session: AsyncSession, user_id: uuid.UUID, category_id: str, choice: PeriodChoice
) -> CategoryDetail:
    """Return one expense category's figures and newest transactions for a period."""
    category = CATEGORIES_BY_ID.get(category_id)
    if category is None or category.type is not TransactionType.EXPENSE:
        raise NotFoundError("no such expense category")
    async with session.begin():
        today = await profile.today_for_user(session, user_id)
        period = _resolve(choice, today=today)
        earlier = previous_range(period)
        totals = await transactions.sum_by_category(
            session,
            user_id,
            [(period.date_from, period.date_to), (earlier.date_from, earlier.date_to)],
        )
        page = await transactions.find_page(
            session,
            user_id,
            TransactionFilters(
                category_id=category_id,
                date_from=period.date_from,
                date_to=period.date_to,
                page_size=CATEGORY_DETAIL_TRANSACTIONS,
            ),
        )
    figures = category_figures(
        category_id, spent=_spent(totals, 0), spent_earlier=_spent(totals, 1)
    )
    return CategoryDetail(
        category_id=category_id,
        period=PeriodDetails.model_validate(period),
        amount_paise=figures.amount_paise,
        share_tenths=figures.share_tenths,
        change_paise=figures.change_paise,
        compared_with=DateRangeDetails.model_validate(earlier),
        transaction_count=page.total,
        transactions=page.items,
    )


def _resolve(choice: PeriodChoice, *, today: dt.date) -> Period:
    problems = period_problem(choice, today=today)
    if problems:
        raise ValidationError("period refused", field_errors=problems)
    return resolve_period(choice, today=today)


def _everything_before(day: dt.date) -> tuple[dt.date, dt.date]:
    return dt.date.min, day - dt.timedelta(days=1)


def _flow(totals: Sequence[CategoryTotals], index: int) -> Flow:
    return flow_of((row.type, row.category_id, row.sums[index]) for row in totals)


def _spent(totals: Sequence[CategoryTotals], index: int) -> dict[str, Paise]:
    return {
        row.category_id: row.sums[index] for row in totals if row.type is TransactionType.EXPENSE
    }
