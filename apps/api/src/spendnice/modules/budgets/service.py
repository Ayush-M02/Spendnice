"""Use cases for budgets."""

import datetime as dt
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import asdict
from fractions import Fraction

from sqlalchemy.ext.asyncio import AsyncSession

from spendnice.core.errors import NotFoundError, ValidationError
from spendnice.core.live_sync import notify_user_changed
from spendnice.core.logging import get_logger
from spendnice.core.money import Paise
from spendnice.modules import profile, transactions
from spendnice.modules.budgets import repository
from spendnice.modules.budgets.domain.amount import (
    VS_ACTUAL_MONTHS,
    BudgetPeriod,
    Usage,
    allocation,
    average_window,
    budget_for_month,
    monthly_average,
    usage,
)
from spendnice.modules.budgets.repository import DEFAULT_SETTINGS, Settings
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
        span = _month(month, today=today)
        settings = await repository.find_settings(session, user_id) or DEFAULT_SETTINGS
        amounts = await repository.find_category_budgets(session, user_id)
        window = average_window(today)
        ranges = [(span.date_from, span.date_to)]
        if window is not None:
            ranges.append((window.date_from, window.date_to))
        totals = await transactions.sum_by_category(session, user_id, ranges)
    spent = _spent_by_category(totals, 0)
    overall = _overall(settings, span.date_from, sum(spent.values()))
    categories = sorted(
        _categories(settings, amounts, span.date_from, spent),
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
        settings=_settings(settings),
        spent_paise=sum(spent.values()),
        overall=_usage(overall),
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
        spans = [_month(month, today=today)]
        while len(spans) < VS_ACTUAL_MONTHS and spans[0].earlier_from is not None:
            spans.insert(0, _month(spans[0].earlier_from, today=today))
        settings = await repository.find_settings(session, user_id) or DEFAULT_SETTINGS
        amounts = await repository.find_category_budgets(session, user_id)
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
                overall=_usage(_overall(settings, span.date_from, spent)),
            )
        )
    categories = sorted(
        _categories(
            settings, amounts, spans[-1].date_from, _spent_by_category(totals, len(spans) - 1)
        ),
        key=lambda c: (
            -Fraction(c.usage.spent_paise, c.usage.budget_paise),
            _ORDER[c.category_id],
        ),
    )
    return BudgetVsActual(months=months, categories=categories)


async def save_overall(
    session: AsyncSession, user_id: uuid.UUID, request: OverallBudgetUpdate
) -> BudgetSettingsDetails:
    """Set the overall budget. Saving what is already saved changes nothing."""
    async with session.begin():
        current = await repository.find_settings(session, user_id, lock=True)
        wanted = (request.amount, request.period, request.start_date)
        if current is not None and wanted == (
            current.overall_amount_paise,
            current.overall_period,
            current.overall_start_date,
        ):
            return _settings(current)
        saved = await repository.save_overall(
            session,
            user_id,
            amount=request.amount,
            period=request.period,
            start_date=request.start_date,
        )
        await notify_user_changed(session, user_id)
    log.info("budgets.overall_saved")
    return _settings(saved)


async def save_category_period(
    session: AsyncSession, user_id: uuid.UUID, period: BudgetPeriod
) -> BudgetSettingsDetails:
    """Set the period every category budget is for. The amounts stay as entered."""
    async with session.begin():
        current = await repository.find_settings(session, user_id, lock=True)
        if current is not None and current.category_period is period:
            return _settings(current)
        saved = await repository.save_category_period(session, user_id, period)
        await notify_user_changed(session, user_id)
    log.info("budgets.category_period_saved")
    return _settings(saved)


async def save_category(
    session: AsyncSession, user_id: uuid.UUID, category_id: str, amount: Paise
) -> CategoryBudgetSaved:
    """Add or change an expense category's budget."""
    _check_expense_category(category_id)
    async with session.begin():
        changed = await repository.save_category_budget(session, user_id, category_id, amount)
        if changed:
            await notify_user_changed(session, user_id)
    if changed:
        log.info("budgets.category_saved", category_id=category_id)
    return CategoryBudgetSaved(category_id=category_id, amount_paise=amount)


async def delete_category(session: AsyncSession, user_id: uuid.UUID, category_id: str) -> None:
    """Remove a category's budget."""
    _check_expense_category(category_id)
    async with session.begin():
        if not await repository.delete_category_budget(session, user_id, category_id):
            raise NotFoundError("no budget for this category")
        await notify_user_changed(session, user_id)
    log.info("budgets.category_deleted", category_id=category_id)


def _check_expense_category(category_id: str) -> None:
    category = CATEGORIES_BY_ID.get(category_id)
    if category is None or category.type is not TransactionType.EXPENSE:
        raise NotFoundError("no such expense category")


def _month(month: dt.date | None, *, today: dt.date) -> Period:
    """Return a month's days, as the Wallet View's month filter has them."""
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


def _overall(settings: Settings, month: dt.date, spent: Paise) -> Usage | None:
    if settings.overall_amount_paise is None:
        return None
    budget = budget_for_month(settings.overall_amount_paise, settings.overall_period, month)
    return usage(budget, spent)


def _categories(
    settings: Settings,
    amounts: Mapping[str, Paise],
    month: dt.date,
    spent: Mapping[str, Paise],
) -> list[CategoryBudgetDetails]:
    return [
        CategoryBudgetDetails(
            category_id=category_id,
            amount_paise=amount,
            usage=UsageDetails.model_validate(
                usage(
                    budget_for_month(amount, settings.category_period, month),
                    spent.get(category_id, 0),
                )
            ),
        )
        for category_id, amount in amounts.items()
    ]


def _usage(figures: Usage | None) -> UsageDetails | None:
    return None if figures is None else UsageDetails.model_validate(figures)


def _settings(settings: Settings) -> BudgetSettingsDetails:
    return BudgetSettingsDetails(**asdict(settings))
