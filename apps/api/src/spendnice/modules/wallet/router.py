"""The Wallet View's figures for the signed-in user."""

from typing import Annotated

from fastapi import APIRouter, Query

from spendnice.core.db import DbSession
from spendnice.modules.auth import CurrentUser, ReadLimit, SignedIn
from spendnice.modules.wallet import service
from spendnice.modules.wallet.schemas import CategoryDetail, PeriodQuery, WalletSummary

router = APIRouter(prefix="/wallet", tags=["wallet"], dependencies=[SignedIn])


@router.get("/summary", operation_id="wallet_summary", dependencies=[ReadLimit])
async def get_summary(
    query: Annotated[PeriodQuery, Query()], user: CurrentUser, session: DbSession
) -> WalletSummary:
    """Balance, starting amount, expenses and spending by category for a period."""
    return await service.get_summary(session, user.id, query.choice())


@router.get("/categories/{category_id}", operation_id="wallet_category", dependencies=[ReadLimit])
async def get_category(
    category_id: str,
    query: Annotated[PeriodQuery, Query()],
    user: CurrentUser,
    session: DbSession,
) -> CategoryDetail:
    """One expense category in a period: its share, its change and its newest transactions."""
    return await service.get_category(session, user.id, category_id, query.choice())
