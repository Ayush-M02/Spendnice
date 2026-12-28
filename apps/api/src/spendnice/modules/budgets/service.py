"""Use cases for budgets."""

import datetime as dt
import uuid
from collections.abc import Mapping, Sequence
from fractions import Fraction

from sqlalchemy.ext.asyncio import AsyncSession

from spendnice.core.dates import month_range
from spendnice.core.errors import NotFoundError, ValidationError
from spendnice.core.live_sync import notify_user_changed
from spendnice.core.logging import get_logger
from spendnice.core.money import Paise
from spendnice.modules import profile, transactions
from spendnice.modules.budgets import repository
from spendnice.modules.budgets.domain.amount import (
    VS_ACTUAL_MONTHS,
    BudgetPeriod,
    MonthUsage,
    Usage,
    allocation,
    average_window,
    budget_for_month,
    monthly_average,
    usage,
)
from spendnice.modules.budgets.domain.history import (
    BudgetHistory,
    OverallChange,
    PeriodChange,
    categories_for_month,
    category_period_for_month,
    current_categories,
    overall_for_month,
)
from spendnice.modules.budgets.schemas import (
    AllocationDetails,
    BudgetOverview,
    BudgetSettingsDetails,
    BudgetVsActual,
    CategoryBudgetDetails,
    CategoryBudgetSaved,
    MonthDetails,
    MonthVsActual,
    OverallBudgetUpdate,
    SpendingAverage,
    SpendingAverages,
    UsageDetails,
)
from spendnice.modules.categories import CATEGORIES, CATEGORIES_BY_ID, TransactionType
from spendnice.modules.transactions import CategoryTotals
from spendnice.modules.wallet import (
    Period,
    PeriodChoice,
    PeriodMode,
    period_problem,
    resolve_period,
)

log = get_logger(__name__)

_EXPENSE_IDS = tuple(c.id for c in CATEGORIES if c.type is TransactionType.EXPENSE)
_ORDER = {category_id: index for index, category_id in enumerate(_EXPENSE_IDS)}


async def get_overview(
    session: AsyncSession, user_id: uuid.UUID, month: dt.date | None
) -> BudgetOverview:
    """Return the budgets, the spending and what is left for one month."""
    async with session.begin():
        today = await profile.today_for_user(session, user_id)
        span = resolve_month(month, today=today)
        history = await repository.find_history(session, user_id)
        window = average_window(today)
        ranges = [(span.date_from, span.date_to)]
        if window is not None:
            ranges.append((window.date_from, window.date_to))
        totals = await transactions.sum_by_category(session, user_id, ranges)
    spent = _spent_by_category(totals, 0)
    overall = _overall(history, span.date_from, sum(spent.values()))
    categories = sorted(
        _categories(history, span.date_from, spent),
        key=lambda c: (-c.usage.budget_paise, _ORDER[c.category_id]),
    )
    averages = None
    if window is not None:
        earlier = _spent_by_category(totals, 1)
        averages = SpendingAverages(
            date_from=window.date_from,
            date_to=window.date_to,
            categories=[
                SpendingAverage(
                    category_id=category_id,
                    average_paise=monthly_average(earlier.get(category_id, 0), window.months),
                )
                for category_id in _EXPENSE_IDS
            ],
        )
    split = allocation(
        overall.budget_paise if overall else None, [c.usage.budget_paise for c in categories]
    )
    return BudgetOverview(
        month=MonthDetails(
            month=span.date_from,
            date_to=span.date_to,
            is_partial=span.is_partial,
            earlier_month=span.earlier_from,
            later_month=span.later_from,
        ),
        settings=_settings(history),
        spent_paise=sum(spent.values()),
        overall=_usage(overall),
        category_period=category_period_for_month(history.category_period, span.date_from),
        categories=categories,
        allocation=AllocationDetails.model_validate(split),
        averages=averages,
    )


