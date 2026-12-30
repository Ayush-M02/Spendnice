"""The signed-in user's emergency fund calculator."""

from fastapi import APIRouter

from spendnice.core.db import DbSession
from spendnice.modules.auth import CurrentUser, ReadLimit, SignedIn, WriteLimit
from spendnice.modules.emergency_fund import service
from spendnice.modules.emergency_fund.schemas import (
    EmergencyFundDetails,
    EmergencyFundUpdate,
    SuggestedEssentials,
)

router = APIRouter(prefix="/emergency-fund", tags=["emergency fund"], dependencies=[SignedIn])


@router.get("", operation_id="emergency_fund_get", dependencies=[ReadLimit])
async def get_fund(user: CurrentUser, session: DbSession) -> EmergencyFundDetails:
    """The calculator's inputs (the defaults until first saved) and their result."""
    return await service.get_fund(session, user.id)


@router.put("", operation_id="emergency_fund_save", dependencies=[WriteLimit])
async def save_fund(
    body: EmergencyFundUpdate, user: CurrentUser, session: DbSession
) -> EmergencyFundDetails:
    """Save all four inputs and return their result. The card saves as the person types."""
    return await service.save_fund(session, user.id, body)


@router.get(
    "/suggested-essentials",
    operation_id="emergency_fund_suggested_essentials",
    dependencies=[ReadLimit],
)
async def suggest(user: CurrentUser, session: DbSession) -> SuggestedEssentials:
    """For "Use my average": a month of essential spending over the last 3 whole months."""
    return await service.suggest(session, user.id)
