"""The signed-in user's budget alerts."""

from typing import Annotated

from fastapi import APIRouter, Query

from spendnice.core.db import DbSession
from spendnice.modules.alerts import service
from spendnice.modules.alerts.schemas import AlertMonthQuery, AlertsOverview
from spendnice.modules.auth import CurrentUser, ReadLimit, SignedIn

router = APIRouter(prefix="/alerts", tags=["alerts"], dependencies=[SignedIn])


@router.get("", operation_id="alerts_get", dependencies=[ReadLimit])
async def get_alerts(
    query: Annotated[AlertMonthQuery, Query()], user: CurrentUser, session: DbSession
) -> AlertsOverview:
    """A month's budget alerts with their text, most urgent first, and the bell's count."""
    return await service.get_alerts(session, user.id, query.month)
