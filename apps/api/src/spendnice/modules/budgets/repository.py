"""Queries for budget settings and category budgets."""

import datetime as dt
import uuid
from dataclasses import dataclass

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from spendnice.core.money import Paise
from spendnice.modules.budgets.domain.amount import BudgetPeriod
from spendnice.modules.budgets.models import BudgetSettings, CategoryBudget


@dataclass(frozen=True, slots=True)
class Settings:
    overall_amount_paise: Paise | None
    overall_period: BudgetPeriod
    overall_start_date: dt.date | None
    category_period: BudgetPeriod


DEFAULT_SETTINGS = Settings(
    overall_amount_paise=None,
    overall_period=BudgetPeriod.MONTHLY,
    overall_start_date=None,
    category_period=BudgetPeriod.MONTHLY,
)


async def find_settings(
    session: AsyncSession, user_id: uuid.UUID, *, lock: bool = False
) -> Settings | None:
    """Return the saved settings. `lock` holds the row until the caller's transaction ends."""
    query = select(BudgetSettings).where(BudgetSettings.user_id == user_id)
    row = await session.scalar(query.with_for_update() if lock else query)
    if row is None:
        return None
    return Settings(
        overall_amount_paise=row.overall_amount_paise,
        overall_period=row.overall_period,
        overall_start_date=row.overall_start_date,
        category_period=row.category_period,
    )


async def save_settings(session: AsyncSession, user_id: uuid.UUID, settings: Settings) -> None:
    values = {
        "overall_amount_paise": settings.overall_amount_paise,
        "overall_period": settings.overall_period,
        "overall_start_date": settings.overall_start_date,
        "category_period": settings.category_period,
    }
    # Two first saves at once (two tabs) must not collide on the key.
    await session.execute(
        insert(BudgetSettings)
        .values(user_id=user_id, **values)
        .on_conflict_do_update(index_elements=[BudgetSettings.user_id], set_=values)
    )


async def find_category_budgets(session: AsyncSession, user_id: uuid.UUID) -> dict[str, Paise]:
    """Return each budgeted category's amount, as entered for the shared period."""
    rows = await session.execute(
        select(CategoryBudget.category_id, CategoryBudget.amount_paise).where(
            CategoryBudget.user_id == user_id
        )
    )
    return {category_id: amount for category_id, amount in rows}


async def save_category_budget(
    session: AsyncSession, user_id: uuid.UUID, category_id: str, amount: Paise
) -> bool:
    """Add or change a category's budget. Returns False if it already had this amount."""
    changed = await session.scalar(
        insert(CategoryBudget)
        .values(user_id=user_id, category_id=category_id, amount_paise=amount)
        .on_conflict_do_update(
            index_elements=[CategoryBudget.user_id, CategoryBudget.category_id],
            set_={"amount_paise": amount, "updated_at": func.now()},
            where=CategoryBudget.amount_paise != amount,
        )
        .returning(CategoryBudget.id)
    )
    return changed is not None


async def delete_category_budget(
    session: AsyncSession, user_id: uuid.UUID, category_id: str
) -> bool:
    """Remove a category's budget. Returns False if it had none."""
    removed = await session.scalar(
        delete(CategoryBudget)
        .where(CategoryBudget.user_id == user_id, CategoryBudget.category_id == category_id)
        .returning(CategoryBudget.id)
    )
    return removed is not None
