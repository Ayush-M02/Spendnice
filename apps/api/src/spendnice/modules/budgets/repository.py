"""Queries for budget changes. Saves add the day's change, or replace it if one exists."""

import datetime as dt
import uuid
from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from spendnice.core.money import Paise
from spendnice.modules.budgets.domain.history import (
    BudgetHistory,
    CategoryChange,
    OverallChange,
    PeriodChange,
)
from spendnice.modules.budgets.models import (
    CategoryBudgetChange,
    CategoryPeriodChange,
    OverallBudgetChange,
)


async def find_history(session: AsyncSession, user_id: uuid.UUID) -> BudgetHistory:
    """Return every budget change the user has saved, oldest first."""
    # Columns, not entities: a save in the same session must not be read back from stale
    # objects in the identity map.
    overall = await session.execute(
        select(
            OverallBudgetChange.effective_on,
            OverallBudgetChange.amount_paise,
            OverallBudgetChange.period,
            OverallBudgetChange.start_date,
        )
        .where(OverallBudgetChange.user_id == user_id)
        .order_by(OverallBudgetChange.effective_on)
    )
    periods = await session.execute(
        select(CategoryPeriodChange.effective_on, CategoryPeriodChange.period)
        .where(CategoryPeriodChange.user_id == user_id)
        .order_by(CategoryPeriodChange.effective_on)
    )
    categories = await session.execute(
        select(
            CategoryBudgetChange.category_id,
            CategoryBudgetChange.effective_on,
            CategoryBudgetChange.amount_paise,
        )
        .where(CategoryBudgetChange.user_id == user_id)
        .order_by(CategoryBudgetChange.effective_on)
    )
    by_category: defaultdict[str, list[CategoryChange]] = defaultdict(list)
    for category_id, effective_on, amount in categories:
        by_category[category_id].append(CategoryChange(effective_on, amount))
    return BudgetHistory(
        overall=[OverallChange(*row) for row in overall],
        category_period=[PeriodChange(*row) for row in periods],
        categories=dict(by_category),
    )


async def save_overall(session: AsyncSession, user_id: uuid.UUID, change: OverallChange) -> None:
    values = {
        "amount_paise": change.amount_paise,
        "period": change.period,
        "start_date": change.start_date,
    }
    await session.execute(
        insert(OverallBudgetChange)
        .values(user_id=user_id, effective_on=change.effective_on, **values)
        .on_conflict_do_update(
            index_elements=[OverallBudgetChange.user_id, OverallBudgetChange.effective_on],
            set_=values,
        )
    )


async def save_category_period(
    session: AsyncSession, user_id: uuid.UUID, change: PeriodChange
) -> None:
    await session.execute(
        insert(CategoryPeriodChange)
        .values(user_id=user_id, effective_on=change.effective_on, period=change.period)
        .on_conflict_do_update(
            index_elements=[CategoryPeriodChange.user_id, CategoryPeriodChange.effective_on],
            set_={"period": change.period},
        )
    )


async def save_category_budget(
    session: AsyncSession,
    user_id: uuid.UUID,
    category_id: str,
    *,
    effective_on: dt.date,
    amount: Paise | None,
) -> None:
    """Set a category's budget from that day on. `None` removes it."""
    await session.execute(
        insert(CategoryBudgetChange)
        .values(
            user_id=user_id,
            category_id=category_id,
            effective_on=effective_on,
            amount_paise=amount,
        )
        .on_conflict_do_update(
            index_elements=[
                CategoryBudgetChange.user_id,
                CategoryBudgetChange.category_id,
                CategoryBudgetChange.effective_on,
            ],
            set_={"amount_paise": amount},
        )
    )