async def get_vs_actual(
    session: AsyncSession, user_id: uuid.UUID, month: dt.date | None
) -> BudgetVsActual:
    """Return the overall budget against spending for recent months, and each category's for
    the chosen month."""
    async with session.begin():
        today = await profile.today_for_user(session, user_id)
        spans = [resolve_month(month, today=today)]
        while len(spans) < VS_ACTUAL_MONTHS and spans[0].earlier_from is not None:
            spans.insert(0, resolve_month(spans[0].earlier_from, today=today))
        history = await repository.find_history(session, user_id)
        totals = await transactions.sum_by_category(
            session, user_id, [(s.date_from, s.date_to) for s in spans]
        )
    months = []
    for index, span in enumerate(spans):
        spent = sum(_spent_by_category(totals, index).values())
        months.append(
            MonthVsActual(
                month=span.date_from,
                is_partial=span.is_partial,
                spent_paise=spent,
                overall=_usage(_overall(history, span.date_from, spent)),
            )
        )
    categories = sorted(
        _categories(history, spans[-1].date_from, _spent_by_category(totals, len(spans) - 1)),
        key=lambda c: (
            -Fraction(c.usage.spent_paise, c.usage.budget_paise),
            _ORDER[c.category_id],
        ),
    )
    return BudgetVsActual(months=months, categories=categories)


async def month_usage(
    session: AsyncSession, user_id: uuid.UUID, months: Sequence[dt.date], *, today: dt.date
) -> list[MonthUsage]:
    """Each month's budgets, as saved by its end, against its spending as far as today.

    Runs in the caller's database transaction, so a write can compare before and after.
    """
    history = await repository.find_history(session, user_id)
    ranges = [(month, min(month_range(month)[1], today)) for month in months]
    totals = await transactions.sum_by_category(session, user_id, ranges)
    result = []
    for index, month in enumerate(months):
        spent = _spent_by_category(totals, index)
        result.append(
            MonthUsage(
                month=month,
                overall=_overall(history, month, sum(spent.values())),
                categories=_category_usage(history, month, spent),
            )
        )
    return result


async def save_overall(
    session: AsyncSession, user_id: uuid.UUID, request: OverallBudgetUpdate
) -> BudgetSettingsDetails:
    """Set the overall budget from today. Saving what is already set changes nothing."""
    async with session.begin():
        today = await profile.today_for_user(session, user_id)
        history = await repository.find_history(session, user_id)
        latest = history.overall[-1] if history.overall else None
        wanted = (request.amount, request.period, request.start_date)
        changed = latest is None or wanted != (
            latest.amount_paise,
            latest.period,
            latest.start_date,
        )
        if changed:
            await repository.save_overall(
                session,
                user_id,
                OverallChange(
                    effective_on=today,
                    amount_paise=request.amount,
                    period=request.period,
                    start_date=request.start_date,
                ),
            )
            await notify_user_changed(session, user_id)
            history = await repository.find_history(session, user_id)
    if changed:
        log.info("budgets.overall_saved")
    return _settings(history)


async def save_category_period(
    session: AsyncSession, user_id: uuid.UUID, period: BudgetPeriod
) -> BudgetSettingsDetails:
    """Set, from today, the period every category budget is for. Amounts stay as entered."""
    async with session.begin():
        today = await profile.today_for_user(session, user_id)
        history = await repository.find_history(session, user_id)
        changed = _current_period(history) is not period
        if changed:
            await repository.save_category_period(
                session, user_id, PeriodChange(effective_on=today, period=period)
            )
            await notify_user_changed(session, user_id)
            history = await repository.find_history(session, user_id)
    if changed:
        log.info("budgets.category_period_saved")
    return _settings(history)


async def save_category(
    session: AsyncSession, user_id: uuid.UUID, category_id: str, amount: Paise
) -> CategoryBudgetSaved:
    """Add or change an expense category's budget, from today."""
    _check_expense_category(category_id)
    async with session.begin():
        today = await profile.today_for_user(session, user_id)
        history = await repository.find_history(session, user_id)
        changed = current_categories(history).get(category_id) != amount
        if changed:
            await repository.save_category_budget(
                session, user_id, category_id, effective_on=today, amount=amount
            )
            await notify_user_changed(session, user_id)
    if changed:
        log.info("budgets.category_saved", category_id=category_id)
    return CategoryBudgetSaved(category_id=category_id, amount_paise=amount)


