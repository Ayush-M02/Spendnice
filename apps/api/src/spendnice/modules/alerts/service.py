"""Use cases for budget alerts: the month's alerts, and what a transaction save set off."""

import datetime as dt
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

from sqlalchemy.ext.asyncio import AsyncSession

from spendnice.core.dates import add_months
from spendnice.core.limits import EARLIEST_TRANSACTION_DATE
from spendnice.modules import budgets, preferences, profile
from spendnice.modules.alerts.domain.breach import (
    breach_title,
    is_large_expense,
    large_expense_copy,
    risen,
)
from spendnice.modules.alerts.domain.copy import OVERALL_NAME, AlertCopy, Facts, alert_copy
from spendnice.modules.alerts.domain.engine import (
    STATE_ORDER,
    AlertState,
    Assessment,
    Level,
    assess,
    level,
    month_days,
)
from spendnice.modules.alerts.schemas import AlertDetails, AlertsOverview
from spendnice.modules.categories import CATEGORIES, CATEGORIES_BY_ID
from spendnice.modules.transactions import (
    BudgetBreach,
    ExpenseChange,
    LargeExpenseAlert,
    SaveAlerts,
)

# Repeat looks back this many months.
_HISTORY_MONTHS: Final = 3
_OVERALL: Final = "overall"
_ORDER = {category.id: index for index, category in enumerate(CATEGORIES)}


@dataclass(frozen=True, slots=True)
class _Alert:
    key: str
    usage: budgets.Usage
    assessment: Assessment
    copy: AlertCopy
    months_compared: int

    @property
    def category_id(self) -> str | None:
        return None if self.key == _OVERALL else self.key


async def get_alerts(
    session: AsyncSession, user_id: uuid.UUID, month: dt.date | None
) -> AlertsOverview:
    """Return a month's budget alerts, most urgent first."""
    async with session.begin():
        today = await profile.today_for_user(session, user_id)
        chosen = budgets.resolve_month(month, today=today).date_from
        prefs = await preferences.read_preferences(session, user_id)
        alerts = (
            await _month_alerts(session, user_id, chosen, today, prefs.warn_threshold_pct)
            if prefs.alerts_enabled
            else []
        )
    return AlertsOverview(
        month=chosen,
        alerts_enabled=prefs.alerts_enabled,
        humour_enabled=prefs.humour_enabled,
        attention_count=sum(a.assessment.state is not AlertState.OK for a in alerts),
        alerts=[_details(alert) for alert in alerts],
    )


async def _month_alerts(
    session: AsyncSession,
    user_id: uuid.UUID,
    month: dt.date,
    today: dt.date,
    threshold_pct: int,
) -> list[_Alert]:
    earlier = [
        m
        for m in (add_months(month, -step) for step in range(_HISTORY_MONTHS, 0, -1))
        if m >= EARLIEST_TRANSACTION_DATE.replace(day=1)
    ]
    *history, now = await budgets.month_usage(session, user_id, [*earlier, month], today=today)
    days = month_days(month, today=today)
    lines: list[tuple[str, budgets.Usage, list[bool]]] = []
    if now.overall is not None:
        lines.append(
            (_OVERALL, now.overall, [bool(h.overall and h.overall.is_over) for h in history])
        )
    for category_id, figures in now.categories.items():
        was_over = [_over(h.categories.get(category_id)) for h in history]
        lines.append((category_id, figures, was_over))
    alerts = []
    for key, figures, was_over in lines:
        assessment = assess(
            budget=figures.budget_paise,
            spent=figures.spent_paise,
            history=was_over,
            threshold_pct=threshold_pct,
            days=days,
            is_overall=key == _OVERALL,
        )
        facts = Facts(
            name=OVERALL_NAME if key == _OVERALL else CATEGORIES_BY_ID[key].name,
            budget=figures.budget_paise,
            spent=figures.spent_paise,
            used_percent=figures.used_percent,
            days_left=days.left,
        )
        alerts.append(
            _Alert(
                key=key,
                usage=figures,
                assessment=assessment,
                copy=alert_copy(key, month, facts, assessment),
                months_compared=len(history),
            )
        )
    return sorted(alerts, key=_sort_key)


