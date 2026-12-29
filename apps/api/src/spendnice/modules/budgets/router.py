"""The signed-in user's budgets."""

from typing import Annotated

from fastapi import APIRouter, Query, status

from spendnice.core.db import DbSession
from spendnice.modules.auth import CurrentUser, ReadLimit, SignedIn, WriteLimit
from spendnice.modules.budgets import service
from spendnice.modules.budgets.schemas import (
    BudgetMonthQuery,
    BudgetOverview,
    BudgetSettingsDetails,
    BudgetVsActual,
    CategoryBudgetSaved,
    CategoryBudgetUpdate,
    CategoryPeriodUpdate,
    OverallBudgetUpdate,
)

router = APIRouter(prefix="/budgets", tags=["budgets"], dependencies=[SignedIn])


@router.get("", operation_id="budgets_get", dependencies=[ReadLimit])
async def get_budgets(
    query: Annotated[BudgetMonthQuery, Query()], user: CurrentUser, session: DbSession
) -> BudgetOverview:
    """Budgets, spending and what is left for one month."""
    return await service.get_overview(session, user.id, query.month)


@router.get("/vs-actual", operation_id="budgets_vs_actual", dependencies=[ReadLimit])
async def get_vs_actual(
    query: Annotated[BudgetMonthQuery, Query()], user: CurrentUser, session: DbSession
) -> BudgetVsActual:
    """Budget against spending for recent months, and for each category in the month."""
    return await service.get_vs_actual(session, user.id, query.month)


@router.put("/overall", operation_id="budgets_save_overall", dependencies=[WriteLimit])
async def save_overall(
    body: OverallBudgetUpdate, user: CurrentUser, session: DbSession
) -> BudgetSettingsDetails:
    """Set the overall budget's amount, period and start date."""
    return await service.save_overall(session, user.id, body)


@router.put(
    "/category-period", operation_id="budgets_save_category_period", dependencies=[WriteLimit]
)
async def save_category_period(
    body: CategoryPeriodUpdate, user: CurrentUser, session: DbSession
) -> BudgetSettingsDetails:
    """Set the period all category budgets share. Their amounts stay as they are."""
    return await service.save_category_period(session, user.id, body.period)


@router.put(
    "/categories/{category_id}",
    operation_id="budgets_save_category",
    dependencies=[WriteLimit],
)
async def save_category(
    category_id: str, body: CategoryBudgetUpdate, user: CurrentUser, session: DbSession
) -> CategoryBudgetSaved:
    """Add or change an expense category's budget."""
    return await service.save_category(session, user.id, category_id, body.amount)


@router.delete(
    "/categories/{category_id}",
    operation_id="budgets_delete_category",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[WriteLimit],
)
async def delete_category(category_id: str, user: CurrentUser, session: DbSession) -> None:
    """Remove a category's budget."""
    await service.delete_category(session, user.id, category_id)