async def delete_category(session: AsyncSession, user_id: uuid.UUID, category_id: str) -> None:
    """Remove a category's budget from today. Earlier months keep it."""
    _check_expense_category(category_id)
    async with session.begin():
        today = await profile.today_for_user(session, user_id)
        history = await repository.find_history(session, user_id)
        if category_id not in current_categories(history):
            raise NotFoundError("no budget for this category")
        await repository.save_category_budget(
            session, user_id, category_id, effective_on=today, amount=None
        )
        await notify_user_changed(session, user_id)
    log.info("budgets.category_deleted", category_id=category_id)


def _check_expense_category(category_id: str) -> None:
    category = CATEGORIES_BY_ID.get(category_id)
    if category is None or category.type is not TransactionType.EXPENSE:
        raise NotFoundError("no such expense category")


def resolve_month(month: dt.date | None, *, today: dt.date) -> Period:
    """Return a month's days, as the Wallet View's month filter has them, or refuse it."""
    choice = PeriodChoice(mode=PeriodMode.MONTH, month=month)
    problems = period_problem(choice, today=today)
    if problems:
        # The wallet names its parameter `m`.
        raise ValidationError("month refused", field_errors={"month": problems["m"]})
    return resolve_period(choice, today=today)


def _spent_by_category(totals: Sequence[CategoryTotals], index: int) -> dict[str, Paise]:
    return {
        row.category_id: row.sums[index]
        for row in totals
        if row.type is TransactionType.EXPENSE and row.sums[index]
    }


def _overall(history: BudgetHistory, month: dt.date, spent: Paise) -> Usage | None:
    budget = overall_for_month(history.overall, month)
    if budget is None:
        return None
    return usage(budget_for_month(budget.amount_paise, budget.period, month), spent)


def _categories(
    history: BudgetHistory, month: dt.date, spent: Mapping[str, Paise]
) -> list[CategoryBudgetDetails]:
    amounts = categories_for_month(history, month)
    return [
        CategoryBudgetDetails(
            category_id=category_id,
            amount_paise=amounts[category_id],
            usage=UsageDetails.model_validate(figures),
        )
        for category_id, figures in _category_usage(history, month, spent).items()
    ]


def _category_usage(
    history: BudgetHistory, month: dt.date, spent: Mapping[str, Paise]
) -> dict[str, Usage]:
    period = category_period_for_month(history.category_period, month)
    return {
        category_id: usage(budget_for_month(amount, period, month), spent.get(category_id, 0))
        for category_id, amount in categories_for_month(history, month).items()
    }


def _usage(figures: Usage | None) -> UsageDetails | None:
    return None if figures is None else UsageDetails.model_validate(figures)


def _current_period(history: BudgetHistory) -> BudgetPeriod:
    return history.category_period[-1].period if history.category_period else BudgetPeriod.MONTHLY


def _settings(history: BudgetHistory) -> BudgetSettingsDetails:
    """What is set now: the latest change of each."""
    latest = history.overall[-1] if history.overall else None
    amounts = current_categories(history)
    return BudgetSettingsDetails(
        overall_amount_paise=latest.amount_paise if latest else None,
        overall_period=latest.period if latest else BudgetPeriod.MONTHLY,
        overall_start_date=latest.start_date if latest else None,
        category_period=_current_period(history),
        category_budgets=[
            CategoryBudgetSaved(category_id=category_id, amount_paise=amounts[category_id])
            for category_id in _EXPENSE_IDS
            if category_id in amounts
        ],
    )


async def budget_history(session: AsyncSession, user_id: uuid.UUID) -> BudgetHistory:
    """Return every budget change the user saved, oldest first, for Export my data."""
    async with session.begin():
        return await repository.find_history(session, user_id)