def _over(figures: budgets.Usage | None) -> bool:
    return figures is not None and figures.is_over


def _sort_key(alert: _Alert) -> tuple[int, int]:
    rank = STATE_ORDER.index(alert.assessment.state)
    return rank, -1 if alert.key == _OVERALL else _ORDER[alert.key]


def _details(alert: _Alert) -> AlertDetails:
    return AlertDetails(
        category_id=alert.category_id,
        state=alert.assessment.state,
        closed_near_miss=alert.assessment.closed_near_miss,
        humorous=alert.copy.humorous,
        serious=alert.copy.serious,
        budget_paise=alert.usage.budget_paise,
        spent_paise=alert.usage.spent_paise,
        left_paise=alert.usage.left_paise,
        used_percent=alert.usage.used_percent,
        is_over=alert.usage.is_over,
        months_over=alert.assessment.months_over,
        months_compared=alert.months_compared,
        projected_cross=alert.assessment.projected_cross,
    )


@dataclass(frozen=True, slots=True)
class _Before:
    today: dt.date
    prefs: preferences.PreferencesDetails
    levels: dict[str, Level]


class BudgetWatch:
    """What a transaction save set off: budgets it took to near or over this month, and a
    large expense. Implements `transactions.WriteWatch`."""

    async def before(self, session: AsyncSession, user_id: uuid.UUID) -> object:
        today = await profile.today_for_user(session, user_id)
        prefs = await preferences.read_preferences(session, user_id)
        levels = {}
        if prefs.alerts_enabled:
            levels = await _levels(session, user_id, today, prefs.warn_threshold_pct)
        return _Before(today=today, prefs=prefs, levels=levels)

    async def after(
        self, session: AsyncSession, user_id: uuid.UUID, before: object, change: ExpenseChange
    ) -> SaveAlerts:
        if not isinstance(before, _Before):
            raise TypeError("after() takes what before() returned")
        prefs = before.prefs
        breaches = []
        if prefs.alerts_enabled:
            threshold = prefs.warn_threshold_pct
            levels = await _levels(session, user_id, before.today, threshold)
            keys = set(risen(before.levels, levels))
            if keys:
                month = before.today.replace(day=1)
                alerts = await _month_alerts(session, user_id, month, before.today, threshold)
                breaches = [
                    _breach(alert, levels[alert.key], humour=prefs.humour_enabled)
                    for alert in alerts
                    if alert.key in keys
                ]
        large = None
        if prefs.large_expense_alert and is_large_expense(
            change.before_paise, change.after_paise, threshold=prefs.large_expense_paise
        ):
            amount = change.after_paise or 0
            title, message = large_expense_copy(
                amount, CATEGORIES_BY_ID[change.category_id].name, prefs.large_expense_paise
            )
            large = LargeExpenseAlert(
                amount_paise=amount,
                threshold_paise=prefs.large_expense_paise,
                title=title,
                message=message,
            )
        return SaveAlerts(breaches=breaches, large_expense=large)


async def _levels(
    session: AsyncSession, user_id: uuid.UUID, today: dt.date, threshold_pct: int
) -> dict[str, Level]:
    (now,) = await budgets.month_usage(session, user_id, [today.replace(day=1)], today=today)
    figures: Sequence[tuple[str, budgets.Usage]] = [
        *([(_OVERALL, now.overall)] if now.overall else []),
        *now.categories.items(),
    ]
    return {
        key: level(usage.budget_paise, usage.spent_paise, threshold_pct=threshold_pct)
        for key, usage in figures
    }


def _breach(alert: _Alert, reached: Level, *, humour: bool) -> BudgetBreach:
    state = alert.assessment.state
    if state not in (AlertState.NEAR, AlertState.OVER, AlertState.REPEAT):
        raise ValueError("a breach is near, over or repeat")
    name = None if alert.category_id is None else CATEGORIES_BY_ID[alert.category_id].name
    return BudgetBreach(
        category_id=alert.category_id,
        state=state.value,
        used_percent=alert.usage.used_percent,
        title=breach_title(name, reached, alert.usage.used_percent),
        message=alert.copy.humorous if humour else alert.copy.serious,
    )
